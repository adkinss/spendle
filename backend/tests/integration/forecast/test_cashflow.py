"""The pay periods and the running balance: `FCT-S29` to `FCT-S34`, over a real database.

The six scenarios of `006` section 4.7, deferred to phase 8 on 2026-12-04 when the amendment that
added section 3.7 landed (`docs/amendments/008-dashboard-pay-period-cash-flow.md`). A forecast has
no route for them until the dashboard's panels arrive (slice 8.2), so the read is driven through
`tests/support/forecast.acts_on`, and everything behind it is real: the income rows are transactions
written straight to the schema, the bills are the *bills* area's own acts, and the balances are the
accounts area's own `ACC-R14` and `ACC-R15` arithmetic over those same rows.

- `FCT-S29` — the pay schedule is read from the household's own income history, never configured.
- `FCT-S30` — the periods are the schedule's own, so they cross month boundaries by construction.
- `FCT-S31` — the balance is one figure a day: committed bills on their dates, the month's
  projection spread over the days that remain, and the days adding up to the whole figure exactly.
- `FCT-S32` — the low point is the period's own, on its last day before the next pay, and a low
  point below nought is a shortfall naming the day it happens on.
- `FCT-S33` — a bill with no account is in no account's line, and the answer says how many were
  left out for that reason.
- `FCT-S34` — the schedule, the periods and every day cover exactly the accounts the viewer may
  read, and say nothing about any other.

**The household's today is the 14th, and the days that remain start on the 15th** (`FCT-R02`,
`SPD-R06`): the fixed clock is midnight UTC on 15 November, which is the evening of the 14th in
`America/New_York`, so `FCT-S31`'s first day is the 15th and its sixteen days are the 15th to the
30th of November — which is the arithmetic `FCT-R16` scales November's projection to.
"""

from __future__ import annotations

import asyncio
from datetime import date

import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.accounts import Visibility
from spendle.bills.domain.detection import Cadence
from spendle.forecast.domain.cashflow import AccountCashFlow, CashFlow, PeriodLowPoint
from spendle.forecast.domain.schedule import PayCadence
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_support
from tests.support import api, forecast, identity
from tests.support import bills as bills_support
from tests.support import categories as categories_support
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

CHECKING = "Everyday Checking"
PAY_ACCOUNT = "Pay Account"
SAM_ONLY = "Sam's Own Account"
GROCERIES = "Groceries"
HOUSING = "Housing"
TRANSPORTATION = "Transportation"
SALARY = "Salary"
SALARY_TEXT = "SALARY - Northfield Systems"
RENT = "RENT - Northfield Property"
CAR_INSURANCE = "CAR INSURANCE - Northfield Mutual"
BROADBAND = "BROADBAND - Northfield Telecom"

#: The Fridays a fortnightly household is paid on, and the two its periods are read over.
SECOND_OF_OCTOBER = date(2026, 10, 2)
SIXTEENTH_OF_OCTOBER = date(2026, 10, 16)
THIRTIETH_OF_OCTOBER = date(2026, 10, 30)
THIRTEENTH_OF_NOVEMBER = date(2026, 11, 13)
TWENTY_SEVENTH_OF_NOVEMBER = date(2026, 11, 27)
TENTH_OF_DECEMBER = date(2026, 12, 10)
#: The household's own today at the fixed clock of `FCT-S01`, and the days that remain after it.
FOURTEENTH_OF_NOVEMBER = date(2026, 11, 14)
FIFTEENTH_OF_NOVEMBER = date(2026, 11, 15)
TWENTIETH_OF_NOVEMBER = date(2026, 11, 20)
TWENTY_FIRST_OF_NOVEMBER = date(2026, 11, 21)
TWENTY_SECOND_OF_NOVEMBER = date(2026, 11, 22)
TWENTY_THIRD_OF_NOVEMBER = date(2026, 11, 23)
TWENTY_FOURTH_OF_NOVEMBER = date(2026, 11, 24)
TWENTY_SIXTH_OF_NOVEMBER = date(2026, 11, 26)
THIRTIETH_OF_NOVEMBER = date(2026, 11, 30)
#: The three complete months the projection is modelled from, and the horizon's own last day.
TWELFTH_OF_AUGUST = date(2026, 8, 12)
TWELFTH_OF_SEPTEMBER = date(2026, 9, 12)
TWELFTH_OF_OCTOBER = date(2026, 10, 12)
LAST_DAY_OF_THE_HORIZON = date(2027, 2, 28)

