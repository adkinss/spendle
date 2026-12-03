"""The price a bill moved to over the real schema: slice 5.6 of `PLAN.md`.

`BIL-S33` and `S34` are held here, with `BIL-R23`, `R26`, `R34` and `R35` named where a rule is what
an assertion is really about, and the readings this slice takes are held in the tests that would
notice one changing.

Two things are driven. **A payment that arrives** goes through the real HTTP layer in `BIL-S33`,
because what that scenario turns on is that the rule refuses an amount outside the room `BIL-R23`
gives — `BIL-S19`'s own fact, read here as the reason the member has to act. **A member's acts on a
date** are `tests/support/bills.acts_on`'s, because their routes arrive with the screens in 5.7, and
`BIL-S34` arranges the row it needs through `tests.support.accounts` rather than through a route,
because that scenario is about accepting a price rather than about how a row arrived.

The day a read is judged by is the member's own (`SPD-R06`), and the fixed clock is midday UTC on
1 December 2026 — 07:00 in New York, so the day the household reads is the clock's.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.accounts import Visibility
from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.errors import (
    OccurrenceAlreadyPaid,
    OccurrenceIsSkipped,
    OccurrenceNotFound,
    PriceAlreadyAccepted,
    PriceChangeNotFound,
    TransactionNotFound,
)
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_api
from tests.support import api, identity
from tests.support import bills as bills_api
from tests.support import categories as categories_api
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
CHECKING = "Everyday Checking"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application as the entrypoint builds it, for the one test that arrives over HTTP."""
    return api.app_on(database, clock=clock)


async def the_founder(database: TestDatabase) -> Viewer:
    """The owner setup made, as a request carries them (`SPD-R10`, `IDN-R48`)."""
    household = await identity.the_household(database)
    member = await identity.member_row(database, "sam")
    return Viewer(
        household_id=str(household["id"]),
        member_id=str(member["id"]),
        role=Role.OWNER,
        time_zone="America/New_York",
    )


async def an_account(client: httpx.AsyncClient, token: str) -> str:
    """A manual account made through the route, by its id (`ACC-R05`)."""
    made = await accounts_api.create_account(client, token=token, name=CHECKING)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def an_account_of(database: TestDatabase, household: categories_api.Household) -> str:
    """One shared account of the household, written through the accounts area's own support."""
    return await accounts_api.add_account(
        database,
        household_id=household.id,
        owner_member_id=household.owner.member_id,
        name=CHECKING,
    )


async def a_bill_of(
    database: TestDatabase,
    *,
    viewer: Viewer,
    account_id: str | None,
    expected_amount_minor: int = -1599,
    next_due_date: date = date(2026, 12, 5),
    description: str = "GYM",
) -> str:
    """One bill added by hand, expecting -1599 on the 5th and matching `GYM` (`BIL-R13`)."""
    async with bills_api.acts_on(database) as acts:
        made = await acts.add(
            viewer=viewer,
            description=description,
            expected_amount_minor=expected_amount_minor,
            cadence=Cadence.MONTHLY,
            next_due_date=next_due_date,
            account_id=account_id,
            match_text=description,
        )
    return made.id


async def a_transaction_of(
    database: TestDatabase, *, account_id: str, amount_minor: int, posted_date: date
) -> str:
    """One transaction row, written through the accounts area's own support (`ACC-R19`)."""
    return await accounts_api.add_transaction(
        database,
        account_id=account_id,
        amount_minor=amount_minor,
        description="GYM",
        posted_date=posted_date,
    )


async def the_rows_of(database: TestDatabase, *, bill_id: str) -> list[dict[str, object]]:
    """One bill's occurrence rows, by date, each as the database holds it (`BIL-R16`)."""
    return await bills_api.occurrence_rows(database, bill_id=bill_id)


def the_id_in(row: dict[str, object]) -> str:
    """The id of a row the database hands back, as the string every act is given."""
    return str(row["id"])


