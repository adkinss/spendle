"""The sync, through the route: `SYN-S15`, `S19`, `S22` to `S25` and `S36` to `S42` (slice 3.6).

A member claims a connection, the bank's answer is written down as the source reported it, and the
Owner maps the account Spendle should track. Then one sync runs: it asks for a window, fetches the
balances and the transactions together, stores what the Owner has mapped, skips what it already has,
and leaves a run behind whose counts explain it. Everything here goes through the real HTTP layer,
over a database the real migrations made, against the fake bank of `003` section 4 over a real
socket — so "three rows exist with origin `SYNC`" and "the second sync stored nothing" are facts
about rows rather than about a double.

Three things this file does not hold, and none of them is an omission. `SYN-S20` is the daily job at
the household's sync hour and `SYN-S21` is the once-an-hour limit on a manual sync: both are the
scheduler's, which is slice 3.8, and the plan's line for that slice says so. `SYN-S43` to `S46` are
slice 3.7's. What this file does hold of `SYN-R47` is named after the requirement rather than after
a scenario, because the scenario that reads a run's record is `SYN-S43`, which is written where the
counts it names are produced — the failure slice.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.accounts.adapters import tables as account_tables
from spendle.sync.domain.schedule import MANUAL_LIMIT
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
YESTERDAY = NOW - timedelta(days=1)
NAME = "Northfield Bank"
CHECKING = ("1291-8823", "Everyday Checking", "USD")
TRAVEL = ("5510-2210", "Euro Travel", "EUR")
#: Three transactions, and the instants the rules about dates are read against. The third posted at
#: 03:00 UTC on 1 December, which is the evening of 30 November in the household's zone.
FIRST_POSTED = datetime(2026, 11, 30, 14, 0, tzinfo=UTC)
SECOND_POSTED = datetime(2026, 11, 22, 18, 30, tzinfo=UTC)
THIRD_POSTED = datetime(2026, 12, 1, 3, 0, tzinfo=UTC)
#: The balance the fixture reports, and the instant it belongs to (`SYN-S24`).
REPORTED_BALANCE = "4215.60"
REPORTED_BALANCE_AT = datetime.fromtimestamp(sync.A_BALANCE_DATE, tz=UTC)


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


async def a_connection_the_bank_answered_for(
    client: httpx.AsyncClient, *, token: str, bank: FakeBank, name: str = NAME
) -> str:
    """A claimed connection whose validation succeeded, so its accounts are written down (`R14`).

    Two acts of slices 3.3 and 3.4: the claim, and the one call that proves the credential works.
    That call is also the one `SYN-R14` records the answer of, so every test below starts from what
    the bank reported rather than from rows a helper wrote by hand.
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


def the_three_rows() -> tuple[dict[str, object], ...]:
    """`SYN-S36`'s three transactions, as the bank reports them."""
    return (
        sync.a_reported_transaction(
            "1291-8823-1",
            posted=sync.epoch_of(FIRST_POSTED),
            amount="100.23",
            description="ACME STORE 12",
            payee="Acme Store",
        ),
        sync.a_reported_transaction(
            "1291-8823-2",
            posted=sync.epoch_of(SECOND_POSTED),
            amount="-4.005",
            description="COFFEE BAR",
        ),
        sync.a_reported_transaction(
            "1291-8823-3",
            posted=sync.epoch_of(THIRD_POSTED),
            amount="2500.00",
            description="PAYROLL",
        ),
    )


def an_answer_with(
    transactions: tuple[dict[str, object], ...],
    *,
    balance: str = sync.A_BALANCE,
    balance_date: int = sync.A_BALANCE_DATE,
) -> str:
    """An Account Set reporting the checking account with these transactions (`SYN-R24`)."""
    return sync.an_account_set_of(
        sync.a_reported_account(
            *CHECKING, balance=balance, balance_date=balance_date, transactions=transactions
        )
    )


def a_reported_row(id: str, description: str, amount: str) -> dict[str, object]:
    """One reported transaction on the first posted instant, for a test about something else."""
    return sync.a_reported_transaction(
        id, posted=sync.epoch_of(FIRST_POSTED), amount=amount, description=description
    )


