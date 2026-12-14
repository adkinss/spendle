"""What a PayPal sync stores and reads: `PPL-S11`, `PPL-S13` to `PPL-S18` (slices 23.4 and 23.9).

A connection by sync is made, its USD balance is mapped to a linked account, and one sync runs
against the fake of `specs/014-paypal.md` section 4 over a real socket. Every assertion is a fact
about a stored row, a run's record or a refusal rather than about a double, and the fake's own
fixture is the one the tests work from: a payment received with a fee, a purchase and its card
funding credit, a pending row, a denied row and a reversed row.

`PPL-S11` is here as well, and it is the read's own half of `PPL-R10`: a page that fails part way
through a window leaves nothing stored and a failed run behind. It is in this file rather than in
`test_paypal_failures.py` because what it holds is about the read and what it writes, not about the
state a failure leaves a connection in.

The household's zone is `America/New_York`, which is `tests.support.api.SETUP_FIELDS`' own: the
fixture's payment is initiated at 03:30 UTC on 6 November, so its stored date is 5 November, which
is `PPL-S14`'s point rather than a coincidence of this file's.

The instant these tests call now is chosen so that *two* syncs read the same rows: the fake answers
the search by the range it is asked for, so a second sync's window (`SYN-R23`'s seven-day overlap,
measured from the household's date of the last success) has to hold the fixture's own rows as the
first sync's ninety days do. `NOW` is 8 November, and the fixture's rows are on 6 and 7 November.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest

from spendle.accounts.adapters import tables as account_tables
from spendle.shared.domain.timezone import Zone
from spendle.sync.domain.pieces import Piece, pieces_of
from spendle.sync.domain.window import window_for
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.paypal import a_paypal_connection, paypal_app
from tests.support.paypal_fake import BALANCES_PATH, PAGE_SIZE, FakePayPal, transaction

NOW = datetime(2026, 11, 8, 12, 0, tzinfo=UTC)
#: `SPD-R06`, `PPL-R08`: the household's zone, which is `tests.support.api.SETUP_FIELDS`' own, and
#: the one the pieces of a first window are cut on.
ZONE: Zone = "America/New_York"
#: `PPL-R09`: the currency the fake reports a balance in and the household keeps its money in.
USD = "USD"
#: `PPL-R16`: the other balance the fake reports, which this household cannot map.
EUR = "EUR"
#: The fixture's own rows (`tests.support.paypal_fake.default_transactions`), by the id PayPal gave.
THE_PAYMENT = "TX-1"
THE_FEE = "TX-1:fee"
THE_PURCHASE = "TX-2"
THE_FUNDING = "TX-3"
THE_PENDING = "TX-4"
THE_DENIED = "TX-5"
THE_REVERSED = "TX-6"
#: What one sync of the default fixture stores: the payment, its fee, the purchase, the funding
#: credit and the reversed row. The pending and the denied rows are neither stored nor counted.
THE_ROWS_A_SYNC_STORES = 5


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


class RecordedWaits:
    """`SYN-R42`: the waits a retry made, in the order it made them, and no real sleeping."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


@pytest.fixture
def waits() -> RecordedWaits:
    """The sleeper a test that meets a failure builds its application with (`SYN-R42`)."""
    return RecordedWaits()


#: `SYN-R23`, `PPL-S11`: how long after its last success the run of this test happens. The window
#: reaches from seven days before that date to the start of today, so a gap this long is 32 days
#: wide and is read in two pieces rather than one. It is also inside `IDN-R40`'s thirty-day session,
#: which the test keeps alive in two steps (see the test).
LATER_DAYS = 25


def the_pieces_of_the_window_the_run_will_ask_for() -> tuple[Piece, ...]:
    """`PPL-R08`: the pieces the window of the run this test makes is cut into.

    `SYN-R23` measures a window from seven days before the date of the connection's last success to
    the start of today — the validation read of `SYN-R08` is that last success, and the run happens
    `LATER_DAYS` later — and `pieces_of` cuts it into pieces of at most 31 days. The fixture of
    `PPL-S11` puts its rows in the second piece, so a page of it can be failed while a whole piece
    has already been read.
    """
    return pieces_of(
        window_for(now=NOW + timedelta(days=LATER_DAYS), last_successful_sync_at=NOW, zone=ZONE)
    )