#: `FCT-S31`: the account holds 2,000.00 on the day it is read, and its three rows are already in
#: that figure (`ACC-R15`), so the opening balance is the two together.
CHECKING_HOLDS = 200000
THREE_MONTHS_OF_GROCERIES = -70000 - 69000 - 68000
CHECKING_OPENING = CHECKING_HOLDS - THREE_MONTHS_OF_GROCERIES


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def app(database: TestDatabase) -> ASGIApp:
    """The application the household is set up through (`IDN-R01`)."""
    return api.app_on(database, clock=FixedClock(forecast.NOW))


@pytest.fixture(autouse=True)
def the_household_is_set_up(app: ASGIApp) -> None:
    """The real setup's household, so the fourteen categories of `CAT-R03` are the spec's own."""
    asyncio.run(_set_the_instance_up(app))


async def _set_the_instance_up(app: ASGIApp) -> None:
    """One browser sets the instance up, and signs out again (`IDN-R01`, `IDN-R38`)."""
    async with api.signed_in(app):
        return


async def the_viewer(database: TestDatabase, *, login_name: str = "sam") -> Viewer:
    """A member of the set-up household, as a request carries them (`SPD-R10`, `IDN-R48`)."""
    household = await identity.the_household(database)
    member = await identity.member_row(database, login_name)
    return Viewer(
        household_id=str(household["id"]),
        member_id=str(member["id"]),
        role=Role(str(member["role"])),
        time_zone=str(household["time_zone"]),
    )


async def an_account(
    database: TestDatabase,
    household: Viewer,
    *,
    name: str = CHECKING,
    visibility: Visibility = Visibility.SHARED,
    opening_balance_minor: int = 0,
) -> str:
    """An account of the household, written straight to the schema (`ACC-R05`, `ACC-R11`)."""
    return await accounts_support.add_account(
        database,
        household_id=household.household_id,
        owner_member_id=household.member_id,
        name=name,
        visibility=visibility,
        opening_balance_minor=opening_balance_minor,
    )


async def the_category(database: TestDatabase, name: str) -> str:
    """The id of one of the fourteen categories setup made (`CAT-R03`)."""
    for row in await categories_support.category_rows(database):
        if row["name"] == name:
            return str(row["id"])
    raise AssertionError(f"the household holds no category named {name}")


async def a_row(
    database: TestDatabase,
    account_id: str,
    *,
    amount_minor: int,
    category_id: str,
    posted_date: date,
    description: str = "A hand-written row",
) -> str:
    """One transaction, written straight to the schema (`ACC-R18`)."""
    return await accounts_support.add_transaction(
        database,
        account_id=account_id,
        amount_minor=amount_minor,
        description=description,
        posted_date=posted_date,
        category_id=category_id,
    )


async def a_pay(
    database: TestDatabase,
    account_id: str,
    *,
    category_id: str,
    posted_date: date,
    amount_minor: int = 280000,
) -> str:
    """One salary row, which is what a pay schedule is read from (`FCT-R32`)."""
    return await a_row(
        database,
        account_id,
        amount_minor=amount_minor,
        category_id=category_id,
        posted_date=posted_date,
        description=SALARY_TEXT,
    )


async def a_fortnightly_salary(
    database: TestDatabase, account_id: str, *, category_id: str
) -> None:
    """Four Fridays of salary, which is what makes a fortnightly schedule (`FCT-R32`).

    The last of them is 13 November, so the anchor of the household's schedule is that Friday and
    the next pay is a fortnight later (`FCT-S29`). Two of the four fall in October, so a household
    that also has spending history has a projected income as well — which `FCT-S32` reads as a
    balance that *rises* when the pay lands.
    """
    for posted_date in (
        SECOND_OF_OCTOBER,
        SIXTEENTH_OF_OCTOBER,
        THIRTIETH_OF_OCTOBER,
        THIRTEENTH_OF_NOVEMBER,
    ):
        await a_pay(database, account_id, category_id=category_id, posted_date=posted_date)


async def the_months_rows(database: TestDatabase, account_id: str, *, category_id: str) -> None:
    """The three complete months behind the horizon, averaging -690.00 (`FCT-R15`).

    One category, so what November projects is that average scaled to the days it has left: 368.00,
    which is the figure `FCT-S31` works from.
    """
    for amount_minor, posted_date in (
        (-70000, TWELFTH_OF_AUGUST),
        (-69000, TWELFTH_OF_SEPTEMBER),
        (-68000, TWELFTH_OF_OCTOBER),
    ):
        await a_row(
            database,
            account_id,
            amount_minor=amount_minor,
            category_id=category_id,
            posted_date=posted_date,
        )


