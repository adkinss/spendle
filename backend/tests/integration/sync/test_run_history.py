"""The record of each run, as an Owner reads it: `SYN-S43` to `SYN-S46` (slice 3.7).

A run is one row (`SYN-R47`), and this file is that row read back: the counts a run that stored,
skipped and refused leaves behind (`SYN-S43`), the sentence a run that failed keeps (`SYN-S44`), the
owner-only history of the last thirty (`SYN-S45`), and the two things the record deliberately does
not hold — a credential and a transaction's description (`SYN-S46`, `SYN-R49`).

Everything goes through the route and the real schema, against the fake bank of `003` section 4 over
a real socket, and every count below is read from rows the sync wrote rather than from a helper's
arithmetic.

The screen that draws this is slice 3.9's (`docs/mocks/phase-03-simplefin/run-history.html`); what a
server can be held to now is the response that screen reads, which is `GET
/api/connections/{id}/runs` — the same shape as the run a sync answers with.
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.shared.domain.viewer import Role
from spendle.sync.domain.schedule import MANUAL_LIMIT
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
#: The instant every reported transaction in this file posted, which no test here is about.
POSTED = datetime(2026, 11, 30, 14, 0, tzinfo=UTC)
NAME = "Northfield Bank"
CHECKING = ("1291-8823", "Everyday Checking", "USD")
#: `SYN-S46`: the description a run must not keep a copy of, which the row itself does hold.
DESCRIPTION = "ACME STORE 12"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application with `SYN-R03`'s test-only setting on, which is how the fake is reached."""
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


def an_answer_with(transactions: tuple[dict[str, object], ...]) -> str:
    """An Account Set reporting the checking account with these transactions (`SYN-R24`)."""
    return sync.an_account_set_of(sync.a_reported_account(*CHECKING, transactions=transactions))


def a_reported_row(id: str, description: str, amount: str) -> dict[str, object]:
    """One reported transaction, on the instant every test in this file reports (`SYN-R34`)."""
    return sync.a_reported_transaction(
        id, posted=sync.epoch_of(POSTED), amount=amount, description=description
    )


async def a_mapped_connection(
    client: httpx.AsyncClient, *, token: str, bank: FakeBank
) -> tuple[str, str]:
    """A claimed, validated connection with its checking account mapped (`SYN-R08`, `SYN-R15`)."""
    connection_id = await sync.a_claimed_connection(client, token=token, bank=bank, name=NAME)
    answered = await sync.validate_connection(client, connection_id, token=token)
    assert answered.status_code == 200, answered.text
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    row_id = sync.reported_account_id_for(listed, CHECKING[0])
    mapped = await sync.map_reported_account(
        client, connection_id, row_id, token=token, name="Everyday Checking"
    )
    assert mapped.status_code == 200, mapped.text
    return connection_id, str(mapped.json()["reported_account"]["spendle_account_id"])


def every_secret_of(bank: FakeBank) -> tuple[str, ...]:
    """`SYN-R11`: the three values a record may never hold — the address, its password, the token.

    The setup token is the claim address encoded the way the Bridge hands it over, which is the
    value a member pastes; the Access URL is what a claim answers with, and its password is the half
    of it that is the whole secret of the connection.
    """
    return (
        bank.access_url,
        urlsplit(bank.access_url).password or "",
        sync.setup_token_for(bank.claim_address),
    )