async def a_mapped_connection(
    client: httpx.AsyncClient, *, token: str, name: str = "Shop PayPal"
) -> tuple[str, str]:
    """A connection by sync whose USD balance is mapped, and the account it feeds (`PPL-R09`).

    Two acts come first: the connection is made (`PPL-R02`) and the validation call of `SYN-R08` is
    what reads the balances, so the reported accounts exist before anything is mapped. A connection
    made by sync is stored *unchecked* and reports nothing until that read.

    The mapping names `WALLET` because that is the only type a balance at PayPal can be (`PPL-R04`
    as restated on 2026-12-14, `SYN-R15`): the helper's own default is a bank account's type, which
    this service's balance is not, and the act refuses it.
    """
    connection_id = await a_paypal_connection(client, token=token, name=name)
    answered = await sync.validate_connection(client, connection_id, token=token)
    assert answered.status_code == 200, answered.text
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    assert listed.status_code == 200, listed.text
    mapped = await sync.map_reported_account(
        client,
        connection_id,
        sync.reported_account_id_for(listed, USD),
        token=token,
        name="PayPal balance",
        type="WALLET",
    )
    assert mapped.status_code == 200, mapped.text
    return connection_id, str(mapped.json()["reported_account"]["spendle_account_id"])


async def one_sync(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None
) -> httpx.Response:
    """One sync through the route, whose answer is checked before its record is read."""
    ran = await sync.sync_connection(client, connection_id, token=token)
    assert ran.status_code == 200, ran.text
    return ran


async def the_only_run(database: TestDatabase) -> dict[str, Any]:
    """The one run this connection has (`SYN-R47`), read from the row rather than from an answer."""
    runs = await sync.run_rows(database)
    assert len(runs) == 1, f"{len(runs)} runs were recorded"
    return runs[0]


async def stored_rows(database: TestDatabase, account_id: str) -> dict[str, dict[str, Any]]:
    """Every stored row of one account, keyed by the source id it was stored under (`ACC-R25`)."""
    return {
        str(row["source_id"]): row
        for row in await accounts_api.transaction_rows(database, account_id=account_id)
    }


@pytest.mark.anyio
async def test_PPL_S13_only_a_completed_or_reversed_row_is_stored(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S13`, `PPL-R12`: the `S` and `V` rows are stored; the `P` and `D` rows are not counted.

    The fake answers with a completed payment, a completed purchase, a completed funding credit, a
    pending row, a denied row and a reversed row. What is stored is every row that happened, the
    reversal among them — PayPal sends a reversal as a row of its own, so it is stored as completed
    — and a pending or denied row is passed over *silently*: it is not a row Spendle refused, and
    counting it would make a run's rejections say something about PayPal's own bookkeeping.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token)
            await one_sync(sam, connection_id, token=sam_token)

        stored = await stored_rows(database, account_id)

    assert set(stored) == {
        THE_PAYMENT,
        THE_FEE,
        THE_PURCHASE,
        THE_FUNDING,
        THE_REVERSED,
    }
    assert THE_PENDING not in stored, "a pending row was stored"
    assert THE_DENIED not in stored, "a denied row was stored"
    run = await the_only_run(database)
    assert run["outcome"] == "SUCCEEDED"
    assert run["transactions_added"] == THE_ROWS_A_SYNC_STORES
    assert run["transactions_rejected"] == 0, "a pending or denied row was counted as rejected"


@pytest.mark.anyio
async def test_PPL_S14_a_row_is_dated_amounted_named_and_keyed_as_the_rule_says(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S14`, `PPL-R13`: 5 November, minor units, the other party's name, the source id.

    The payment is initiated at 03:30 UTC on 6 November, which is the evening of 5 November in New
    York: the date is the household's own (`SYN-R35`) and never the UTC day. The payee is the other
    party's name, and the description is that name too, because the rule's first of three is the
    name rather than the subject the row also carries.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token)
            await one_sync(sam, connection_id, token=sam_token)

        stored = await stored_rows(database, account_id)

    payment = stored[THE_PAYMENT]
    assert payment["posted_date"] == date(2026, 11, 5)
    assert payment["amount_minor"] == 10000
    assert payment["description"] == "Ada Lovelace"
    assert payment["payee"] == "Ada Lovelace"
    assert payment["origin"] == "SYNC"
    # A row with no name and no subject is described by PayPal's own words for its T-code.
    assert stored[THE_PURCHASE]["description"] == "Express Checkout"
    assert stored[THE_PURCHASE]["payee"] is None


