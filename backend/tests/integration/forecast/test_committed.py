"""The committed part of a period: `FCT-S07` to `FCT-S14`, over a real database.

A forecast has no route until the screens arrive (slice 6.6), so the read is driven through
`tests/support/forecast.acts_on`, and the bills a scenario is about are made by the *bills* area's
own acts (`tests/support/bills`): a bill a member adds by hand, a date a member skips, a payment
they tie to a date, and a price they accept. Nothing is doubled — the store, the rules and the scope
are the real ones, reached over the real schema.

- `FCT-S07` — a confirmed bill's November date is counted, the figure is labelled committed, and the
  answer names the bill and the occurrence behind it (`FCT-R08`, `FCT-R13`).
- `FCT-S08` — a date is counted in the period it falls in: December and January carry their own, and
  November carries nothing.
- `FCT-S09` — a paused bill contributes nothing and keeps every date it holds (`FCT-R09`).
- `FCT-S10` — a paid date and a skipped one are both settled, so neither is counted (`FCT-R10`).
- `FCT-S11` — a date that is past and unpaid is counted in the current month, which is what stops an
  overdue bill vanishing from the picture (`FCT-R11`).
- `FCT-S12` — the figure is the occurrence's own amount, so an unaccepted price change moves nothing
  and an accepted one moves it (`FCT-R12`).
- `FCT-S13` — a bill on an account the member may not read is absent, and nothing says it is there
  (`FCT-R14`).
- `FCT-S14` — the figure is the sum of the unpaid occurrences, exact in minor units (`FCT-R08`,
  `FCT-R10`).

The month is never an argument of the read: `FCT-R08` is about the periods of the horizon, and
`FCT-R01` and `FCT-R02` are what say which those are, so the clock decides it.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from datetime import date

import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.accounts import Visibility
from spendle.bills.domain.detection import Cadence
from spendle.forecast.domain.committed import CommittedAmount
from spendle.forecast.domain.figures import Kind
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_support
from tests.support import api, forecast, identity
from tests.support import bills as bills_support
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOVEMBER = YearMonth(2026, 11)
DECEMBER = YearMonth(2026, 12)
JANUARY = YearMonth(2027, 1)
FEBRUARY = YearMonth(2027, 2)
OCTOBER = YearMonth(2026, 10)
CHECKING = "Everyday Checking"
RENT = "RENT - Northfield Property"
INSURANCE = "HOME INSURANCE - Northfield Mutual"
GYM = "GYM - Northfield Fitness"
WATER = "WATER - Northfield Utilities"
FIFTH_OF_OCTOBER = date(2026, 10, 5)
FIRST_OF_NOVEMBER = date(2026, 11, 1)
FIFTH_OF_NOVEMBER = date(2026, 11, 5)
TWENTIETH_OF_NOVEMBER = date(2026, 11, 20)
TWENTY_FIFTH_OF_NOVEMBER = date(2026, 11, 25)
FIFTH_OF_DECEMBER = date(2026, 12, 5)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests read a forecast at, which is the phase's own (`FCT-S01`)."""
    return FixedClock(forecast.NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application the household is set up through (`IDN-R01`)."""
    return api.app_on(database, clock=clock)


@pytest.fixture(autouse=True)
def the_household_is_set_up(app: ASGIApp) -> None:
    """The real setup's household, so the member, the accounts and the bills are real rows."""
    asyncio.run(_set_the_instance_up(app))


async def _set_the_instance_up(app: ASGIApp) -> None:
    """One browser sets the instance up, and signs out again (`IDN-R01`, `IDN-R38`)."""
    async with api.signed_in(app):
        return


async def the_viewer(
    database: TestDatabase, *, login_name: str = "sam", role: Role = Role.OWNER
) -> Viewer:
    """A member of the set-up household, as a request carries them (`SPD-R10`, `IDN-R48`)."""
    household = await identity.the_household(database)
    member = await identity.member_row(database, login_name)
    return Viewer(
        household_id=str(household["id"]),
        member_id=str(member["id"]),
        role=role,
        time_zone=str(household["time_zone"]),
    )


async def another_member(
    database: TestDatabase, *, login_name: str, role: Role = Role.MEMBER
) -> Viewer:
    """One more member of the household, written straight to the schema (`IDN-R12`).

    Which is what a test about *whose* forecast an answer is needs: joining is `IDN-R23`'s act and
    the subject of phase 1's own tests, while the scope a read is answered in is not.
    """
    await identity.add_member(database, login_name=login_name, created_at=forecast.NOW, role=role)
    return await the_viewer(database, login_name=login_name, role=role)


async def an_account(
    database: TestDatabase,
    household: Viewer,
    *,
    name: str,
    visibility: Visibility = Visibility.SHARED,
) -> str:
    """An account of the household, written straight to the schema (`ACC-R05`, `ACC-R11`)."""
    return await accounts_support.add_account(
        database,
        household_id=household.household_id,
        owner_member_id=household.member_id,
        name=name,
        visibility=visibility,
    )


async def a_bill(
    database: TestDatabase,
    *,
    viewer: Viewer,
    description: str,
    amount_minor: int,
    cadence: Cadence | None,
    next_due_date: date,
    account_id: str | None = None,
) -> str:
    """A bill a member adds by hand, which is how a bill exists at all (`BIL-R13`).

    The bills area's own act, over that area's own database, so what the forecast reads is a bill
    and a schedule this application really wrote — twelve months of dates for a cadence, and the one
    date of `BIL-R13` for a one-off.
    """
    async with bills_support.acts_on(database, now=forecast.NOW) as acts:
        bill = await acts.add(
            viewer=viewer,
            description=description,
            expected_amount_minor=amount_minor,
            cadence=cadence,
            next_due_date=next_due_date,
            account_id=account_id,
        )
    return bill.id


async def the_occurrence(database: TestDatabase, *, bill_id: str, due_date: date) -> str:
    """The id of one of a bill's dates, which is what an act on a date is addressed by."""
    held = [
        row
        for row in await bills_support.occurrence_rows(database, bill_id=bill_id)
        if row["due_date"] == due_date
    ]
    assert len(held) == 1, f"the bill holds {len(held)} occurrences on {due_date}"
    return str(held[0]["id"])


async def pause(database: TestDatabase, *, viewer: Viewer, bill_id: str) -> None:
    """`BIL-R21`: a member stops a bill being counted as committed."""
    async with bills_support.acts_on(database, now=forecast.NOW) as acts:
        await acts.pause(viewer=viewer, bill_id=bill_id)


async def skip(database: TestDatabase, *, viewer: Viewer, occurrence_id: str) -> None:
    """`BIL-R30`: a member marks one date as one not to expect or count."""
    async with bills_support.acts_on(database, now=forecast.NOW) as acts:
        await acts.skip(viewer=viewer, occurrence_id=occurrence_id)


async def link(
    database: TestDatabase, *, viewer: Viewer, occurrence_id: str, transaction_id: str
) -> None:
    """`BIL-R26`, `BIL-R34`: a member ties a payment to a date, which is one of them."""
    async with bills_support.acts_on(database, now=forecast.NOW) as acts:
        await acts.link(viewer=viewer, occurrence_id=occurrence_id, transaction_id=transaction_id)


async def accept_the_price_of(database: TestDatabase, *, viewer: Viewer, bill_id: str) -> None:
    """`BIL-R35`: a member makes the price a hand link recorded the bill's own expectation."""
    async with bills_support.acts_on(database, now=forecast.NOW) as acts:
        recorded = await acts.read_prices(viewer=viewer, bill_id=bill_id)
        assert len(recorded) == 1, f"the bill holds {len(recorded)} prices, not one"
        await acts.accept_price(viewer=viewer, price_change_id=recorded[0].id)


async def the_committed(database: TestDatabase, *, viewer: Viewer) -> tuple[CommittedAmount, ...]:
    """A forecast's committed figures, read the way a screen reads them."""
    async with forecast.acts_on(database) as acts:
        return await acts.read_committed(viewer=viewer)


def in_the_month(amounts: Sequence[CommittedAmount], month: YearMonth) -> CommittedAmount:
    """The one period of a forecast a test is about (`FCT-R08`)."""
    found = [one for one in amounts if one.month == month]
    assert len(found) == 1, f"the forecast holds {len(found)} periods for {month}"
    return found[0]


@pytest.mark.anyio
async def test_FCT_S07_a_confirmed_bills_date_in_the_month_is_counted_and_can_be_named(
    database: TestDatabase,
) -> None:
    """`FCT-S07`, `FCT-R08`, `FCT-R13`: -1599 in November, labelled committed, with its evidence.

    `FCT-R08` sums the expected amounts of the unpaid, non-skipped occurrences of every confirmed
    bill falling in the period, and `FCT-R13` asks the answer to carry the bills and occurrences
    that produced the figure. So the amount, the label and the one occurrence behind it are all read
    here: a total with its bills out of sight is the figure that requirement exists to prevent.
    """
    sam = await the_viewer(database)
    checking = await an_account(database, sam, name=CHECKING)
    rent = await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        cadence=Cadence.MONTHLY,
        next_due_date=TWENTIETH_OF_NOVEMBER,
        account_id=checking,
    )

    committed = await the_committed(database, viewer=sam)

    assert [one.month for one in committed] == [NOVEMBER, DECEMBER, JANUARY, FEBRUARY]
    november = in_the_month(committed, NOVEMBER)
    assert november.amount == Money.from_minor(-1599)
    assert november.kind is Kind.COMMITTED
    (counted,) = november.occurrences
    assert counted.bill_id == rent
    assert counted.description == RENT
    assert counted.due_date == TWENTIETH_OF_NOVEMBER
    assert counted.occurrence_id == await the_occurrence(
        database, bill_id=rent, due_date=TWENTIETH_OF_NOVEMBER
    )
    assert counted.amount == Money.from_minor(-1599)