async def a_bill(
    database: TestDatabase,
    *,
    viewer: Viewer,
    description: str,
    amount_minor: int,
    next_due_date: date,
    category_id: str,
    account_id: str | None,
) -> str:
    """A monthly bill a member adds by hand, which is how a bill exists at all (`BIL-R13`).

    The bills area's own act, over that area's own database, so the forecast reads a bill and a
    schedule this application really wrote: twelve dates from the first one forward (`BIL-R16`).
    An account is optional (`BIL-R01`), which is the case `FCT-R36` is about.
    """
    async with bills_support.acts_on(database, now=forecast.NOW) as acts:
        bill = await acts.add(
            viewer=viewer,
            description=description,
            expected_amount_minor=amount_minor,
            cadence=Cadence.MONTHLY,
            next_due_date=next_due_date,
            account_id=account_id,
            category_id=category_id,
        )
    return bill.id


async def the_cash_flow(database: TestDatabase, *, viewer: Viewer) -> CashFlow:
    """The running balance, the periods and the low points, read the way a screen reads them."""
    async with forecast.acts_on(database) as acts:
        return await acts.read_cash_flow(viewer=viewer)


def the_line_for(cash_flow: CashFlow, account_id: str) -> AccountCashFlow:
    """One account's own line (`FCT-R34`), which is what a test about one account is about."""
    found = [one for one in cash_flow.accounts if one.account_id == account_id]
    assert len(found) == 1, f"the answer holds {len(found)} lines for account {account_id}"
    return found[0]


def the_balance_on(line: AccountCashFlow, day: date) -> Money | None:
    """The balance one day of a line carries, or nothing when that day is not in it (`FCT-R34`)."""
    found = [one.balance for one in line.days if one.on == day]
    assert len(found) <= 1, f"the line holds {len(found)} balances for {day}"
    return found[0] if found else None


def the_low_point_of(line: AccountCashFlow, *, period_opens_on: date) -> PeriodLowPoint:
    """One period's low point, which is what the panel shows (`FCT-R35`, `DSH-R24`)."""
    found = [one for one in line.low_points if one.period.opens_on == period_opens_on]
    assert len(found) == 1, f"the line holds {len(found)} low points for {period_opens_on}"
    return found[0]


@pytest.mark.anyio
async def test_FCT_S29_the_pay_schedule_is_read_from_the_households_own_income(
    database: TestDatabase,
) -> None:
    """`FCT-S29`, `FCT-R32`: salary rows every second Friday name their own anchor and cadence.

    The household is paid every second Friday and its last pay was Friday 13 November 2026, so the
    next is a fortnight later. Nothing configured that: the schedule is what the rows themselves
    say, which is what follows a household that changes how it is paid without a setting being
    edited.
    """
    sam = await the_viewer(database)
    salary = await the_category(database, SALARY)
    checking = await an_account(database, sam)
    await a_fortnightly_salary(database, checking, category_id=salary)

    cash_flow = await the_cash_flow(database, viewer=sam)

    schedule = cash_flow.schedule
    assert schedule is not None, "a household paid every second Friday has a schedule"
    assert schedule.cadence is PayCadence.FORTNIGHTLY
    assert schedule.anchor == THIRTEENTH_OF_NOVEMBER, "the most recent pay on or before today"
    assert schedule.next_income_date == TWENTY_SEVENTH_OF_NOVEMBER, "a fortnight later"
    assert schedule.account_id == checking, "the account the money arrives in (`FCT-R34`)"


@pytest.mark.anyio
async def test_FCT_S30_the_pay_periods_are_the_schedules_own_and_cross_the_month(
    database: TestDatabase,
) -> None:
    """`FCT-S30`, `FCT-R33`: the period in progress is 13 to 26 November, the next 27 to 10.

    A period is the span from one income date to the day before the next, so these cross a month
    boundary by construction and none of them begins on the first of a month.
    """
    sam = await the_viewer(database)
    salary = await the_category(database, SALARY)
    checking = await an_account(database, sam)
    await a_fortnightly_salary(database, checking, category_id=salary)

    cash_flow = await the_cash_flow(database, viewer=sam)

    periods = cash_flow.periods
    assert [(one.first_day, one.last_day) for one in periods[:2]] == [
        (THIRTEENTH_OF_NOVEMBER, TWENTY_SIXTH_OF_NOVEMBER),
        (TWENTY_SEVENTH_OF_NOVEMBER, TENTH_OF_DECEMBER),
    ]
    assert [one.is_in_progress for one in periods[:2]] == [True, False]
    assert periods[0].opens_on == THIRTEENTH_OF_NOVEMBER, "the income date that opens it"
    assert all(one.first_day.day != 1 for one in periods), "no period begins on the first"
    assert periods[-1].first_day <= LAST_DAY_OF_THE_HORIZON, "its last days are covered"


