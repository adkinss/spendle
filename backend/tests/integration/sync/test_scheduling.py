"""The scheduler: `SYN-S20`, `S21`, `S26` and `S28` (slice 3.8).

The day's work, and the two refusals that stand in front of a sync. A member claims connections, the
bank's answers are written down as the source reported them, and then the day's work runs — through
`spendle.entrypoints.worker`, which is the composition the worker process uses, over the real
database and against the fake bank of `003` section 4 over a real socket. So "one sync starts for
that connection" and "the other connection stored its transactions" are facts about rows and about
requests the fake received, rather than about a double.

Four things this file is careful about.

- **The day is the household's, not UTC's.** The sync hour is 06:00 in `America/New_York`, which is
  11:00 UTC in November: every test sets the clock to an instant and reads back what the household's
  own clock said.
- **The order of two connections is settled by the clock.** `SYN-S28` needs one connection to be
  reached before the other, and the order the connections are read in is the created-at time — so
  the tests move the clock between two claims rather than hoping that two rows written at one
  instant come back sorted.
- **A failure is the day's job to contain, not to raise.** `SYN-R28` is one connection's failure not
  stopping the household's other work, so the same test proves the other connection's run happened.
- **The waits are recorded, not slept.** `SYN-R42`'s retries are spent inside one connection's run,
  so the sleeper is handed in (`api.app_on(..., sleeper=...)`) and the waits are the evidence.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.sync.application.retrying import RETRY_WAITS
from spendle.sync.domain.schedule import NotRun
from spendle.sync.domain.states import MEANING, ConnectionState
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

#: The household's zone and sync hour (`tests.support.api.SETUP_FIELDS`, `DEFAULT_SYNC_HOUR`).
NEW_YORK = "America/New_York"
SYNC_HOUR = 6
#: The instant every test in this file begins at: 05:00 on 27 November where the household is, which
#: is the day *before* `SYN-S20`'s own. A test that needs two connections reached in an order moves
#: the clock forward from here, and never back: a session's last use may not be earlier than its
#: creation (`IDN-R38`), and signing in happens at this instant.
NOW = datetime(2026, 11, 27, 10, 0, tzinfo=UTC)
#: 05:00 on 28 November 2026 where the household is: before the day's sync hour, so a connection
#: claimed now is owed today's run and has not had it.
BEFORE_THE_HOUR = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)
#: 06:00 on 28 November 2026 in New York — `SYN-S20`'s own hour, which is 11:00 UTC.
THE_HOUR = datetime(2026, 11, 28, 11, 0, tzinfo=UTC)
#: `SYN-S21`'s three moments: a manual sync at 09:00 local, a request at 09:30, and 10:00.
NINE = datetime(2026, 11, 28, 14, 0, tzinfo=UTC)
HALF_PAST_NINE = datetime(2026, 11, 28, 14, 30, tzinfo=UTC)
TEN = datetime(2026, 11, 28, 15, 0, tzinfo=UTC)
#: The instant every reported transaction in this file posted, which no test here is about.
POSTED = datetime(2026, 11, 30, 14, 0, tzinfo=UTC)
CHECKING = ("1291-8823", "Everyday Checking", "USD")
SAVINGS = ("5510-2210", "Savings", "USD")


class RecordedWaits:
    """`SYN-R42`: the waits a run's retries made, in order, and no real sleeping."""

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
    """The instant these tests call now, and the one a test moves forward between two acts."""
    return FixedClock(NOW)