@pytest.mark.anyio
async def test_FCT_S08_a_date_is_counted_in_the_period_it_falls_in(database: TestDatabase) -> None:
    """`FCT-S08`, `FCT-R08`: December and January carry -1599 each, and November carries nothing.

    One monthly bill falling due on 5 December is three dates of the horizon — the fifth of
    December, of January and of February — and no date at all in November, the month before its
    first due date. A period nobody owes anything in is a nought with no evidence, not an absence:
    `FCT-R26` returns a figure for every period of the horizon.
    """
    sam = await the_viewer(database)
    checking = await an_account(database, sam, name=CHECKING)
    await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        cadence=Cadence.MONTHLY,
        next_due_date=FIFTH_OF_DECEMBER,
        account_id=checking,
    )

    committed = await the_committed(database, viewer=sam)

    assert in_the_month(committed, NOVEMBER).amount.is_zero
    assert in_the_month(committed, NOVEMBER).occurrences == ()
    for month in (DECEMBER, JANUARY, FEBRUARY):
        assert in_the_month(committed, month).amount == Money.from_minor(-1599)


@pytest.mark.anyio
async def test_FCT_S09_a_paused_bill_contributes_nothing(database: TestDatabase) -> None:
    """`FCT-S09`, `FCT-R09`: no period carries a committed amount for a bill a member paused.

    The pause is the real act (`BIL-R21`), and the bill keeps every date it holds through it — which
    is what makes pausing different from deleting, and why the dates are still there to be read and
    still counted as nothing. A figure that went on counting a paused bill would go on nagging about
    money a member had already said they were not paying.
    """
    sam = await the_viewer(database)
    checking = await an_account(database, sam, name=CHECKING)
    rent = await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        cadence=Cadence.MONTHLY,
        next_due_date=TWENTIETH_OF_NOVEMBER,
        account_id=checking,
    )
    counted_while_confirmed = in_the_month(await the_committed(database, viewer=sam), NOVEMBER)
    assert counted_while_confirmed.amount == Money.from_minor(-1599)

    await pause(database, viewer=sam, bill_id=rent)

    committed = await the_committed(database, viewer=sam)
    assert [one.amount for one in committed] == [Money.from_minor(0)] * 4
    assert all(one.occurrences == () for one in committed)
    assert await bills_support.due_dates(database, bill_id=rent) != [], "the dates are kept"