@pytest.mark.anyio
async def test_FCT_S31_the_running_balance_is_one_figure_a_day_and_the_days_add_up(
    database: TestDatabase,
) -> None:
    """`FCT-S31`, `FCT-R34`, `FCT-R38`: 2,000.00 becomes 1,977.00, 1,793.00 and 120.00.

    The account holds 2,000.00 on the 15th, November's variable spending of 368.00 is spread over
    the sixteen days that remain — 23.00 a day — and a bill of 1,650.00 falls due on the 24th. So
    the days come to the month's own figure exactly, and reading the same data twice at the same
    clock changes nothing (`FCT-R38`).
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    housing = await the_category(database, HOUSING)
    checking = await an_account(database, sam, opening_balance_minor=CHECKING_OPENING)
    await the_months_rows(database, checking, category_id=groceries)
    await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-165000,
        next_due_date=TWENTY_FOURTH_OF_NOVEMBER,
        category_id=housing,
        account_id=checking,
    )

    first = await the_cash_flow(database, viewer=sam)
    again = await the_cash_flow(database, viewer=sam)
    line = the_line_for(first, checking)

    assert line.days[0].on == FIFTEENTH_OF_NOVEMBER, "the days already gone are history"
    assert the_balance_on(line, FOURTEENTH_OF_NOVEMBER) is None
    assert the_balance_on(line, FIFTEENTH_OF_NOVEMBER) == Money.from_minor(197700)
    assert the_balance_on(line, TWENTY_THIRD_OF_NOVEMBER) == Money.from_minor(179300)
    assert the_balance_on(line, TWENTY_FOURTH_OF_NOVEMBER) == Money.from_minor(12000)
    assert line.days[-1].on == LAST_DAY_OF_THE_HORIZON, "one balance for every day of the horizon"
    assert first == again, "one answer, read twice at one clock (`FCT-R38`)"

    async with forecast.acts_on(database) as acts:
        projected = await acts.read_projected(viewer=sam)
    november = next(one for one in projected if one.month == YearMonth(2026, 11))
    assert november.spending == Money.from_minor(-36800), "the scenario's own figure"
    assert the_balance_on(line, THIRTIETH_OF_NOVEMBER) == (
        Money.from_minor(CHECKING_HOLDS) + november.spending + Money.from_minor(-165000)
    ), "the sixteen days come to the month's own figure exactly (`FCT-R23`)"


@pytest.mark.anyio
async def test_FCT_S32_a_low_point_below_nought_is_a_shortfall_with_its_date(
    database: TestDatabase,
) -> None:
    """`FCT-S32`, `FCT-R35`: 2,400.00 of bills on the 24th put the low point at -676.00 on the 26th.

    The household is the one of `FCT-S29`, paid every second Friday, and the account and the bills
    are `FCT-S31`'s with 2,400.00 falling due on the 24th rather than 1,650.00. The pay lands in an
    account of its own — the schedule says where the money arrives (`FCT-R32`) — so the line this
    scenario is about starts from 2,000.00 and has no income in it, and the arithmetic is the bills
    and the spread spending alone. The 26th is the period's own last day, the day before the pay of
    the 27th, because the month's spending goes on being spread after the bills have landed.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    salary = await the_category(database, SALARY)
    housing = await the_category(database, HOUSING)
    transport = await the_category(database, TRANSPORTATION)
    checking = await an_account(database, sam, opening_balance_minor=CHECKING_OPENING)
    paid_into = await an_account(database, sam, name=PAY_ACCOUNT)
    await a_fortnightly_salary(database, paid_into, category_id=salary)
    await the_months_rows(database, checking, category_id=groceries)
    for description, amount_minor, category_id in (
        (RENT, -165000, housing),
        (CAR_INSURANCE, -75000, transport),
    ):
        await a_bill(
            database,
            viewer=sam,
            description=description,
            amount_minor=amount_minor,
            next_due_date=TWENTY_FOURTH_OF_NOVEMBER,
            category_id=category_id,
            account_id=checking,
        )

    cash_flow = await the_cash_flow(database, viewer=sam)
    line = the_line_for(cash_flow, checking)
    low = the_low_point_of(line, period_opens_on=THIRTEENTH_OF_NOVEMBER)

    assert low.period.is_in_progress, "the period the household is in (`FCT-R33`)"
    assert low.period.last_day == TWENTY_SIXTH_OF_NOVEMBER, "the day before the next pay"
    assert low.on == TWENTY_SIXTH_OF_NOVEMBER, "the day the low point falls on"
    assert low.amount == Money.from_minor(-67600)
    assert low.is_shortfall, "below nought is a shortfall, named with its date"
    assert cash_flow.schedule is not None, "and the pay the period ends before is 27 November"
    assert cash_flow.schedule.next_income_date == TWENTY_SEVENTH_OF_NOVEMBER