@pytest.mark.anyio
async def test_PPL_S15_a_payment_and_its_fee_are_two_rows_that_add_up(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S15`, `PPL-R14`: `ID` and `ID:fee`, on one date, adding up to the net PayPal moved.

    The payment is +$100.00 with a fee of -$3.20, so the two rows are the gross and the fee and
    together they are the $96.80 that reached the wallet. The fee row is named by PayPal's own words
    and carries no payee: the fee was paid to PayPal, which is not the other party of the row.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token)
            await one_sync(sam, connection_id, token=sam_token)

        stored = await stored_rows(database, account_id)

    payment = stored[THE_PAYMENT]
    fee = stored[THE_FEE]
    assert payment["amount_minor"] == 10000
    assert fee["amount_minor"] == -320
    assert fee["description"] == "PayPal fee"
    assert fee["payee"] is None
    assert fee["posted_date"] == payment["posted_date"]
    assert fee["origin"] == "SYNC"
    assert payment["amount_minor"] + fee["amount_minor"] == 9680, "the pair is not the net"


@pytest.mark.anyio
async def test_PPL_S16_a_funding_credit_is_left_out_of_reports_and_stays_cleared(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S16`, `PPL-R15`, `SPD-R18`: the funding credit is flagged, and a member's clear wins.

    A purchase of -$42.00 and its `T0700` funding credit of +$42.00 arrive together, so the wallet's
    balance does not move: the credit is stored with "leave out of reports" set and the purchase is
    counted as spending. Then a member clears the flag, and the next sync reads the same row again
    and leaves it exactly as the member left it — a sync adds what is new and never rewrites a
    stored row (`SYN-R38`, `SYN-R40`), so the flag is not set a second time.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token)
            await one_sync(sam, connection_id, token=sam_token)
            stored = await stored_rows(database, account_id)

            assert stored[THE_FUNDING]["amount_minor"] == 4200
            assert stored[THE_FUNDING]["excluded_from_reports"] is True
            assert stored[THE_PURCHASE]["amount_minor"] == -4200
            assert stored[THE_PURCHASE]["excluded_from_reports"] is False, "a purchase is counted"

            cleared = await accounts_api.edit_transaction(
                sam,
                str(stored[THE_FUNDING]["id"]),
                token=sam_token,
                excluded_from_reports=False,
            )
            assert cleared.status_code == 200, cleared.text
            second = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            assert second.status_code == 200, second.text
            assert second.json()["run"]["duplicates"] == THE_ROWS_A_SYNC_STORES

        after = await stored_rows(database, account_id)

    assert after[THE_FUNDING]["excluded_from_reports"] is False, "a sync set the flag again"
    assert after[THE_FUNDING]["amount_minor"] == 4200


@pytest.mark.anyio
async def test_PPL_S17_a_row_in_another_currency_is_not_stored_and_the_run_names_it(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S17`, `PPL-R16`, `SYN-R17`: EUR is not stored, counted as rejected, and named.

    The household keeps one currency (`SPD-R07`), so a row PayPal reports in EUR is not stored and
    the run says how many it passed over and which currency they were in. The balance in EUR is the
    same rule's other half: it is reported as an account that cannot be mapped, and the refusal
    names the currency a member has to know about.
    """
    euro_row = transaction(
        "TX-EUR",
        initiated_at="2026-11-06T09:00:00+00:00",
        amount="25.00",
        currency=EUR,
        subject="A euro payment",
    )
    with FakePayPal(transactions=[euro_row]) as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token)
            await one_sync(sam, connection_id, token=sam_token)

            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            refused = await sync.map_reported_account(
                sam,
                connection_id,
                sync.reported_account_id_for(listed, EUR),
                token=sam_token,
                name="PayPal EUR",
            )
            assert refused.status_code == 422, refused.text
            refusal = refused.json()["error"]
            assert refusal["code"] == "reported_account_currency_is_not_the_households"
            assert EUR in refusal["message"], "the refusal does not name the currency"

        assert await accounts_api.transaction_rows(database, account_id=account_id) == []

    run = await the_only_run(database)
    assert run["outcome"] == "SUCCEEDED", "a foreign row failed the run rather than being counted"
    assert run["transactions_rejected"] == 1
    assert run["transactions_added"] == 0
    assert run["error_text"] == f"1 rejected: a row in {EUR}."


@pytest.mark.anyio
async def test_PPL_S18_the_same_window_twice_stores_nothing_and_counts_every_duplicate(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S18`, `PPL-R17`, `SYN-R38`: the second sync adds no row and counts every duplicate.

    `SYN-R38`'s "running the same window twice SHALL leave the data identical" is what a source's
    own id is for: the row is recognised by the account and the id PayPal gave it, the fee row by
    its own `:fee` id, and nothing is rewritten. The stored rows are compared row for row, so a
    second sync that changed one fails rather than passes.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token)
            first = await one_sync(sam, connection_id, token=sam_token)
            assert first.json()["run"]["added"] == THE_ROWS_A_SYNC_STORES
            assert first.json()["run"]["duplicates"] == 0
            stored = await accounts_api.transaction_rows(database, account_id=account_id)

            second = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            assert second.status_code == 200, second.text
            assert second.json()["run"]["added"] == 0
            assert second.json()["run"]["duplicates"] == THE_ROWS_A_SYNC_STORES

        assert await accounts_api.transaction_rows(database, account_id=account_id) == stored

    runs = await sync.run_rows(database)
    assert [run["transactions_added"] for run in runs] == [THE_ROWS_A_SYNC_STORES, 0]
    assert [run["transactions_duplicate"] for run in runs] == [0, THE_ROWS_A_SYNC_STORES]