@pytest.mark.anyio
async def test_FCT_S10_a_paid_date_and_a_skipped_one_are_both_settled(
    database: TestDatabase,
) -> None:
    """`FCT-S10`, `FCT-R10`: neither occurrence is counted again.

    The payment is written the way slice 5.4's own tests start from a paid date (`mark_paid`: the
    act that finds a payment is the wiring's, `BIL-R25`), and the skip is the member's own act
    (`BIL-R30`) — a skip is a fact they gave rather than one a rule found. Both settle the date, so
    neither is counted; and both bills keep every date they hold.
    """
    sam = await the_viewer(database)
    checking = await an_account(database, sam, name=CHECKING)
    paid_bill = await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        cadence=Cadence.MONTHLY,
        next_due_date=TWENTIETH_OF_NOVEMBER,
        account_id=checking,
    )
    paid_with = await accounts_support.add_transaction(
        database, account_id=checking, amount_minor=-1599, description=RENT
    )
    await bills_support.mark_paid(
        database,
        occurrence_id=await the_occurrence(
            database, bill_id=paid_bill, due_date=TWENTIETH_OF_NOVEMBER
        ),
        transaction_id=paid_with,
    )
    skipped_bill = await a_bill(
        database,
        viewer=sam,
        description=GYM,
        amount_minor=-2000,
        cadence=Cadence.MONTHLY,
        next_due_date=TWENTIETH_OF_NOVEMBER,
        account_id=checking,
    )
    await skip(
        database,
        viewer=sam,
        occurrence_id=await the_occurrence(
            database, bill_id=skipped_bill, due_date=TWENTIETH_OF_NOVEMBER
        ),
    )

    committed = await the_committed(database, viewer=sam)

    assert in_the_month(committed, NOVEMBER).amount.is_zero
    assert in_the_month(committed, NOVEMBER).occurrences == ()
    assert await bills_support.due_dates(database, bill_id=paid_bill) != []
    assert await bills_support.due_dates(database, bill_id=skipped_bill) != []