@pytest.mark.anyio
async def test_FCT_S33_a_bill_with_no_account_is_in_no_line_and_is_counted(
    database: TestDatabase,
) -> None:
    """`FCT-S33`, `FCT-R36`: two bills are in the line, and the one left out is counted.

    The household holds two bills on its checking account and one that names no account at all
    (`BIL-R01`), and the answer carries how many bills were left out for that reason — so nothing is
    quietly missing from a line. The household has no history, so its projection is nought
    (`FCT-R18`) and the days move by bills alone.
    """
    sam = await the_viewer(database)
    housing = await the_category(database, HOUSING)
    transport = await the_category(database, TRANSPORTATION)
    checking = await an_account(database, sam, opening_balance_minor=200000)
    for description, amount_minor, due_date, category_id in (
        (RENT, -165000, TWENTY_FOURTH_OF_NOVEMBER, housing),
        (CAR_INSURANCE, -75000, TWENTY_SECOND_OF_NOVEMBER, transport),
    ):
        await a_bill(
            database,
            viewer=sam,
            description=description,
            amount_minor=amount_minor,
            next_due_date=due_date,
            category_id=category_id,
            account_id=checking,
        )
    await a_bill(
        database,
        viewer=sam,
        description=BROADBAND,
        amount_minor=-9000,
        next_due_date=TWENTIETH_OF_NOVEMBER,
        category_id=housing,
        account_id=None,
    )

    cash_flow = await the_cash_flow(database, viewer=sam)
    line = the_line_for(cash_flow, checking)

    assert cash_flow.bills_without_an_account == 1, "named, not silent (`SPD-R25`)"
    assert the_balance_on(line, TWENTY_FIRST_OF_NOVEMBER) == Money.from_minor(200000)
    assert the_balance_on(line, TWENTY_SECOND_OF_NOVEMBER) == Money.from_minor(125000)
    assert the_balance_on(line, TWENTY_FOURTH_OF_NOVEMBER) == Money.from_minor(-40000)


@pytest.mark.anyio
async def test_FCT_S34_every_day_covers_the_accounts_the_viewer_may_read_and_no_other(
    database: TestDatabase,
) -> None:
    """`FCT-S34`, `FCT-R37`: Sam's own account is in his line, and in nothing of Robin's.

    Sam is paid into a private account only he may read, and Robin — a Viewer — reads a line with no
    day of it and no schedule from it, because the rows a schedule is read from are not Robin's.
    Nothing in Robin's answer counts, names or hints at the account: a figure saying "one account
    hidden" would be a fact about an account they may not read (`SPD-R12`).
    """
    sam = await the_viewer(database)
    await identity.add_member(
        database, login_name="robin", role=Role.VIEWER, created_at=forecast.NOW
    )
    robin = await the_viewer(database, login_name="robin")
    salary = await the_category(database, SALARY)
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam)
    private = await an_account(
        database,
        sam,
        name=SAM_ONLY,
        visibility=Visibility.PRIVATE,
        opening_balance_minor=500000,
    )
    for posted_date in (
        SECOND_OF_OCTOBER,
        SIXTEENTH_OF_OCTOBER,
        THIRTIETH_OF_OCTOBER,
        THIRTEENTH_OF_NOVEMBER,
    ):
        await a_pay(database, private, category_id=salary, posted_date=posted_date)
    await a_row(
        database,
        private,
        amount_minor=-9000,
        category_id=groceries,
        posted_date=TWELFTH_OF_OCTOBER,
    )

    sams = await the_cash_flow(database, viewer=sam)
    robins = await the_cash_flow(database, viewer=robin)

    assert {one.account_id for one in sams.accounts} == {checking, private}
    assert [one.account_id for one in robins.accounts] == [checking]
    assert the_balance_on(the_line_for(sams, private), FIFTEENTH_OF_NOVEMBER) is not None
    assert sams.schedule is not None, "Sam is paid, and the rows say so"
    assert sams.schedule.account_id == private
    assert robins.schedule is None, "the rows it is read from are not Robin's to read"
    assert SAM_ONLY not in str(robins), "no name, no id, no count of it (`SPD-R12`)"
    assert private not in str(robins)