@pytest.mark.anyio
async def test_BIL_S33_a_hand_link_outside_the_tolerance_records_the_price(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`BIL-S33`, `BIL-R34`, `BIL-R22`: -1800 against a bill of -1599 does not pay on its own.

    The payment arrives through the real route, so the rule is what reads it (`BIL-R25`) — the room
    `BIL-R23` gives a bill of -1599 is 159 minor units, and 201 away is outside it — and the date is
    still open when the member links the row by hand. The link is `BIL-R26`'s act, and it is the
    moment `BIL-R34` records: one entry holding -1599, -1800, the day the row posted and the row
    itself. The bill's expectation is untouched, because `BIL-R34` says Spendle never moves it on
    its own — a member accepting the entry is what moves it (`BIL-S34`).
    """
    async with api.signed_in(app) as (sam, sam_token):
        viewer = await the_founder(database)
        account_id = await an_account(sam, sam_token)
        bill_id = await a_bill_of(database, viewer=viewer, account_id=account_id)
        due = (await the_rows_of(database, bill_id=bill_id))[0]

        arrived = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            amount="-18.00",
            description="GYM",
            posted_date="2026-12-06",
        )
        assert arrived.status_code == 201, arrived.text
        transaction_id = str(arrived.json()["transaction"]["id"])

        assert (await the_rows_of(database, bill_id=bill_id))[0]["paid_transaction_id"] is None

        async with bills_api.acts_on(database) as acts:
            paid = await acts.link(
                viewer=viewer, occurrence_id=the_id_in(due), transaction_id=transaction_id
            )
            history = await acts.read_prices(viewer=viewer, bill_id=bill_id)

    assert paid.paid_transaction_id == transaction_id
    assert len(history) == 1
    entry = history[0]
    assert (entry.previous_amount_minor, entry.new_amount_minor) == (-1599, -1800)
    assert entry.changed_on == date(2026, 12, 6)
    assert entry.transaction_id == transaction_id
    assert not entry.is_accepted
    held = await bills_api.bill_row(database, bill_id)
    assert held is not None
    assert held["expected_amount_minor"] == -1599
    trail = await identity.audit_rows(database, kind="bill_occurrence_linked")
    assert [record["acting_member_id"] for record in trail] == [viewer.member_id]
    assert trail[0]["details"]["occurrence_id"] == due["id"]
    assert trail[0]["details"]["transaction_id"] == transaction_id


@pytest.mark.anyio
async def test_BIL_S34_accepting_the_entry_prices_the_bill_and_its_open_dates(
    database: TestDatabase,
) -> None:
    """`BIL-S34`, `BIL-R35`: the bill expects -1800, and the dates a member settled do not.

    The bill falls due on the 5th of each month from December. Its first date is paid by a row of
    what the bill expected — the link act, and no entry, because -1599 is inside `BIL-R23`'s room —
    its second is skipped by the member, and its third is tied to a row of -1800, which is the entry
    `BIL-R34` records. Accepting it moves the bill and its *open* dates: the paid date keeps what it
    was written expecting, which is `S34`'s own "the occurrence that was paid is unchanged", a
    skipped date is settled the same way (slice 5.5's reading), and no date moves at all —
    `BIL-R35` changes an amount, and `BIL-R25` matches when a bill's dates are recomputed, which
    nothing here does.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account_of(database, household)
    bill_id = await a_bill_of(database, viewer=household.member, account_id=account_id)
    rows = await the_rows_of(database, bill_id=bill_id)
    exact = await a_transaction_of(
        database, account_id=account_id, amount_minor=-1599, posted_date=date(2026, 12, 5)
    )
    over = await a_transaction_of(
        database, account_id=account_id, amount_minor=-1800, posted_date=date(2027, 2, 5)
    )

    async with bills_api.acts_on(database) as acts:
        await acts.link(
            viewer=household.member, occurrence_id=the_id_in(rows[0]), transaction_id=exact
        )
        await acts.skip(viewer=household.member, occurrence_id=the_id_in(rows[1]))
        await acts.link(
            viewer=household.member, occurrence_id=the_id_in(rows[2]), transaction_id=over
        )
        entry = (await acts.read_prices(viewer=household.member, bill_id=bill_id))[0]
        priced = await acts.accept_price(viewer=household.member, price_change_id=entry.id)
        after = await acts.read_occurrences(viewer=household.member, bill_id=bill_id)
        history = await acts.read_prices(viewer=household.member, bill_id=bill_id)

    assert priced.expected_amount_minor == -1800
    assert [one.due_date for one in after] == [row["due_date"] for row in rows]
    paid, skipped, tied, *open_ones = after
    assert (paid.expected_amount_minor, paid.paid_transaction_id) == (-1599, exact)
    assert (skipped.expected_amount_minor, skipped.is_skipped) == (-1599, True)
    assert (tied.expected_amount_minor, tied.paid_transaction_id) == (-1599, over)
    assert {one.expected_amount_minor for one in open_ones} == {-1800}
    assert len(open_ones) == len(rows) - 3
    assert history[0].is_accepted
    assert history[0].accepted_by_member_id == household.member.member_id
    trail = await identity.audit_rows(database, kind="bill_price_accepted")
    assert [record["acting_member_id"] for record in trail] == [household.member.member_id]
    assert trail[0]["details"]["price_change_id"] == entry.id
    assert trail[0]["details"]["new_amount_minor"] == -1800


@pytest.mark.anyio
async def test_BIL_R34_a_link_inside_the_tolerance_records_no_price(
    database: TestDatabase,
) -> None:
    """`BIL-R34`: "only when an amount outside the bill's tolerance is tied to that bill".

    A payment of -1600 against a bill of -1599 is one minor unit inside the room `BIL-R23` gives it,
    so the member's link pays the date and the history stays empty: the entry is a record of a
    *price*, and a payment the rule could have found for itself is not a price change.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account_of(database, household)
    bill_id = await a_bill_of(database, viewer=household.member, account_id=account_id)
    due = (await the_rows_of(database, bill_id=bill_id))[0]
    inside = await a_transaction_of(
        database, account_id=account_id, amount_minor=-1600, posted_date=date(2026, 12, 5)
    )

    async with bills_api.acts_on(database) as acts:
        paid = await acts.link(
            viewer=household.member, occurrence_id=the_id_in(due), transaction_id=inside
        )
        history = await acts.read_prices(viewer=household.member, bill_id=bill_id)

    assert paid.paid_transaction_id == inside
    assert history == []
    assert await bills_api.price_history_rows(database, bill_id=bill_id) == []


@pytest.mark.anyio
async def test_BIL_R34_a_link_to_a_date_a_member_has_settled_is_refused(
    database: TestDatabase,
) -> None:
    """`BIL-R34` with `BIL-R30`: a paid date and a skipped one are not dates a link adds to.

    A payment is one column of one row (`BIL-R22`), so a date that is paid has one already and
    `BIL-R26`'s unlink is the way back from it. A skipped date is refused as well, and that is this
    slice's reading: slice 5.5 settled that a date is paid or skipped and never both, because
    `BIL-R29` has no state for the pair — and nothing takes a skip back yet, which is the gap 5.5
    put to the user. Nothing is written by either refusal, so the history stays empty and both rows
    are as the member left them.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account_of(database, household)
    bill_id = await a_bill_of(database, viewer=household.member, account_id=account_id)
    rows = await the_rows_of(database, bill_id=bill_id)
    exact = await a_transaction_of(
        database, account_id=account_id, amount_minor=-1599, posted_date=date(2026, 12, 5)
    )
    over = await a_transaction_of(
        database, account_id=account_id, amount_minor=-1800, posted_date=date(2026, 12, 6)
    )

    async with bills_api.acts_on(database) as acts:
        await acts.link(
            viewer=household.member, occurrence_id=the_id_in(rows[0]), transaction_id=exact
        )
        await acts.skip(viewer=household.member, occurrence_id=the_id_in(rows[1]))
        with pytest.raises(OccurrenceAlreadyPaid):
            await acts.link(
                viewer=household.member, occurrence_id=the_id_in(rows[0]), transaction_id=over
            )
        with pytest.raises(OccurrenceIsSkipped):
            await acts.link(
                viewer=household.member, occurrence_id=the_id_in(rows[1]), transaction_id=over
            )
        history = await acts.read_prices(viewer=household.member, bill_id=bill_id)
        after = await acts.read_occurrences(viewer=household.member, bill_id=bill_id)

    assert history == []
    assert (after[0].paid_transaction_id, after[1].is_skipped) == (exact, True)


@pytest.mark.anyio
async def test_BIL_R26_a_link_names_a_date_and_a_row_the_member_may_reach(
    database: TestDatabase,
) -> None:
    """`BIL-R26` with `ACC-R12`: the date and the row are each read in the member's own scope.

    An id that names nothing and an id another household holds are one refusal, which is the shape
    every lookup of this area has (`IDN-R49`), and a date is looked up through the bill that holds
    it. The row is scoped the same way and for the same reason: `ACC-R12` makes a transaction as
    visible as the account it sits in, and `ACC-R11` makes no exception for an Owner — so a row on
    another member's private account cannot be tied to a date, and it gets the refusal a row that is
    not there gets. Nothing is written by any of the three refusals.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account_of(database, household)
    bill_id = await a_bill_of(database, viewer=household.owner, account_id=account_id)
    due = (await the_rows_of(database, bill_id=bill_id))[0]
    theirs = await accounts_api.add_account(
        database,
        household_id=household.id,
        owner_member_id=household.member.member_id,
        name="Alex's Own",
        visibility=Visibility.PRIVATE,
    )
    unreadable = await a_transaction_of(
        database, account_id=theirs, amount_minor=-1800, posted_date=date(2026, 12, 6)
    )

    async with bills_api.acts_on(database) as acts:
        with pytest.raises(OccurrenceNotFound):
            await acts.link(
                viewer=household.owner,
                occurrence_id=bills_api.new_id(),
                transaction_id=unreadable,
            )
        with pytest.raises(TransactionNotFound):
            await acts.link(
                viewer=household.owner,
                occurrence_id=the_id_in(due),
                transaction_id=bills_api.new_id(),
            )
        with pytest.raises(TransactionNotFound):
            await acts.link(
                viewer=household.owner,
                occurrence_id=the_id_in(due),
                transaction_id=unreadable,
            )
        after = await acts.read_occurrences(viewer=household.owner, bill_id=bill_id)

    assert after[0].paid_transaction_id is None


@pytest.mark.anyio
async def test_BIL_R35_an_entry_is_accepted_once_and_only_one_that_is_there(
    database: TestDatabase,
) -> None:
    """`BIL-R35`: "accept an amount from the price history" names one entry, and accepts it once.

    A second acceptance is refused rather than repeated (`PriceAlreadyAccepted`), and an id that
    names no entry of this household is refused the way an id that names nothing always is
    (`IDN-R49`) — while the amount the first acceptance set stays where it is.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account_of(database, household)
    bill_id = await a_bill_of(database, viewer=household.member, account_id=account_id)
    due = (await the_rows_of(database, bill_id=bill_id))[0]
    over = await a_transaction_of(
        database, account_id=account_id, amount_minor=-1800, posted_date=date(2026, 12, 6)
    )

    async with bills_api.acts_on(database) as acts:
        await acts.link(viewer=household.member, occurrence_id=the_id_in(due), transaction_id=over)
        entry = (await acts.read_prices(viewer=household.member, bill_id=bill_id))[0]
        await acts.accept_price(viewer=household.member, price_change_id=entry.id)
        with pytest.raises(PriceAlreadyAccepted):
            await acts.accept_price(viewer=household.member, price_change_id=entry.id)
        with pytest.raises(PriceChangeNotFound):
            await acts.accept_price(viewer=household.member, price_change_id=bills_api.new_id())

    held = await bills_api.bill_row(database, bill_id)
    assert held is not None
    assert held["expected_amount_minor"] == -1800