@pytest.mark.anyio
async def test_FCT_S11_an_occurrence_past_and_unpaid_is_counted_in_the_current_month(
    database: TestDatabase,
) -> None:
    """`FCT-S11`, `FCT-R11`: an overdue date is counted, in the month the household is in.

    The monthly bill's fifth of November has gone by at the fixed clock and nobody has paid it, so
    it is counted in November rather than dropped for being past. The one-off's single date is a
    month *before* the horizon, and it is counted in November too — which is the rule's real work:
    `FCT-R05` keeps a past month out of a forecast, so without `FCT-R11` an overdue bill would be
    the one bill a member never saw again (`SPD-R25`).
    """
    sam = await the_viewer(database)
    checking = await an_account(database, sam, name=CHECKING)
    await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        cadence=Cadence.MONTHLY,
        next_due_date=FIFTH_OF_NOVEMBER,
        account_id=checking,
    )
    await a_bill(
        database,
        viewer=sam,
        description=INSURANCE,
        amount_minor=-2500,
        cadence=None,
        next_due_date=FIFTH_OF_OCTOBER,
        account_id=checking,
    )

    committed = await the_committed(database, viewer=sam)

    november = in_the_month(committed, NOVEMBER)
    assert [(one.description, one.due_date) for one in november.occurrences] == [
        (INSURANCE, FIFTH_OF_OCTOBER),
        (RENT, FIFTH_OF_NOVEMBER),
    ]
    assert november.amount == Money.from_minor(-4099)
    assert OCTOBER not in [one.month for one in committed], "a past month is not a period"


@pytest.mark.anyio
async def test_FCT_S12_the_figure_is_the_occurrences_own_amount_and_a_price_moves_it(
    database: TestDatabase,
) -> None:
    """`FCT-S12`, `FCT-R12`: -1599 while the price change is unaccepted, and -1800 once it is.

    A price change is recorded by a member tying a payment outside the bill's tolerance to one of
    its dates (`BIL-R34`), and `BIL-R35` is what makes it the bill's expectation — so the payment is
    tied to *December's* date, which settles December and leaves November's open. November's figure
    is therefore still -1599 while the entry sits unaccepted, and the acceptance moves it to -1800,
    because the amount the forecast counts is the occurrence's own rather than a fresh reading of
    the bill.
    """
    sam = await the_viewer(database)
    checking = await an_account(database, sam, name=CHECKING)
    rent = await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        cadence=Cadence.MONTHLY,
        next_due_date=TWENTIETH_OF_NOVEMBER,
        account_id=checking,
    )
    dearer = await accounts_support.add_transaction(
        database, account_id=checking, amount_minor=-1800, description=RENT
    )
    await link(
        database,
        viewer=sam,
        occurrence_id=await the_occurrence(database, bill_id=rent, due_date=date(2026, 12, 20)),
        transaction_id=dearer,
    )

    unaccepted = await the_committed(database, viewer=sam)
    assert in_the_month(unaccepted, NOVEMBER).amount == Money.from_minor(-1599)
    assert in_the_month(unaccepted, DECEMBER).amount.is_zero, "that date is paid, so not counted"

    await accept_the_price_of(database, viewer=sam, bill_id=rent)

    accepted = await the_committed(database, viewer=sam)
    assert in_the_month(accepted, NOVEMBER).amount == Money.from_minor(-1800)