@pytest.fixture
def waits() -> RecordedWaits:
    """The sleeper the application and the day's job are built with (`SYN-R42`)."""
    return RecordedWaits()


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock, waits: RecordedWaits) -> ASGIApp:
    """The application, with the fake reachable and the retry waits recorded rather than slept."""
    return api.app_on(database, clock=clock, sleeper=waits, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


def an_answer_with(
    transactions: tuple[dict[str, object], ...] = (),
    *,
    account: tuple[str, str, str] = CHECKING,
) -> str:
    """An Account Set reporting one account with these transactions (`SYN-R14`, `SYN-R24`)."""
    return sync.an_account_set_of(sync.a_reported_account(*account, transactions=transactions))


def a_reported_row(id: str, description: str, amount: str) -> dict[str, object]:
    """One reported transaction, on the instant every test in this file reports (`SYN-R34`)."""
    return sync.a_reported_transaction(
        id, posted=sync.epoch_of(POSTED), amount=amount, description=description
    )


async def a_connection_the_bank_answered_for(
    client: httpx.AsyncClient, *, token: str, bank: FakeBank, name: str
) -> str:
    """A claimed connection whose validation succeeded, so its accounts are written down (`R14`)."""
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


def the_states(listed: httpx.Response) -> dict[str, tuple[str, str]]:
    """Each connection's state and its own sentence, keyed by the connection's id (`SYN-R30`)."""
    return {
        str(one["id"]): (str(one["state"]), str(one["state_text"]))
        for one in listed.json()["connections"]
    }


@pytest.mark.anyio
async def test_SYN_S20_the_days_work_starts_one_sync_at_the_households_sync_hour(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`SYN-S20`, `SYN-R21`: at 06:00 where the household is, one sync starts for its connection.

    The connection is claimed on the 27th, before the day's hour has come, and the day's work runs
    at 06:00 on the 28th — which is 11:00 UTC rather than 06:00 UTC, because the hour is the
    household's own (`SPD-R06`). One sync runs, one call reaches the bank, and what it stored is
    what the bank answered.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Northfield Bank"
            )
            account_id = await map_an_account(sam, connection_id, token=sam_token)
            reached = len(bank.requests)

            clock.set(THE_HOUR)
            day = await sync.run_the_days_syncs(database, clock=clock, sleeper=waits)
            listed = await sync.read_connections(sam)

        runs = await sync.run_rows(database)
        stored = await accounts_api.transaction_rows(database, account_id=account_id)

    assert len(bank.requests) == reached + 1, "one sync is one call to the bank"
    assert [one.connection_id for one in day.runs] == [connection_id]
    assert day.passed_over == ()
    assert [(row["outcome"], row["transactions_added"]) for row in runs] == [("SUCCEEDED", 1)]
    assert [row["source_id"] for row in stored] == ["t-1"]
    assert the_states(listed)[connection_id] == ("ACTIVE", MEANING[ConnectionState.ACTIVE])


@pytest.mark.anyio
async def test_SYN_S20_a_second_pass_on_the_same_day_starts_nothing(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`SYN-R21`: "once a day", so a job that passes again the same day has nothing to do.

    A worker restarts and passes five minutes later; the connection was already synced since today's
    hour, so nothing starts and no second call reaches the bank. What decides that is the
    connection's own last attempt (`SYN-R22`'s own time) rather than a note that a day was dealt
    with, which is what makes the rule survive a restart.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Northfield Bank"
            )
            await map_an_account(sam, connection_id, token=sam_token)

            clock.set(THE_HOUR)
            first = await sync.run_the_days_syncs(database, clock=clock, sleeper=waits)
            reached = len(bank.requests)

            clock.set(THE_HOUR + timedelta(minutes=5))
            second = await sync.run_the_days_syncs(database, clock=clock, sleeper=waits)

        runs = await sync.run_rows(database)

    assert [one.connection_id for one in first.runs] == [connection_id]
    assert second.runs == ()
    assert [one.reason for one in second.passed_over] == [NotRun.ALREADY_SYNCED_TODAY]
    assert len(bank.requests) == reached, "a second pass called the bank again"
    assert len(runs) == 1