@pytest.mark.anyio
async def test_SYN_S22_a_connection_that_has_never_synced_asks_for_the_last_ninety_days(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S22`, `SYN-R23`, `SYN-R14`: the first sync's window, and the request that carries it.

    A claimed connection that has never had a successful sync asks for ninety days, both ends at
    midnight in the household's zone: 30 August 04:00 UTC, which is midnight in New York in August,
    and 28 November 05:00 UTC, which is midnight there in November. The sync writes down what the
    bank reported as well, so its accounts can be mapped afterwards without a second call.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await sync.a_claimed_connection(
                sam, token=sam_token, bank=bank, name=NAME
            )
            reached = len(bank.requests)

            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text

            assert len(bank.requests) == reached + 1, "one sync is one call to the bank"
            asked = bank.requests[-1]
            assert (asked.method, asked.path) == ("GET", "/simplefin/accounts")
            assert asked.query["start-date"] == [
                str(sync.epoch_of(datetime(2026, 8, 30, 4, 0, tzinfo=UTC)))
            ]
            assert asked.query["end-date"] == [
                str(sync.epoch_of(datetime(2026, 11, 28, 5, 0, tzinfo=UTC)))
            ]

        assert [row["source_account_id"] for row in await sync.reported_account_rows(database)] == [
            "1291-8823",
            "5510-2210",
        ]


@pytest.mark.anyio
async def test_SYN_S23_a_later_sync_starts_a_week_before_the_last_successful_one(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-S23`, `SYN-R23`: seven days of overlap, measured from the last success's household date.

    The connection's last successful sync was on 27 November and the sync runs on the 28th, so the
    window starts on the 20th. The validation call of the 27th is that success — the consequence
    slice 3.5 recorded when it made a successful attempt write `last_successful_sync_at` — which is
    why this test starts the clock a day earlier rather than arranging a row by hand.
    """
    clock.set(YESTERDAY)
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank
            )

            clock.set(NOW)
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text

            asked = bank.requests[-1]
            assert asked.query["start-date"] == [
                str(sync.epoch_of(datetime(2026, 11, 20, 5, 0, tzinfo=UTC)))
            ]
            assert asked.query["end-date"] == [
                str(sync.epoch_of(datetime(2026, 11, 28, 5, 0, tzinfo=UTC)))
            ]


@pytest.mark.anyio
async def test_SYN_S24_one_balance_snapshot_is_recorded_with_its_own_date_and_the_sync_time(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S24`, `SYN-R24`, `SYN-R39`: one snapshot per reported account the sync stores.

    The reported balance, the date it belongs to in the household's zone and both times: when the
    balance was taken — the instant the source reported it for — and when the sync ran (`ACC-R16`).
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)

    assert synced.status_code == 200, synced.text
    held = await accounts_api.rows(database, account_tables.balance_snapshots)
    assert [(str(row["account_id"]), row["balance_minor"]) for row in held] == [
        (account_id, 421560)
    ]
    assert held[0]["balance_date"] == date(2026, 11, 29)
    assert held[0]["taken_at"] == REPORTED_BALANCE_AT
    assert held[0]["synced_at"] == NOW


@pytest.mark.anyio
async def test_SYN_S25_a_sync_asks_for_no_pending_transactions(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S25`, `SYN-R25`: the `pending` parameter is left unset, and the window is set.

    Version 1 has no pending state, so asking for one would store rows nothing can show: the request
    carries the two dates and nothing else (`SPD-R16`).
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, _ = await a_mapped_connection(sam, token=sam_token, bank=bank)
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)

    assert synced.status_code == 200, synced.text
    assert sorted(bank.requests[-1].query) == ["end-date", "start-date"]


@pytest.mark.anyio
async def test_SYN_S36_three_reported_rows_are_stored_and_a_second_sync_stores_none(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-S36`, `SYN-R34`, `SYN-R38`: origin `SYNC`, the source's own ids, and no second row.

    The three rows are stored with the reported ids as their source ids and with the dates the
    household saw; the run says three added and no duplicates; and the same window fetched again
    stores nothing at all and counts three duplicates, which is `SYN-R38`'s "running the same window
    twice SHALL leave the data identical".
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with(the_three_rows())
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)

            first = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert first.status_code == 200, first.text
            assert first.json()["run"]["added"] == 3
            assert first.json()["run"]["duplicates"] == 0
            stored = await accounts_api.transaction_rows(database, account_id=account_id)

            second = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            assert second.status_code == 200, second.text
            assert second.json()["run"]["added"] == 0
            assert second.json()["run"]["duplicates"] == 3

        assert await accounts_api.transaction_rows(database, account_id=account_id) == stored
        # Keyed by the source's own id, because two of the three are on the same household date: the
        # third posted at 03:00 UTC on 1 December, which is the evening of 30 November in New York
        # (`SYN-R35`), and the order of two rows on one day is the list's own business.
        assert {
            row["source_id"]: (row["origin"], row["amount_minor"], row["posted_date"])
            for row in stored
        } == {
            "1291-8823-1": ("SYNC", 10023, date(2026, 11, 30)),
            "1291-8823-2": ("SYNC", -401, date(2026, 11, 22)),
            "1291-8823-3": ("SYNC", 250000, date(2026, 11, 30)),
        }


@pytest.mark.anyio
async def test_SYN_S37_a_posted_instant_becomes_the_households_date(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S37`, `SYN-R35`: 03:00 UTC on 1 December is 30 November where the household is.

    The transaction posted in the evening of the household's day, and its stored date is that day —
    not the UTC one — which is `SPD-R04`'s calendar date read where the household is.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with(
            (
                sync.a_reported_transaction(
                    "1291-8823-9",
                    posted=sync.epoch_of(THIRD_POSTED),
                    amount="-12.34",
                    description="LATE NIGHT",
                ),
            )
        )
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text

        stored = await accounts_api.transaction_rows(database, account_id=account_id)

    assert [row["posted_date"] for row in stored] == [date(2026, 11, 30)]


@pytest.mark.anyio
async def test_SYN_S38_amounts_become_minor_units_and_the_impossible_ones_are_rejected(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S38`, `SYN-R36`, `ACC-R26`: two amounts stored, an amount of zero and a non-number not.

    `"100.23"` is 10023 and `"-4.005"` is -401, both by the rounding rule a file import uses
    (`SPD-R02`). An amount of zero is refused by `ACC-R26` — the rule is about transactions, not
    about how one was entered — and an amount that is not a number cannot be read at all: both are
    counted among the run's rejections, and neither stops the other two being stored.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with(
            (
                sync.a_reported_transaction(
                    "t-1",
                    posted=sync.epoch_of(FIRST_POSTED),
                    amount="100.23",
                    description="ACME STORE 12",
                ),
                sync.a_reported_transaction(
                    "t-2",
                    posted=sync.epoch_of(FIRST_POSTED),
                    amount="-4.005",
                    description="COFFEE BAR",
                ),
                sync.a_reported_transaction(
                    "t-3",
                    posted=sync.epoch_of(FIRST_POSTED),
                    amount="0.00",
                    description="NOTHING MOVED",
                ),
                sync.a_reported_transaction(
                    "t-4",
                    posted=sync.epoch_of(FIRST_POSTED),
                    amount="twelve",
                    description="NOT A NUMBER",
                ),
            )
        )
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text

            assert synced.json()["run"]["added"] == 2
            assert synced.json()["run"]["rejected"] == 2

        stored = await accounts_api.transaction_rows(database, account_id=account_id)

    assert sorted((row["source_id"], row["amount_minor"]) for row in stored) == [
        ("t-1", 10023),
        ("t-2", -401),
    ]


@pytest.mark.anyio
async def test_SYN_S39_the_description_stays_as_first_reported_and_a_payee_is_stored(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-S39`, `SYN-R37`: the description exactly as reported, the payee beside it, and neither
    of the two ever rewritten.

    The source's own text is stored exactly as reported, and the payee it gave is stored with it. A
    later answer whose description differs changes nothing: the row's identity is the source's id
    (`SYN-R34`), so the second sighting is a duplicate and a duplicate is not an edit (`SYN-R38`).
    """
    description = "  SQ *COFFEE  CO. "
    with FakeBank() as bank:
        bank.account_set = an_answer_with(
            (
                sync.a_reported_transaction(
                    "t-1",
                    posted=sync.epoch_of(FIRST_POSTED),
                    amount="-4.005",
                    description=description,
                    payee="Coffee Bar",
                ),
            )
        )
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            first = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert first.status_code == 200, first.text

            bank.account_set = an_answer_with(
                (
                    sync.a_reported_transaction(
                        "t-1",
                        posted=sync.epoch_of(FIRST_POSTED),
                        amount="-4.005",
                        description="SQ COFFEE (LONDON)",
                        payee="Someone Else",
                    ),
                )
            )
            second = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            assert second.status_code == 200, second.text

        stored = await accounts_api.transaction_rows(database, account_id=account_id)

    assert [row["description"] for row in stored] == [description]
    assert [row["payee"] for row in stored] == ["Coffee Bar"]
    assert second.json()["run"]["duplicates"] == 1


@pytest.mark.anyio
async def test_SYN_S40_a_members_own_fields_survive_a_sync(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-S40`, `SYN-R40`: the category, the payee, the note and the flag are the member's.

    A member sets three of them on a synced row, and the next sync returns the same transaction. It
    is a duplicate, so nothing is written at all — which is how the member's own values survive
    (`ACC-R22`) and how the run's `updated` count stays zero.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with(the_three_rows())
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            first = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert first.status_code == 200, first.text

            stored = await accounts_api.transaction_rows(database, account_id=account_id)
            row_id = str(stored[0]["id"])
            changed = await accounts_api.edit_transaction(
                sam,
                row_id,
                token=sam_token,
                payee="The member's own payee",
                note="and the member's own note",
                excluded_from_reports=True,
            )
            assert changed.status_code == 200, changed.text

            second = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            assert second.status_code == 200, second.text

        after = await accounts_api.transaction_row(database, row_id)
        assert second.json()["run"]["updated"] == 0

    assert after is not None
    assert (after["payee"], after["note"], after["excluded_from_reports"]) == (
        "The member's own payee",
        "and the member's own note",
        True,
    )


@pytest.mark.anyio
async def test_SYN_S41_the_latest_balance_date_is_the_balance_in_use(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-S41`, `SYN-R39`, `ACC-R14`: the snapshot with the latest date, and both of its times.

    A sync reports a balance for 10 November and a later one reports 20 November, so the account's
    balance is the later figure, with its own date and the time of the sync that reported it — not
    the latest row written, which is the distinction the ordering rule exists for.
    """
    earlier = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
    later = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
    with FakeBank() as bank:
        bank.account_set = an_answer_with((), balance="100.00", balance_date=sync.epoch_of(earlier))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            first = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert first.status_code == 200, first.text

            bank.account_set = an_answer_with(
                (), balance="250.00", balance_date=sync.epoch_of(later)
            )
            second = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            assert second.status_code == 200, second.text

            read = await accounts_api.read_account(sam, account_id)
            assert read.status_code == 200, read.text
            balance = read.json()["account"]["balance"]

        snapshots = await accounts_api.rows(database, account_tables.balance_snapshots)

    assert (balance["minor_units"], balance["as_of"]) == (25000, "2026-11-20")
    # The second sync is an hour after the first (`SYN-R22`), and the time the balance is shown
    # with is the time of the sync that reported it (`ACC-R16`).
    assert balance["last_synced_at"] == (NOW + MANUAL_LIMIT).isoformat()
    assert sorted(row["balance_date"] for row in snapshots) == [
        date(2026, 11, 10),
        date(2026, 11, 20),
    ]


@pytest.mark.anyio
async def test_SYN_S42_a_sync_leaves_a_manual_account_and_its_rows_exactly_as_they_were(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S42`, `SYN-R40`, `SYN-R44`: a manual account, its rows, and a sync that touches neither.

    The sync writes into the accounts it has been told to track and nowhere else, so an account
    nothing reported is not merely unchanged in its fields: no row of it is read, written or
    deleted, which is what "exactly as they were" asks to be shown.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with(the_three_rows())
        async with api.signed_in(app) as (sam, sam_token):
            made = await accounts_api.create_account(
                sam, token=sam_token, name="Cash", opening_balance="50.00"
            )
            manual_id = str(made.json()["account"]["id"])
            entered = await accounts_api.create_transaction(
                sam,
                token=sam_token,
                account_id=manual_id,
                posted_date="2026-11-25",
                amount="-9.99",
                description="Farmers market",
            )
            assert entered.status_code == 201, entered.text
            before = await accounts_api.account_row(database, manual_id)
            before_rows = await accounts_api.transaction_rows(database, account_id=manual_id)

            connection_id, _ = await a_mapped_connection(sam, token=sam_token, bank=bank)
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text

        assert await accounts_api.account_row(database, manual_id) == before
        assert await accounts_api.transaction_rows(database, account_id=manual_id) == before_rows


@pytest.mark.anyio
async def test_SYN_S15_only_a_mapped_account_is_synced_and_an_ignored_one_is_not(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S15`, `SYN-R15`, `SYN-R16`: what the Owner decided decides what is stored.

    Both accounts report transactions, and one call answers for both: the mapped account's row is
    stored and the ignored account's is not stored at all. `SYN-R15`'s "only mapped accounts are
    synced" is therefore a decision the run reads rather than a second call to the bank, and the
    account that was ignored left nothing behind (`SYN-R16`).
    """
    with FakeBank() as bank:
        bank.account_set = sync.an_account_set_of(
            sync.a_reported_account(
                *CHECKING, transactions=(a_reported_row("1291-8823-1", "ACME STORE 12", "100.23"),)
            ),
            sync.a_reported_account(
                *TRAVEL, transactions=(a_reported_row("5510-2210-1", "HOTEL IN LISBON", "-88.00"),)
            ),
        )
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank
            )
            account_id = await map_an_account(sam, connection_id, token=sam_token)
            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            ignored = await sync.ignore_reported_account(
                sam, connection_id, sync.reported_account_id_for(listed, TRAVEL[0]), token=sam_token
            )
            assert ignored.status_code == 200, ignored.text

            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text

        every_row = await accounts_api.transaction_rows(database)

    assert [(row["source_id"], str(row["account_id"])) for row in every_row] == [
        ("1291-8823-1", account_id)
    ]
    assert synced.json()["run"]["added"] == 1


@pytest.mark.anyio
async def test_SYN_S19_an_unmapped_account_stops_syncing_and_keeps_its_history(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-S19`, `SYN-R20`, `SYN-R13`: the unmap stops the syncing and takes nothing away.

    The account is mapped, a sync stores its rows, and then the Owner unmaps it. A later sync —
    whose answer reports a transaction the first one did not — stores nothing for the account and
    counts nothing, and the rows that were already there are every one of them still there: the
    linked account keeps its history, and what stopped is the syncing.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with(the_three_rows())
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            first = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert first.status_code == 200, first.text
            kept = await accounts_api.transaction_rows(database, account_id=account_id)
            assert len(kept) == 3

            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            row_id = sync.reported_account_id_for(listed, CHECKING[0])
            unmapped = await sync.unmap_reported_account(
                sam, connection_id, row_id, token=sam_token
            )
            assert unmapped.status_code == 200, unmapped.text

            bank.account_set = an_answer_with(
                (a_reported_row("1291-8823-4", "AFTER THE UNMAP", "-5.00"), *the_three_rows())
            )
            later = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            assert later.status_code == 200, later.text

        assert later.json()["run"]["added"] == 0
        assert later.json()["run"]["duplicates"] == 0
        assert await accounts_api.transaction_rows(database, account_id=account_id) == kept
        assert await accounts_api.account_row(database, account_id) is not None


@pytest.mark.anyio
async def test_SYN_R26_a_sync_does_not_call_a_bank_that_is_waiting_for_the_owner(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-R26`, `SYN-R30`: `PAYMENT_DUE` and `NEEDS_REATTACH` are refused, in the state's words.

    Both states end with an act only the Owner can make — settling a lapsed subscription, or
    claiming a fresh setup token — so a run for either would be a request the spec forbids rather
    than one that merely fails. The refusal names the state's meaning, no request reaches the bank,
    and no run is recorded.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank
            )

            bank.accounts_status = 402
            lapsed = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert lapsed.json()["connection"]["state"] == "PAYMENT_DUE"
            refused = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert refused.status_code == 409, refused.text
            assert refused.json()["error"]["code"] == "connection_waits_for_the_owner"
            assert refused.json()["error"]["message"] == lapsed.json()["connection"]["state_text"]

            bank.accounts_status = 403
            revoked = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert revoked.json()["connection"]["state"] == "NEEDS_REATTACH"
            reached = len(bank.requests)

            also_refused = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert also_refused.status_code == 409, also_refused.text
            assert also_refused.json()["error"]["code"] == "connection_waits_for_the_owner"
            assert len(bank.requests) == reached, "a refused sync called the bank"

        assert await sync.run_rows(database) == []


@pytest.mark.anyio
async def test_SYN_R47_a_run_records_its_connection_its_two_times_and_its_counts(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-R47`: the connection, the start and the end, the outcome, the counts, and no sentence.

    Every fact the requirement lists is in the row, and nothing else is: no credential and no
    transaction description, because a run record is not a second copy of the data (`SYN-R49`).
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with(the_three_rows())
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text
            facts = synced.json()["run"]

        held = await sync.run_rows(database)

    assert len(held) == 1
    run = held[0]
    assert str(run["connection_id"]) == connection_id
    assert (run["started_at"], run["ended_at"]) == (NOW, NOW)
    assert run["outcome"] == "SUCCEEDED"
    assert (run["transactions_added"], run["transactions_updated"]) == (3, 0)
    assert (run["transactions_duplicate"], run["transactions_rejected"]) == (0, 0)
    assert run["snapshots_written"] == 1
    assert run["error_text"] is None
    assert facts == {
        "id": str(run["id"]),
        "connection_id": connection_id,
        "started_at": NOW.isoformat(),
        "ended_at": NOW.isoformat(),
        "outcome": "SUCCEEDED",
        "added": 3,
        "updated": 0,
        "duplicates": 0,
        "rejected": 0,
        "snapshots": 1,
        # `PLD-R16`, added on 2026-12-16: SimpleFIN's run counts nothing the bank said later.
        "changed_at_bank": 0,
        "withdrawn_at_bank": 0,
        "before_the_switch": 0,
        "error_text": None,
    }
    assert await accounts_api.transaction_rows(database, account_id=account_id) != []


@pytest.mark.anyio
async def test_SYN_R47_a_run_that_failed_names_what_happened_and_stores_nothing(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-R47`, `SYN-R44`, `SYN-R32`: a `402` is a failed run, and a failed run changes no row.

    The connection was `ACTIVE` when the sync ran, so the bank was called once and answered `402`.
    The run is recorded as `FAILED` with the sentence about what the bank answered and with counts
    of zero, because nothing was stored — `SYN-R44`'s promise, and the reason a failed run has no
    counts of its own.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with(the_three_rows())
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)

            bank.accounts_status = 402
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text

            listed = await sync.read_connections(sam)

        held = await sync.run_rows(database)

    assert [one["state"] for one in listed.json()["connections"]] == ["PAYMENT_DUE"]
    assert len(held) == 1
    assert held[0]["outcome"] == "FAILED"
    assert held[0]["error_text"]
    assert "402" in str(held[0]["error_text"])
    assert (
        held[0]["transactions_added"],
        held[0]["transactions_duplicate"],
        held[0]["snapshots_written"],
    ) == (0, 0, 0)
    assert await accounts_api.transaction_rows(database, account_id=account_id) == []


@pytest.mark.anyio
async def test_ACC_S64_a_rename_of_a_linked_account_survives_the_next_sync(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S64`, `ACC-R63`, `SYN-R14`: the member's own name, and a re-report that cannot undo it.

    The linked account is renamed, and then the connection syncs again and reports the same account.
    The rename writes one column of Spendle's own row (`ACC-R63`) and the re-report upserts the sync
    area's row (`SYN-R14`), so the two never meet: the account still reads what the member called
    it, and the name the source reported is exactly what it was.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)

            renamed = await accounts_api.rename_account(
                sam, account_id, name="Personal Loan", token=sam_token
            )
            assert renamed.status_code == 200, renamed.text

            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text

        held = await accounts_api.account_row(database, account_id)
        assert held is not None
        assert held["name"] == "Personal Loan"
        reported = {
            row["source_account_id"]: row for row in await sync.reported_account_rows(database)
        }
        assert reported[CHECKING[0]]["name"] == CHECKING[1]


@pytest.mark.anyio
async def test_ACC_S66_a_linked_accounts_page_shows_the_name_the_bank_reported(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S66`, `ACC-R64`, `ACC-R63`: what the bank calls it, beside what the member calls it.

    The linked account is renamed, so the two names differ and the account's answer carries both:
    what the member calls it and the name the connection last reported (`SYN-R14`). A manual account
    has no connection and so no reported name, and its answer carries none — which is what
    `ACC-R64`'s "SHALL NOT show one for a manual account" is read as.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            _, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            renamed = await accounts_api.rename_account(
                sam, account_id, name="Personal Loan", token=sam_token
            )
            assert renamed.status_code == 200, renamed.text
            manual = await accounts_api.create_account(sam, token=sam_token, name="Cash")
            manual_id = str(manual.json()["account"]["id"])

            linked_page = await accounts_api.read_account(sam, account_id)
            assert linked_page.status_code == 200, linked_page.text
            manual_page = await accounts_api.read_account(sam, manual_id)
            assert manual_page.status_code == 200, manual_page.text

    assert linked_page.json()["account"]["name"] == "Personal Loan"
    assert linked_page.json()["account"]["reported_name"] == CHECKING[1]
    assert manual_page.json()["account"]["reported_name"] is None