@pytest.mark.anyio
async def test_SYN_S43_a_run_records_what_it_stored_counted_and_refused(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-S43`, `SYN-R47`, `SYN-R38`: three stored, one already had, one refused, one snapshot.

    The answer reports five transactions: one the linked account already holds, three it does not,
    and one whose amount is zero (`ACC-R26`). The run says exactly that, and says it in the record
    `SYN-R47` names — the connection, both times, `SUCCEEDED`, the five counts and the one balance
    snapshot it wrote — while the row the account already had is not written a second time.
    """
    already = a_reported_row("t-1", "COFFEE BAR", "-4.005")
    five = (
        already,
        a_reported_row("t-2", "ACME STORE 12", "100.23"),
        a_reported_row("t-3", "PAYROLL", "2500.00"),
        a_reported_row("t-4", "FARMERS MARKET", "-32.10"),
        a_reported_row("t-5", "NOTHING MOVED", "0.00"),
    )
    with FakeBank() as bank:
        bank.account_set = an_answer_with((already,))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            first = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert first.status_code == 200, first.text

            bank.account_set = an_answer_with(five)
            synced = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)

        run_id = str(synced.json()["run"]["id"])
        written = await sync.run_row(database, run_id)
        stored = await accounts_api.transaction_rows(database, account_id=account_id)

    run = synced.json()["run"]
    assert run["outcome"] == "SUCCEEDED"
    assert (run["added"], run["updated"], run["duplicates"]) == (3, 0, 1)
    assert (run["rejected"], run["snapshots"]) == (1, 1)
    second_run = (NOW + MANUAL_LIMIT).isoformat()
    assert (run["started_at"], run["ended_at"]) == (second_run, second_run)
    assert run["error_text"] is None
    # The row is read by the id the answer named rather than as the newest: the two runs of this
    # connection are an hour apart, and the order of runs is the read's own business (`SYN-R48`).
    assert written is not None
    assert str(written["connection_id"]) == connection_id
    assert written["transactions_added"] == 3
    assert written["transactions_duplicate"] == 1
    assert written["transactions_rejected"] == 1
    assert written["snapshots_written"] == 1
    assert len(stored) == 4, "the row the account already held was written a second time"


@pytest.mark.anyio
async def test_SYN_S44_a_run_that_ends_in_a_transport_failure_is_failed_and_says_so_plainly(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S44`, `SYN-R47`, `SYN-R11`: `FAILED`, with the failure named and no credential in it.

    A bank that hangs up four times over leaves one `FAILED` run whose sentence is what went wrong
    (`SYN-R42` is where the four calls come from). The sentence names the failure rather than the
    address it was trying to reach: an Access URL — with the password that is the whole secret of
    the connection — and the pasted setup token appear in neither the record nor the response.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", DESCRIPTION, "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, _ = await a_mapped_connection(sam, token=sam_token, bank=bank)
            bank.drops = 99

            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            history = await sync.read_runs(sam, connection_id, token=sam_token)

        run_id = str(synced.json()["run"]["id"])
        row = await sync.run_row(database, run_id)

    assert synced.status_code == 200, synced.text
    assert synced.json()["run"]["outcome"] == "FAILED"
    assert row is not None
    assert row["outcome"] == "FAILED"
    assert row["error_text"]
    assert (row["transactions_added"], row["snapshots_written"]) == (0, 0)
    written = json.dumps(row, default=str) + synced.text + history.text
    for secret in every_secret_of(bank):
        assert secret not in written, "a run record held part of the credential"
    assert "authorization" not in written.lower()


@pytest.mark.anyio
async def test_SYN_S45_an_owner_reads_the_last_thirty_runs_and_a_member_or_viewer_may_not(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-S45`, `SYN-R48`, `SYN-R01`: thirty of thirty-one, newest first, and only for an Owner.

    Thirty-one runs are made — one an hour, so the history has an order of its own — and the read
    answers thirty of them, newest first, which is the bound `SYN-R48` names rather than a page size
    somebody chose. A `MEMBER` and a `VIEWER` are refused by role, in `SYN-R01`'s own words.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", DESCRIPTION, "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, _ = await a_mapped_connection(sam, token=sam_token, bank=bank)
            for hour in range(31):
                clock.set(NOW + timedelta(hours=hour))
                synced = await sync.sync_connection(sam, connection_id, token=sam_token)
                assert synced.status_code == 200, synced.text

            history = await sync.read_runs(sam, connection_id, token=sam_token)
            await identity.add_member(database, login_name="alex", created_at=NOW)
            await identity.add_member(database, login_name="pat", created_at=NOW, role=Role.VIEWER)

        assert history.status_code == 200, history.text
        runs = history.json()["runs"]
        assert len(runs) == 30, "thirty-one runs were made and thirty are read"
        assert [one["started_at"] for one in runs] == sorted(
            (one["started_at"] for one in runs), reverse=True
        )
        assert runs[0]["started_at"] == (NOW + timedelta(hours=30)).isoformat()
        assert runs[-1]["started_at"] == (NOW + timedelta(hours=1)).isoformat()

        for login_name, role in (("alex", Role.MEMBER), ("pat", Role.VIEWER)):
            async with api.joined(app, login_name=login_name) as (them, their_token):
                refused = await sync.read_runs(them, connection_id, token=their_token)
            assert refused.status_code == 403, refused.text
            assert refused.json()["error"]["code"] == "forbidden"
            assert "Only an Owner" in refused.json()["error"]["message"]
            assert role.value not in refused.json()["error"]["message"]


@pytest.mark.anyio
async def test_SYN_R22_the_history_names_when_the_next_manual_sync_is_allowed(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-R22`, `SYN-R46`: the hour is the server's, and the server is what names the moment.

    The approved run history draws the limit rather than hiding the control or failing after the
    click (decision 7 of `docs/mocks/phase-03-simplefin/README.md`), and a screen that worked the
    moment out for itself would be a second copy of `SYN-R22` that drifts from this one. So the
    answer the screen reads carries it, computed by `schedule.next_sync_allowed_at` — the same rule
    the refusal names in its sentence (`SYN-S21`).

    Two clauses of the rule are held here, and both were real faults in slice 3.8's own tests: the
    hour is measured from a *run* rather than from the connection's last attempt, so a connection
    that has only been validated (which is what `a_mapped_connection` does) has no limit at all; and
    the moment the field names moves with the run rather than with the clock, which is what makes it
    the limit rather than the passage of time.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", DESCRIPTION, "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, _ = await a_mapped_connection(sam, token=sam_token, bank=bank)
            # A claim and a validation are two calls to the bank and no run: nothing has been
            # synced, so no hour is running.
            before = await sync.read_runs(sam, connection_id, token=sam_token)
            assert before.json()["next_manual_sync_allowed_at"] is None

            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text
            history = await sync.read_runs(sam, connection_id, token=sam_token)
            # Half an hour later the limit is where it was: it belongs to the run, not to the read.
            clock.advance(timedelta(minutes=30))
            later = await sync.read_runs(sam, connection_id, token=sam_token)

    first_run = NOW.isoformat()
    assert history.json()["runs"][0]["started_at"] == first_run
    allowed = (NOW + MANUAL_LIMIT).isoformat()
    assert history.json()["next_manual_sync_allowed_at"] == allowed
    assert later.json()["next_manual_sync_allowed_at"] == allowed


@pytest.mark.anyio
async def test_SYN_S46_a_run_record_holds_no_transaction_description_and_no_credential(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S46`, `SYN-R49`, `SYN-R11`: the counts explain the run; the data is not in it.

    A run that stored a transaction described "ACME STORE 12" says nothing about what was stored:
    the record is the connection, the two times and the counts, so the description appears in
    neither the row nor the response the history answers with — and neither does any part of the
    credential. What holds the description is the transaction itself, which the test reads to prove
    the run really did store it.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", DESCRIPTION, "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            history = await sync.read_runs(sam, connection_id, token=sam_token)

        run_id = str(synced.json()["run"]["id"])
        row = await sync.run_row(database, run_id)
        stored = await accounts_api.transaction_rows(database, account_id=account_id)

    assert [one["description"] for one in stored] == [DESCRIPTION], "the row itself holds the text"
    assert row is not None
    written = json.dumps(row, default=str) + synced.text + history.text
    assert DESCRIPTION not in written, "a run record held a copy of a transaction"
    for secret in every_secret_of(bank):
        assert secret not in written, "a run record held part of the credential"