@pytest.mark.anyio
async def test_FCT_S13_a_bill_on_an_account_the_member_may_not_read_is_absent(
    database: TestDatabase,
) -> None:
    """`FCT-S13`, `FCT-R14`: another member's forecast says nothing, and `sam`'s counts the bill.

    The bill sits on `sam`'s own private account (`ACC-R09`, `ACC-R11`), and every figure is scoped
    to the accounts its reader may read. So `alex`'s answer is read twice — once before the bill
    exists and once after — and the two are identical, which is the whole of `SPD-R12`: an absence
    that cannot be told from an absence says nothing about what was left out. `sam` counts it like
    any other bill.
    """
    sam = await the_viewer(database)
    alex = await another_member(database, login_name="alex")
    private = await an_account(database, sam, name="Sam's Own Card", visibility=Visibility.PRIVATE)
    without = await the_committed(database, viewer=alex)

    await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        cadence=Cadence.MONTHLY,
        next_due_date=TWENTIETH_OF_NOVEMBER,
        account_id=private,
    )

    hidden = await the_committed(database, viewer=alex)
    assert hidden == without, "nothing in the answer hints that a hidden account exists"
    assert [one.month for one in hidden] == [NOVEMBER, DECEMBER, JANUARY, FEBRUARY]
    assert [one.amount for one in hidden] == [Money.from_minor(0)] * 4
    assert all(one.occurrences == () for one in hidden)

    sams_own = await the_committed(database, viewer=sam)
    assert in_the_month(sams_own, NOVEMBER).amount == Money.from_minor(-1599)


@pytest.mark.anyio
async def test_FCT_S14_the_figure_is_the_sum_of_the_unpaid_occurrences(
    database: TestDatabase,
) -> None:
    """`FCT-S14`, `FCT-R08`, `FCT-R10`: three bills, one paid date, and the sum of the rest.

    Three confirmed bills fall due in November and one of the three dates has been paid, so the
    month's committed figure is the sum of the other two — -1899. It is asserted both as the
    literal and as the sum of the occurrences the answer carries, in minor units, because `FCT-R13`
    makes the figure and its evidence one answer and `SPD-R01` makes the arithmetic exact.
    """
    sam = await the_viewer(database)
    checking = await an_account(database, sam, name=CHECKING)
    for description, amount_minor, due_date in (
        (RENT, -1599, TWENTIETH_OF_NOVEMBER),
        (GYM, -2000, FIRST_OF_NOVEMBER),
        (WATER, -300, TWENTY_FIFTH_OF_NOVEMBER),
    ):
        await a_bill(
            database,
            viewer=sam,
            description=description,
            amount_minor=amount_minor,
            cadence=Cadence.MONTHLY,
            next_due_date=due_date,
            account_id=checking,
        )
    gym = next(row for row in await bills_support.bill_rows(database) if row["description"] == GYM)
    paid_with = await accounts_support.add_transaction(
        database, account_id=checking, amount_minor=-2000, description=GYM
    )
    await bills_support.mark_paid(
        database,
        occurrence_id=await the_occurrence(
            database, bill_id=str(gym["id"]), due_date=FIRST_OF_NOVEMBER
        ),
        transaction_id=paid_with,
    )

    committed = await the_committed(database, viewer=sam)

    november = in_the_month(committed, NOVEMBER)
    assert [one.description for one in november.occurrences] == [RENT, WATER]
    assert november.amount == Money.from_minor(-1899)
    assert november.amount.minor_units == sum(
        one.amount.minor_units for one in november.occurrences
    )
