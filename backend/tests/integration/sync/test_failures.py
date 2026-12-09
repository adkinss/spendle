"""The failure slice: `SYN-S26`, `S27`, `S31` to `SYN-S35` (slice 3.7), and `SYN-S48` (section 5.8).

Every run goes through the route, over the real schema and against the fake bank of `003` section 4
over a real socket: a connection only its Owner can unblock is refused before anything is called, a
run that is already going is refused rather than queued, and a bank that drops, partly fails or
answers something unreadable is retried, recorded, and leaves every stored row exactly where it was
(`SYN-R41` to `SYN-R45`).

Three things this file is careful about, and each follows from a rule.

- **The waits are recorded, not slept.** `SYN-R42` asks for three retries "with increasing waits",
  so the application is built with a sleeper that writes each wait down — the clock's sibling seam
  (`api.app_on(..., sleeper=...)`) — and a test proves the waits instead of spending them.
- **A run in progress is a real one.** `SYN-S27` is two syncs of one connection at once, so the
  test starts a sync the fake is slow to answer and sends the second while the first is in flight:
  the row the refusal meets is the row the first sync wrote.
- **The screens are slice 3.9's.** `SYN-S35` is the connection screen, and what a server can be held
  to now is the half it owns: the state's own words (`SYN-R30`) and the last successful sync time,
  in the response the screen draws. The page itself is 3.9's, where its approved mock is built.

`SYN-S28` — the daily run that keeps one connection's failure to itself — is slice 3.8's, where
there is a daily run to finish. What is here is the same rule inside one household, in `SYN-S32`.

`SYN-S48` is the newest: a `307` whose target is not the address the read called is refused by
`SYN-R03` before the second packet, and the run is recorded with that refusal's own sentence. Its
other half — the redirect that *is* followed — is a provider's, and the unit tests hold it
(`SYN-S47`, `tests/unit/sync/test_provider.py`).
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.accounts.adapters import tables as account_tables
from spendle.sync.domain.schedule import MANUAL_LIMIT
from spendle.sync.domain.states import MEANING, ConnectionState
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
#: The instant every reported transaction in this file posted, which no test here is about.
POSTED = datetime(2026, 11, 30, 14, 0, tzinfo=UTC)
NAME = "Northfield Bank"
SECOND_NAME = "Northfield Savings"
CHECKING = ("1291-8823", "Everyday Checking", "USD")
SAVINGS = ("5510-2210", "Savings", "USD")
#: `SYN-R41`: the entry the fake merges into an answer's `errlist`, which names one connection. The
#: `conn_id` is the one `tests/support/sync.py` reports every fixture account through.
BROKEN = {"conn_id": sync.CONN_ID, "code": "RPT-1", "msg": "the institution is unavailable"}
#: A `conn_id` no fixture account uses, so an answer carrying it belongs to another connection.
ELSEWHERE = "CON-ELSEWHERE"
#: How long the fake holds an answer, so a test can send a second request into a sync in flight.
SLOW = 0.5


class RecordedWaits:
    """`SYN-R42`: the waits a retry made, in the order it made them, and no real sleeping."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def waits() -> RecordedWaits:
    """The sleeper this file's application is built with (`SYN-R42`)."""
    return RecordedWaits()


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock, waits: RecordedWaits) -> ASGIApp:
    """The application, with the fake reachable and the retry waits recorded rather than slept."""
    return api.app_on(database, clock=clock, sleeper=waits, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


def an_answer_with(
    transactions: tuple[dict[str, object], ...] = (),
    *,
    account: tuple[str, str, str] = CHECKING,
    conn_id: str = sync.CONN_ID,
    balance: str = sync.A_BALANCE,
) -> str:
    """An Account Set reporting one account with these transactions (`SYN-R14`, `SYN-R24`)."""
    return sync.an_account_set_of(
        sync.a_reported_account(
            *account, conn_id=conn_id, balance=balance, transactions=transactions
        )
    )


def a_reported_row(id: str, description: str, amount: str) -> dict[str, object]:
    """One reported transaction, on the instant every test in this file reports (`SYN-R34`)."""
    return sync.a_reported_transaction(
        id, posted=sync.epoch_of(POSTED), amount=amount, description=description
    )


async def a_connection_the_bank_answered_for(
    client: httpx.AsyncClient, *, token: str, bank: FakeBank, name: str = NAME
) -> str:
    """A claimed connection whose validation succeeded, so its accounts are written down (`R14`).

    The claim and the one call that proves the credential works (`SYN-R08`): that call is also what
    `SYN-R14` records the answer of, so every test below starts from what the bank reported rather
    than from rows a helper wrote by hand.
    """
    connection_id = await sync.a_claimed_connection(client, token=token, bank=bank, name=name)
    answered = await sync.validate_connection(client, connection_id, token=token)
    assert answered.status_code == 200, answered.text
    return connection_id


async def map_an_account(
    client: httpx.AsyncClient,
    connection_id: str,
    *,
    token: str | None,
    source_account_id: str = CHECKING[0],
    name: str = "Everyday Checking",
) -> str:
    """Map one reported account to a linked account, and answer that account's id (`SYN-R15`)."""
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    assert listed.status_code == 200, listed.text
    row_id = sync.reported_account_id_for(listed, source_account_id)
    mapped = await sync.map_reported_account(client, connection_id, row_id, token=token, name=name)
    assert mapped.status_code == 200, mapped.text
    return str(mapped.json()["reported_account"]["spendle_account_id"])


async def a_mapped_connection(
    client: httpx.AsyncClient, *, token: str, bank: FakeBank, name: str = NAME
) -> tuple[str, str]:
    """A connection whose bank answered, and its checking account mapped to a linked one."""
    connection_id = await a_connection_the_bank_answered_for(
        client, token=token, bank=bank, name=name
    )
    account_id = await map_an_account(client, connection_id, token=token)
    return connection_id, account_id


def the_states(listed: httpx.Response) -> dict[str, tuple[str, str]]:
    """Each connection's state and its own sentence, keyed by the connection's id (`SYN-R30`)."""
    return {
        str(one["id"]): (str(one["state"]), str(one["state_text"]))
        for one in listed.json()["connections"]
    }


async def until_the_bank_was_called(bank: FakeBank, count: int) -> None:
    """Wait until the fake has been sent `count` requests, which is a sync reaching the bank.

    A poll rather than a sleep for a guessed moment: a sync has begun its run and committed it
    before the request leaves, so the request arriving is the fact `SYN-S27` needs to be true.
    """
    for _ in range(1000):
        if len(bank.requests) >= count:
            return
        await asyncio.sleep(0.01)
    pytest.fail(f"the bank was called {len(bank.requests)} times, not {count}")


@pytest.mark.anyio
async def test_SYN_S26_a_run_reaches_a_waiting_connection_and_the_owner_reads_why(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S26`, `SYN-R26`, `SYN-R30`: the two states only the Owner can end, called for neither.

    A lapsed subscription and a refused credential are the two states a run does not call the bank
    for, and the reason is `SYN-R30`'s sentence for that state — which is what the refused request
    answers with, so what the Owner reads is the state's own meaning, and the connection list says
    the same thing. Neither connection is touched: the bank is called for neither, no run exists.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            lapsed = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Lapsed"
            )
            bank.accounts_status = 402
            assert (await sync.validate_connection(sam, lapsed, token=sam_token)).status_code == 200

            bank.accounts_status = 200
            revoked = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Revoked"
            )
            bank.accounts_status = 403
            validated = await sync.validate_connection(sam, revoked, token=sam_token)
            assert validated.status_code == 200, validated.text
            reached = len(bank.requests)

            refused = [
                await sync.sync_connection(sam, lapsed, token=sam_token),
                await sync.sync_connection(sam, revoked, token=sam_token),
            ]
            listed = await sync.read_connections(sam)

        states = the_states(listed)
        runs = await sync.run_rows(database)

    assert len(bank.requests) == reached, "a refused sync called the bank"
    for answer in refused:
        assert answer.status_code == 409, answer.text
        assert answer.json()["error"]["code"] == "connection_waits_for_the_owner"
    assert states[lapsed] == ("PAYMENT_DUE", MEANING[ConnectionState.PAYMENT_DUE])
    assert states[revoked] == ("NEEDS_REATTACH", MEANING[ConnectionState.NEEDS_REATTACH])
    # "the Owner can read why": the refusal says exactly what the connection list says it means.
    assert refused[0].json()["error"]["message"] == states[lapsed][1]
    assert refused[1].json()["error"]["message"] == states[revoked][1]
    assert runs == []


@pytest.mark.anyio
async def test_SYN_S27_a_second_sync_while_one_is_running_is_refused_and_one_run_is_left(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S27`, `SYN-R27`: the run in progress is the row the second request is refused by.

    The first sync is still waiting for the bank — the fake holds its answer — when the second is
    sent, so the row that refuses it is the row the first sync began: `SYN-R47`'s run is written
    when it starts and finished when it ends, and the partial unique index over the runs that have
    not ended makes a second one unstoreable rather than merely refused by code that looked. The
    refused request calls no bank: one call was made, by the sync that was already running.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            reached = len(bank.requests)
            bank.delay = SLOW

            running = asyncio.create_task(sync.sync_connection(sam, connection_id, token=sam_token))
            try:
                await until_the_bank_was_called(bank, reached + 1)
                second = await sync.sync_connection(sam, connection_id, token=sam_token)
            finally:
                first = await running

        held = await sync.run_rows(database)

    assert first.status_code == 200, first.text
    assert second.status_code == 409, second.text
    assert second.json()["error"]["code"] == "sync_already_running"
    assert len(bank.requests) == reached + 1, "the refused sync called the bank"
    assert len(held) == 1, "a refused sync was queued rather than refused"
    assert held[0]["outcome"] == "SUCCEEDED"
    assert held[0]["ended_at"] is not None
    assert await accounts_api.transaction_rows(database, account_id=account_id) != []


@pytest.mark.anyio
async def test_SYN_S31_a_bank_that_drops_twice_then_answers_is_retried_into_one_success(
    database: TestDatabase, app: ASGIApp, waits: RecordedWaits
) -> None:
    """`SYN-S31`, `SYN-R42`: three calls in one run, two waits, and one run recorded.

    A dropped connection is the one outcome a run tries again, and each wait is longer than the last
    so a bank having a moment is not hammered. The retries are inside the run — one run, three calls
    — and what it stored is what the third call answered.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            reached = len(bank.requests)
            bank.drops = 2

            synced = await sync.sync_connection(sam, connection_id, token=sam_token)

        held = await sync.run_rows(database)
        stored = await accounts_api.transaction_rows(database, account_id=account_id)

    assert synced.status_code == 200, synced.text
    assert synced.json()["run"]["outcome"] == "SUCCEEDED"
    assert synced.json()["run"]["added"] == 1
    assert len(bank.requests) == reached + 3, "two drops and one answer is three calls"
    assert len(held) == 1
    assert len(waits.waits) == 2, "two failures and two waits"
    assert waits.waits[0] < waits.waits[1], "the waits increase"
    assert [row["source_id"] for row in stored] == ["t-1"]


@pytest.mark.anyio
async def test_SYN_S31_a_bank_that_always_drops_leaves_the_connection_needing_attention(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`SYN-S31`, `SYN-R42`, `SYN-R44`: four calls, three waits, and not one stored row moved.

    "After 3 retries" is four calls in all, and the state that leaves is `NEEDS_ATTENTION` rather
    than a fifth attempt: the budget belongs to the run, and the run that used it up failed. Every
    row the earlier success stored is exactly as it was — a failure never moves a transaction's
    amount or its date (`SYN-R44`).
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            good = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert good.status_code == 200, good.text
            stored = await accounts_api.transaction_rows(database, account_id=account_id)

            reached = len(bank.requests)
            bank.drops = 99
            synced = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            listed = await sync.read_connections(sam)

        held = await sync.run_rows(database)

    assert synced.status_code == 200, synced.text
    assert synced.json()["run"]["outcome"] == "FAILED"
    assert len(bank.requests) == reached + 4, "one attempt and three retries is four calls"
    assert len(waits.waits) == 3
    assert waits.waits[0] < waits.waits[1] < waits.waits[2], "the waits increase"
    assert [one["state"] for one in listed.json()["connections"]] == ["NEEDS_ATTENTION"]
    # Sorted, because both runs begin at the same instant: one succeeded and one failed, and which
    # row comes first is the id's business (`clock` is fixed for the whole test).
    assert sorted(row["outcome"] for row in held) == ["FAILED", "SUCCEEDED"]
    assert await accounts_api.transaction_rows(database, account_id=account_id) == stored


@pytest.mark.anyio
async def test_SYN_S48_a_redirect_to_another_address_is_a_recorded_failure(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`SYN-S48`, `SYN-R50`, `SYN-R03`: a `307` to another address is judged, and the run says so.

    The target is a loopback address that is not the one the read called, so `SYN-R03` refuses it
    before the second packet: the fake is sent one request and no second one, nothing is retried
    (a refused address would be refused again), the connection is `NEEDS_ATTENTION`, and the run is
    recorded with the address rule's own sentence — which is the half of the scenario a provider
    test cannot prove, because a run is written by the use case rather than by the client.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            good = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert good.status_code == 200, good.text
            stored = await accounts_api.transaction_rows(database, account_id=account_id)

            reached = len(bank.requests)
            bank.accounts_redirect = "https://127.0.0.1:9/simplefin/accounts"
            synced = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            listed = await sync.read_connections(sam)

        held = await sync.run_rows(database)

    assert synced.status_code == 200, synced.text
    assert synced.json()["run"]["outcome"] == "FAILED"
    assert len(bank.requests) == reached + 1, "the address the rule refused was called"
    assert waits.waits == [], "a refused address is not retried"
    assert [one["state"] for one in listed.json()["connections"]] == ["NEEDS_ATTENTION"]
    failed = [row for row in held if row["outcome"] == "FAILED"]
    assert len(failed) == 1
    sentence = str(failed[0]["error_text"])
    assert "public addresses" in sentence, (
        f"the run's sentence is not the address rule's: {sentence}"
    )
    assert "127.0.0.1" in sentence, f"the run's sentence does not name the address: {sentence}"
    assert await accounts_api.transaction_rows(database, account_id=account_id) == stored


@pytest.mark.anyio
async def test_SYN_S32_an_error_naming_one_connection_leaves_the_other_connection_alone(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S32`, `SYN-R41`, `SYN-R28`: a partial failure is one connection's, and only one's.

    The answer names the first connection in its `errlist` and holds the second connection's data,
    so the first run fails with the error's own code and text while the second stores what the
    source reported and stays `ACTIVE`. That is `SYN-R41`'s "SHALL NOT stop the sync of the other
    connections", read inside one household and two of its connections.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            first = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name=NAME
            )
            first_account = await map_an_account(sam, first, token=sam_token)

            # The second connection's account is attributed elsewhere, which is how this test says
            # that the answer holds the other connection's data: the source's own `conn_id` is the
            # connection a reported account belongs to.
            bank.account_set = an_answer_with(
                (a_reported_row("5510-2210-1", "HOTEL IN LISBON", "-88.00"),),
                account=SAVINGS,
                conn_id=ELSEWHERE,
            )
            second = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name=SECOND_NAME
            )
            second_account = await map_an_account(
                sam, second, token=sam_token, source_account_id=SAVINGS[0], name="Savings"
            )

            bank.errors = (BROKEN,)
            failed = await sync.sync_connection(sam, first, token=sam_token)
            okay = await sync.sync_connection(sam, second, token=sam_token)
            listed = await sync.read_connections(sam)

        states = the_states(listed)
        runs = await sync.run_rows(database)
        first_rows = await accounts_api.transaction_rows(database, account_id=first_account)
        second_rows = await accounts_api.transaction_rows(database, account_id=second_account)

    assert failed.status_code == 200, failed.text
    assert failed.json()["run"]["outcome"] == "FAILED"
    assert failed.json()["run"]["error_text"] == "RPT-1: the institution is unavailable"
    assert states[first] == ("NEEDS_ATTENTION", MEANING[ConnectionState.NEEDS_ATTENTION])
    assert first_rows == [], "the connection the error named stored another connection's data"
    assert okay.status_code == 200, okay.text
    assert okay.json()["run"]["outcome"] == "SUCCEEDED"
    assert okay.json()["run"]["added"] == 1
    assert states[second] == ("ACTIVE", MEANING[ConnectionState.ACTIVE])
    assert [row["source_id"] for row in second_rows] == ["5510-2210-1"]
    # Keyed by connection, because both runs are recorded at the same instant: the order of two
    # runs that started at one moment is the id's, and what this test is about is which of the two
    # connections failed rather than which row was written first.
    assert {str(row["connection_id"]): row["outcome"] for row in runs} == {
        first: "FAILED",
        second: "SUCCEEDED",
    }


@pytest.mark.anyio
async def test_SYN_S33_a_body_this_application_cannot_read_changes_nothing_and_is_recorded(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`SYN-S33`, `SYN-R43`, `SYN-R44`: two unreadable answers, and only the failures to show.

    The first body is not JSON at all and the second is JSON with no accounts list in it: the one is
    not an Account Set, and the other could be read as a connection that reported nothing, which is
    the difference `SYN-R43` exists for. Both leave every stored row and every balance snapshot
    where they were and record one failed run each, and neither is retried — an answer that arrived
    is an answer.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            good = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert good.status_code == 200, good.text
            stored = await accounts_api.transaction_rows(database, account_id=account_id)
            snapshots = await accounts_api.rows(database, account_tables.balance_snapshots)

            reached = len(bank.requests)
            bank.accounts_body = "this is not an account set"
            unreadable = await sync.sync_an_hour_later(
                sam, connection_id, clock=clock, token=sam_token
            )

            bank.accounts_body = json.dumps({"connections": [], "errlist": []})
            no_accounts = await sync.sync_an_hour_later(
                sam, connection_id, clock=clock, token=sam_token
            )
            listed = await sync.read_connections(sam)

        runs = await sync.run_rows(database)

    for answer in (unreadable, no_accounts):
        assert answer.status_code == 200, answer.text
        assert answer.json()["run"]["outcome"] == "FAILED"
        assert answer.json()["run"]["error_text"]
    assert len(bank.requests) == reached + 2, "an unreadable answer is not retried"
    assert waits.waits == []
    assert sorted(row["outcome"] for row in runs) == ["FAILED", "FAILED", "SUCCEEDED"]
    assert await accounts_api.transaction_rows(database, account_id=account_id) == stored
    assert await accounts_api.rows(database, account_tables.balance_snapshots) == snapshots
    assert [one["state"] for one in listed.json()["connections"]] == ["NEEDS_ATTENTION"]


@pytest.mark.anyio
async def test_SYN_S34_an_account_the_source_stops_reporting_keeps_its_history_and_is_marked(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-S34`, `SYN-R45`: omitted is not deleted, and it is shown rather than quietly dropped.

    A later answer that works and does not name the account marks it as no longer reported, by
    comparing the source's last word on it with the last successful answer — and that is all it
    does. The linked account, its transactions and the balance it was last shown with are exactly as
    they were, and the Owner can read the mark on the row.

    The clock moves on before the second sync, because that comparison is between two instants and a
    sync cannot be later than the call it follows while the clock stands still: with the clock
    frozen the two times are equal, and the mark is rightly absent.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with(
            (a_reported_row("t-1", "ACME STORE 12", "100.23"),), balance="4215.60"
        )
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            first = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert first.status_code == 200, first.text
            before = await accounts_api.account_row(database, account_id)
            stored = await accounts_api.transaction_rows(database, account_id=account_id)
            reported_before = await sync.reported_account_rows(database)

            clock.set(NOW + MANUAL_LIMIT)
            bank.account_set = sync.an_account_set_of()
            later = await sync.sync_connection(sam, connection_id, token=sam_token)

            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            read = await accounts_api.read_account(sam, account_id)

        reported_after = await sync.reported_account_rows(database)

    assert later.status_code == 200, later.text
    assert later.json()["run"]["outcome"] == "SUCCEEDED"
    assert [one["no_longer_reported"] for one in listed.json()["accounts"]] == [True]
    assert await accounts_api.account_row(database, account_id) == before
    assert await accounts_api.transaction_rows(database, account_id=account_id) == stored
    assert [row["reported_at"] for row in reported_after] == [
        row["reported_at"] for row in reported_before
    ], "an answer that omitted the account changed the source's last word on it"
    assert read.status_code == 200, read.text
    assert read.json()["account"]["balance"]["minor_units"] == 421560


@pytest.mark.anyio
async def test_SYN_S35_the_five_states_are_named_in_words_with_the_last_successful_sync(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S35`, `SYN-R30`, `SYN-R31`: five states, five sentences, and the last success's time.

    A screen prints what the response carries, so what a server can be held to is exactly this:
    every state has its own plain-language meaning (`SYN-R30`), no two states share a sentence — so
    none is told apart by colour alone — and the last successful sync time is there for the
    connection that has one, and absent rather than invented for the four that have not.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            active = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Active"
            )

            bank.accounts_status = 402
            lapsed = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Lapsed"
            )
            bank.accounts_status = 403
            revoked = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Revoked"
            )
            bank.accounts_status = 500
            broken = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Broken"
            )

            bank.accounts_status = 200
            gone = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Gone"
            )
            assert (await sync.disconnect_connection(sam, gone, token=sam_token)).status_code == 200

            listed = await sync.read_connections(sam)

        states = the_states(listed)
        successes = {
            str(one["id"]): one["last_successful_sync_at"] for one in listed.json()["connections"]
        }

    assert {state for state, _ in states.values()} == {
        "ACTIVE",
        "NEEDS_ATTENTION",
        "PAYMENT_DUE",
        "NEEDS_REATTACH",
        "DISCONNECTED",
    }
    assert {text for _, text in states.values()} == {MEANING[state] for state in ConnectionState}
    assert states[active] == ("ACTIVE", MEANING[ConnectionState.ACTIVE])
    assert states[lapsed] == ("PAYMENT_DUE", MEANING[ConnectionState.PAYMENT_DUE])
    assert states[revoked] == ("NEEDS_REATTACH", MEANING[ConnectionState.NEEDS_REATTACH])
    assert states[broken] == ("NEEDS_ATTENTION", MEANING[ConnectionState.NEEDS_ATTENTION])
    assert states[gone] == ("DISCONNECTED", MEANING[ConnectionState.DISCONNECTED])
    # The four that wait for the Owner and the one that failed have never had a successful sync, so
    # they have no time to show; the connection that was `ACTIVE` has one, and it keeps it after the
    # member removes it (`SYN-R13`: the history stays).
    assert successes[active] == NOW.isoformat()
    assert successes[gone] == NOW.isoformat()
    for waiting in (lapsed, revoked, broken):
        assert successes[waiting] is None, "a connection that never synced was given a time"