@pytest.mark.anyio
async def test_PPL_S11_a_page_that_fails_part_way_leaves_nothing_stored_and_the_run_failed(
    database: TestDatabase, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`PPL-S11`, `PPL-R10`: the second page of the second piece fails, so nothing is written.

    The connection is validated and its balance mapped (`PPL-R09`), and the run happens `LATER_DAYS`
    later: `SYN-R23` reaches from seven days before the date of that last success to the start of
    today, so the window is read in two pieces (`PPL-R08`) and the fixture holds two pages of the
    second one. The failure therefore lands part way through the read rather than on its first call:
    a whole piece and a page of the next are read, and neither they nor the balances are stored. The
    rows and the balances arrive as one answer or not at all — the read's half of `PPL-R10` — and
    the run is recorded as failed with the sentence the failure carried (`SYN-R47`).

    The page fails however often it is asked, so `SYN-R42`'s retries meet it too and spend their
    waits for nothing: the test hands in the sleeper, so those waits are recorded rather than slept.
    """
    second = the_pieces_of_the_window_the_run_will_ask_for()[1]
    rows = [
        transaction(
            f"BULK-{index:05d}",
            initiated_at=(second.since + timedelta(minutes=index)).isoformat(),
            amount="1.00",
        )
        # One row more than a page holds, so this piece answers with a second page to fail
        # (`PAGE_SIZE`).
        for index in range(PAGE_SIZE + 1)
    ]
    with FakePayPal(transactions=rows) as paypal:
        paypal.fail_page = (2, 2)
        app = paypal_app(database, paypal=paypal, clock=clock, sleeper=waits)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token)
            snapshots = await accounts_api.rows(database, account_tables.balance_snapshots)
            balance_reads = [one for one in paypal.requests if one.path == BALANCES_PATH]

            # `IDN-R40`: a session ends after fourteen days of no use, and after thirty days
            # whatever happens, so the run is reached in two steps with the household's own read
            # between them — which is how a session stays alive over a month in a real deployment.
            clock.set(NOW + timedelta(days=13))
            assert (await sync.read_connections(sam)).status_code == 200
            clock.set(NOW + timedelta(days=LATER_DAYS))
            failed = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert failed.status_code == 200, failed.text
            assert failed.json()["run"]["outcome"] == "FAILED", failed.text

        stored = await stored_rows(database, account_id)
        after = await accounts_api.rows(database, account_tables.balance_snapshots)
        run = await the_only_run(database)

    assert stored == {}, "a read that failed part way stored a transaction"
    assert after == snapshots, "a read that failed part way stored a balance"
    assert run["transactions_added"] == 0
    assert run["error_text"], "the failed run carries no sentence"

    # The failure really was the second page of the second piece: the read began at the first
    # piece's first page, reached both pages of the second, and never asked for the balances, which
    # come after every piece (`PPL-R09`) — which is why no snapshot is stored.
    first, second = the_pieces_of_the_window_the_run_will_ask_for()[:2]
    asked = [
        (one.query["start_date"][0], one.query["page"][0]) for one in paypal.transaction_requests
    ]
    assert asked[0] == (first.since.isoformat(), "1"), "the read did not begin at the first page"
    assert (second.since.isoformat(), "1") in asked, "the second piece's first page was not read"
    assert (second.since.isoformat(), "2") in asked, "the page that failed was never asked for"
    assert [one for one in paypal.requests if one.path == BALANCES_PATH] == balance_reads, (
        "the failed run read the balances"
    )