@pytest.mark.anyio
async def test_SYN_S20_an_owner_sets_the_sync_hour_and_the_day_follows_it(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`SYN-R21`, `SYN-R46`, `IDN-R11`: the hour is a household setting, and the server keeps it.

    An Owner changes the household's sync hour to 03:00 with the route `IDN-R11` already has, and
    the day's work runs at 03:00 and not before — 08:00 UTC in November. Nothing about the schedule
    is a screen's decision (`SYN-R46`): the setting is stored, the job reads it, and the same job at
    02:30 passes the connection over with a reason rather than syncing it early.
    """
    two_thirty = datetime(2026, 11, 28, 7, 30, tzinfo=UTC)
    three = datetime(2026, 11, 28, 8, 0, tzinfo=UTC)
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Northfield Bank"
            )

            changed = await api.change_household(
                sam, name="The Smiths", time_zone=NEW_YORK, token=sam_token, sync_hour=3
            )
            assert changed.status_code == 200, changed.text
            assert changed.json()["sync_hour"] == 3

            clock.set(two_thirty)
            early = await sync.run_the_days_syncs(database, clock=clock, sleeper=waits)
            reached = len(bank.requests)

            clock.set(three)
            on_time = await sync.run_the_days_syncs(database, clock=clock, sleeper=waits)

        runs = await sync.run_rows(database)

    assert early.runs == ()
    assert [one.reason for one in early.passed_over] == [NotRun.BEFORE_THE_HOUR]
    assert len(bank.requests) == reached + 1, "the day's work ran at the hour it was set to"
    assert [one.connection_id for one in on_time.runs] == [connection_id]
    assert len(runs) == 1


@pytest.mark.anyio
async def test_SYN_S21_a_manual_sync_inside_the_hour_is_refused_and_allowed_when_it_is_up(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-S21`, `SYN-R22`, `SYN-R46`: refused at 09:30 with 10:00 named, and it runs at 10:00.

    The refusal is the server's and not the screen's (`SYN-R46`): the second request is answered
    `409` with a code a client branches on and the moment the next sync is allowed, in the
    household's own zone, so a screen can say "allowed from 10:00" without computing it. Only the
    two syncs that ran left a run behind — a refused sync is not a run (`SYN-R27`'s rule, read the
    other way round).
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Northfield Bank"
            )
            await map_an_account(sam, connection_id, token=sam_token)

            clock.set(NINE)
            first = await sync.sync_connection(sam, connection_id, token=sam_token)
            clock.set(HALF_PAST_NINE)
            refused = await sync.sync_connection(sam, connection_id, token=sam_token)
            clock.set(TEN)
            second = await sync.sync_connection(sam, connection_id, token=sam_token)

        runs = await sync.run_rows(database)

    assert first.status_code == 200, first.text
    assert refused.status_code == 409, refused.text
    assert refused.json()["error"]["code"] == "sync_too_soon"
    assert refused.json()["error"]["next_allowed_at"] == TEN.isoformat()
    assert "10:00" in refused.json()["error"]["message"], "the refusal names the next allowed time"
    assert "28 Nov 2026" in refused.json()["error"]["message"]
    assert second.status_code == 200, second.text
    assert [row["outcome"] for row in runs] == ["SUCCEEDED", "SUCCEEDED"]


@pytest.mark.anyio
async def test_SYN_S26_the_scheduled_run_reaches_both_waiting_connections_and_calls_neither(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`SYN-S26`, `SYN-R26`, `SYN-R30`: the daily run reaches them, and calls the bank for neither.

    A lapsed subscription and a refused credential end with an act only the Owner can make, so the
    day's work passes both over without a request — and what the Owner reads about each is the
    state's own meaning (`SYN-R30`), which the connection list carries. No run is recorded for
    either, because no run happened: a refusal is not a failed attempt at the bank.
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
            refused = await sync.validate_connection(sam, revoked, token=sam_token)
            assert refused.status_code == 200, refused.text
            bank.accounts_status = 200
            reached = len(bank.requests)

            clock.set(THE_HOUR)
            day = await sync.run_the_days_syncs(database, clock=clock, sleeper=waits)
            states = the_states(await sync.read_connections(sam))

        runs = await sync.run_rows(database)

    assert len(bank.requests) == reached, "a scheduled run called a bank that waits for the Owner"
    assert day.runs == ()
    assert sorted(one.reason for one in day.passed_over) == (
        [NotRun.WAITS_FOR_THE_OWNER] * len(day.passed_over)
    )
    assert {one.connection_id for one in day.passed_over} == {lapsed, revoked}
    assert states[lapsed] == ("PAYMENT_DUE", MEANING[ConnectionState.PAYMENT_DUE])
    assert states[revoked] == ("NEEDS_REATTACH", MEANING[ConnectionState.NEEDS_REATTACH])
    assert runs == []


@pytest.mark.anyio
async def test_SYN_S28_one_connections_failure_does_not_stop_the_other_connection(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`SYN-S28`, `SYN-R28`, `SYN-R41`: one connection fails, the other stores its transactions.

    Two connections, and the first one's bank drops every call in its run: its whole retry budget is
    spent (`SYN-R42`), it is recorded `FAILED` and marked `NEEDS_ATTENTION`, and nothing of it is
    stored. The second connection is reached afterwards and succeeds — which is `SYN-R28`'s "SHALL
    NOT fail the household's other work" — and only the failing connection's run made any waits.

    The order is the clock's: the first connection was created while the household was still on the
    27th, so it is read first and its run is the one that meets the dropped calls.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
            failing = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Northfield Bank"
            )
            failing_account = await map_an_account(sam, failing, token=sam_token)

            clock.set(BEFORE_THE_HOUR)
            bank.account_set = an_answer_with(
                (a_reported_row("t-2", "PAYROLL", "2500.00"),), account=SAVINGS
            )
            working = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Coastal Credit Union"
            )
            working_account = await map_an_account(
                sam,
                working,
                token=sam_token,
                source_account_id=SAVINGS[0],
                name="Savings",
            )

            # One run's whole budget, so the first connection's run is the one that fails: the fake
            # drops every call it makes until the retries are used up, and answers the next one.
            bank.drops = len(RETRY_WAITS) + 1
            clock.set(THE_HOUR)
            day = await sync.run_the_days_syncs(database, clock=clock, sleeper=waits)
            states = the_states(await sync.read_connections(sam))

        runs = await sync.run_rows(database)
        failing_rows = await accounts_api.transaction_rows(database, account_id=failing_account)
        working_rows = await accounts_api.transaction_rows(database, account_id=working_account)

    outcomes = {str(row["connection_id"]): row for row in runs}
    assert set(outcomes) == {failing, working}, "the day did not reach both connections"
    assert outcomes[failing]["outcome"] == "FAILED"
    assert outcomes[failing]["error_text"]
    assert outcomes[working]["outcome"] == "SUCCEEDED"
    assert outcomes[working]["transactions_added"] == 1
    assert {one.connection_id for one in day.runs} == {failing, working}
    assert day.passed_over == ()
    assert states[failing] == ("NEEDS_ATTENTION", MEANING[ConnectionState.NEEDS_ATTENTION])
    assert states[working] == ("ACTIVE", MEANING[ConnectionState.ACTIVE])
    assert failing_rows == [], "the connection that failed stored something"
    assert [row["source_id"] for row in working_rows] == ["t-2"]
    assert list(waits.waits) == list(RETRY_WAITS), "the retries belong to the failing run alone"


@pytest.mark.anyio
async def test_SYN_R21_an_instance_with_no_connections_started_has_nothing_to_run(
    database: TestDatabase, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`SYN-R21`: the worker starts before setup, so a day with no household has nothing to do.

    The worker is running from the moment the stack comes up (`restart: unless-stopped`), and setup
    may not have happened yet. What a pass finds then is nothing at all, and the pass answers
    nothing rather than failing: a job that required a household to exist would crash-loop until
    somebody claimed a bank.
    """
    day = await sync.run_the_days_syncs(database, clock=clock, sleeper=waits)

    assert day.runs == ()
    assert day.passed_over == ()
