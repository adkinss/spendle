"""The projected part of a period: `FCT-S15` to `FCT-S20`, over a real database.

A forecast has no route until the screens arrive (slice 6.6), so the read is driven through
`tests/support/forecast.acts_on`, and everything behind it is real: the month figures are the
categories area's own computation over rows written straight to the schema, and the commitments
taken out of those figures are bills made by the *bills* area's own acts and matched to the payments
that paid them (`tests/support/accounts`, `tests/support/bills`).

- `FCT-S15` — a category with three complete months behind it projects their average.
- `FCT-S16` — a bill's own amount is taken out of that average, so it is counted once, as committed.
- `FCT-S17` — the month in progress carries the share of its days that remain, in whole minor units.
- `FCT-S18` — a category whose average is its committed bill projects zero, never the other side.
- `FCT-S19` — the months the household has are the ones used, and with none it projects zero.
- `FCT-S20` — income is projected the same way, labelled, with its per-category figures and months.

**The months are the household's own and the clock decides them** (`FCT-R02`, `FCT-R05`): the three
complete months behind the month in progress are asked for by this area's own rule
(`the_months_a_projection_is_modelled_from`), and the month in progress is scaled by the days it has
left (`FCT-R16`). At the clock of `FCT-S01` the household is in November 2026 with 14 of its 30 days
behind it, so August, September and October are the months averaged and November carries 16 days.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from datetime import date

import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.accounts import Visibility
from spendle.bills.domain.detection import Cadence
from spendle.forecast.domain.figures import Kind
from spendle.forecast.domain.horizon import the_horizon_for
from spendle.forecast.domain.projected import (
    CategoryProjection,
    ProjectedAmount,
    the_days_of_a_month,
    the_share_that_remains,
)
from spendle.shared.domain.money import Money, sum_money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_support
from tests.support import api, forecast, identity
from tests.support import bills as bills_support
from tests.support import categories as categories_support
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOVEMBER = YearMonth(2026, 11)
DECEMBER = YearMonth(2026, 12)
JANUARY = YearMonth(2027, 1)
FEBRUARY = YearMonth(2027, 2)
AUGUST = YearMonth(2026, 8)
SEPTEMBER = YearMonth(2026, 9)
OCTOBER = YearMonth(2026, 10)
CHECKING = "Everyday Checking"
GROCERIES = "Groceries"
SUBSCRIPTIONS = "Subscriptions"
HOUSING = "Housing"
SALARY = "Salary"
NETFLIX = "NETFLIX - Northfield Streaming"
RENT = "RENT - Northfield Property"
TWELFTH_OF_AUGUST = date(2026, 8, 12)
TWELFTH_OF_SEPTEMBER = date(2026, 9, 12)
TWELFTH_OF_OCTOBER = date(2026, 10, 12)
FIFTH_OF_AUGUST = date(2026, 8, 5)
FIFTH_OF_SEPTEMBER = date(2026, 9, 5)
FIFTH_OF_OCTOBER = date(2026, 10, 5)
THE_MONTHS = (AUGUST, SEPTEMBER, OCTOBER)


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
        role=Role.OWNER,
        time_zone=str(household["time_zone"]),
    )


async def an_account(database: TestDatabase, household: Viewer, *, name: str = CHECKING) -> str:
    """An account of the household, written straight to the schema (`ACC-R05`, `ACC-R11`)."""
    return await accounts_support.add_account(
        database,
        household_id=household.household_id,
        owner_member_id=household.member_id,
        name=name,
        visibility=Visibility.SHARED,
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
    """One transaction of a month behind the horizon, written straight to the schema (`ACC-R18`)."""
    return await accounts_support.add_transaction(
        database,
        account_id=account_id,
        amount_minor=amount_minor,
        description=description,
        posted_date=posted_date,
        category_id=category_id,
    )


async def a_bill(
    database: TestDatabase,
    *,
    viewer: Viewer,
    description: str,
    amount_minor: int,
    next_due_date: date,
    category_id: str,
    account_id: str,
) -> str:
    """A monthly bill a member adds by hand, which is how a bill exists at all (`BIL-R13`).

    The bills area's own act, over that area's own database, so the forecast reads a bill and a
    schedule this application really wrote: twelve dates from the first one forward (`BIL-R16`).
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


async def the_occurrence(database: TestDatabase, *, bill_id: str, due_date: date) -> str:
    """The id of one of a bill's dates, which is what an act on a date is addressed by."""
    held = [
        row
        for row in await bills_support.occurrence_rows(database, bill_id=bill_id)
        if row["due_date"] == due_date
    ]
    assert len(held) == 1, f"the bill holds {len(held)} occurrences on {due_date}"
    return str(held[0]["id"])


async def pay_it(
    database: TestDatabase,
    *,
    bill_id: str,
    account_id: str,
    category_id: str,
    description: str,
    amount_minor: int,
) -> None:
    """A bill's first three dates, each paid by the transaction a monthly bill really has.

    `FCT-R15` takes a bill's own amount out of the months it cost, and a bill the household has been
    paying for is exactly the case the subtraction is about — so each payment is written as an
    ordinary transaction of the category (`ACC-R18`) and tied to the date it paid (`BIL-R22`), which
    is the state a detected, matched subscription is in.
    """
    for when in (FIFTH_OF_AUGUST, FIFTH_OF_SEPTEMBER, FIFTH_OF_OCTOBER):
        paid_with = await a_row(
            database,
            account_id,
            amount_minor=amount_minor,
            category_id=category_id,
            posted_date=when,
            description=description,
        )
        await bills_support.mark_paid(
            database,
            occurrence_id=await the_occurrence(database, bill_id=bill_id, due_date=when),
            transaction_id=paid_with,
        )


async def the_projected(database: TestDatabase, *, viewer: Viewer) -> tuple[ProjectedAmount, ...]:
    """A forecast's projected figures, read the way a screen reads them."""
    async with forecast.acts_on(database) as acts:
        return await acts.read_projected(viewer=viewer)


def in_the_month(amounts: Sequence[ProjectedAmount], month: YearMonth) -> ProjectedAmount:
    """The one period of a forecast a test is about (`FCT-R01`)."""
    found = [one for one in amounts if one.month == month]
    assert len(found) == 1, f"the forecast holds {len(found)} periods for {month}"
    return found[0]


def of_name(projections: Sequence[CategoryProjection], name: str) -> CategoryProjection:
    """One category's projection by name, which is how a test says which one it means."""
    found = [one for one in projections if one.name == name]
    assert len(found) == 1, f"the projections hold {len(found)} categories named {name!r}"
    return found[0]


@pytest.mark.anyio
async def test_FCT_S15_a_category_projects_the_average_of_the_three_months_behind(
    database: TestDatabase,
) -> None:
    """`FCT-S15`, `FCT-R15`: Groceries spending of -30000, -36000 and -33000 projects -33000.

    Three complete months behind the horizon and nothing committed in that category, so what
    December projects is their average — and the answer names the months it was averaged from
    (`FCT-R20`) and carries the parts it was built from (`FCT-R21`).
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam)
    for amount_minor, posted_date in (
        (-30000, TWELFTH_OF_AUGUST),
        (-36000, TWELFTH_OF_SEPTEMBER),
        (-33000, TWELFTH_OF_OCTOBER),
    ):
        await a_row(
            database,
            checking,
            amount_minor=amount_minor,
            category_id=groceries,
            posted_date=posted_date,
        )

    projected = await the_projected(database, viewer=sam)

    assert [one.month for one in projected] == [NOVEMBER, DECEMBER, JANUARY, FEBRUARY]
    december = in_the_month(projected, DECEMBER)
    groceries_projection = of_name(december.categories, GROCERIES)
    assert groceries_projection.amount == Money.from_minor(-33000)
    assert groceries_projection.average == Money.from_minor(-33000)
    assert groceries_projection.committed.is_zero
    assert december.months_used == THE_MONTHS
    assert december.kind is Kind.PROJECTED


@pytest.mark.anyio
async def test_FCT_S16_a_bills_commitment_comes_out_of_the_average_and_is_counted_once(
    database: TestDatabase,
) -> None:
    """`FCT-S16`, `FCT-R15`: Subscriptions projects its variable spending only, -2000.

    The household has paid NETFLIX at -1599 a month since August, so that money is inside
    Subscriptions' spending for all three months — and the bill is committed for the months ahead.
    `FCT-R15` takes its -1599 out of the average, which is what stops the bill being counted twice:
    Subscriptions spends -3599, -3099 and -4099 a month, averaging -3599, so it projects -2000, the
    variable part, and the bill appears once, as committed, in each period of the horizon.
    """
    sam = await the_viewer(database)
    checking = await an_account(database, sam)
    groceries = await the_category(database, GROCERIES)
    subscriptions = await the_category(database, SUBSCRIPTIONS)
    for amount_minor, posted_date in (
        (-30000, TWELFTH_OF_AUGUST),
        (-36000, TWELFTH_OF_SEPTEMBER),
        (-33000, TWELFTH_OF_OCTOBER),
    ):
        await a_row(
            database,
            checking,
            amount_minor=amount_minor,
            category_id=groceries,
            posted_date=posted_date,
        )
    bill = await a_bill(
        database,
        viewer=sam,
        description=NETFLIX,
        amount_minor=-1599,
        next_due_date=FIFTH_OF_AUGUST,
        category_id=subscriptions,
        account_id=checking,
    )
    await pay_it(
        database,
        bill_id=bill,
        account_id=checking,
        category_id=subscriptions,
        description=NETFLIX,
        amount_minor=-1599,
    )
    for amount_minor, posted_date in (
        (-2000, TWELFTH_OF_AUGUST),
        (-1500, TWELFTH_OF_SEPTEMBER),
        (-2500, TWELFTH_OF_OCTOBER),
    ):
        await a_row(
            database,
            checking,
            amount_minor=amount_minor,
            category_id=subscriptions,
            posted_date=posted_date,
        )

    async with forecast.acts_on(database) as acts:
        committed = await acts.read_committed(viewer=sam)
    projected = await the_projected(database, viewer=sam)

    december = in_the_month(projected, DECEMBER)
    netflix = of_name(december.categories, SUBSCRIPTIONS)
    assert (netflix.average, netflix.committed, netflix.amount) == (
        Money.from_minor(-3599),
        Money.from_minor(-1599),
        Money.from_minor(-2000),
    )
    assert of_name(december.categories, GROCERIES).amount == Money.from_minor(-33000)
    december_committed = next(one for one in committed if one.month == DECEMBER)
    assert [one.amount for one in december_committed.occurrences] == [Money.from_minor(-1599)]


@pytest.mark.anyio
async def test_FCT_S17_the_month_running_carries_the_days_it_has_left(
    database: TestDatabase,
) -> None:
    """`FCT-S17`, `FCT-R16`, `FCT-R23`: -31000 is -16538 for November's 16 days, and -31000 whole.

    Groceries averages -31000 — -30000, -32000 and -31000 — and nothing is committed in it, so
    December projects the whole amount and November only the days it has left. `FCT-R16` scales the
    month in progress by the share still to come and `FCT-R23` makes that share whole minor units,
    by spreading the month across its days with the leftover on the last one: November's 16 days are
    15 of 1033 and the 30th's 1043.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam)
    for amount_minor, posted_date in (
        (-30000, TWELFTH_OF_AUGUST),
        (-32000, TWELFTH_OF_SEPTEMBER),
        (-31000, TWELFTH_OF_OCTOBER),
    ):
        await a_row(
            database,
            checking,
            amount_minor=amount_minor,
            category_id=groceries,
            posted_date=posted_date,
        )

    projected = await the_projected(database, viewer=sam)

    current = the_horizon_for(clock=FixedClock(forecast.NOW), zone=sam.time_zone).current
    november = of_name(in_the_month(projected, NOVEMBER).categories, GROCERIES)
    december = of_name(in_the_month(projected, DECEMBER).categories, GROCERIES)
    days = the_days_of_a_month(Money.from_minor(-31000), month=NOVEMBER)
    assert (current.days_elapsed, current.days_remaining) == (14, 16)
    assert november.amount == Money.from_minor(-16538)
    assert december.amount == Money.from_minor(-31000), "a month that has not begun is whole"
    assert sum_money(days) == Money.from_minor(-31000), "the days come to the whole month"
    assert sum_money(days[current.days_elapsed :]) == november.amount, "and these are its days left"
    assert the_share_that_remains(Money.from_minor(-31000), period=current) == november.amount


@pytest.mark.anyio
async def test_FCT_S18_a_category_whose_average_is_its_bill_projects_zero(
    database: TestDatabase,
) -> None:
    """`FCT-S18`, `FCT-R17`: Housing's average of -1599 is the committed rent, so it projects zero.

    The household has paid RENT at -1599 a month for the three complete months and the bill is
    committed, so the subtraction leaves nothing at all: Housing projects zero rather than a
    negative figure — a projection never crosses to the other side of the month — while the rent
    itself is still carried as committed for every period of the horizon.
    """
    sam = await the_viewer(database)
    housing = await the_category(database, HOUSING)
    checking = await an_account(database, sam)
    bill = await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        next_due_date=FIFTH_OF_AUGUST,
        category_id=housing,
        account_id=checking,
    )
    await pay_it(
        database,
        bill_id=bill,
        account_id=checking,
        category_id=housing,
        description=RENT,
        amount_minor=-1599,
    )

    async with forecast.acts_on(database) as acts:
        committed = await acts.read_committed(viewer=sam)
    projected = await the_projected(database, viewer=sam)

    december = in_the_month(projected, DECEMBER)
    rent = of_name(december.categories, HOUSING)
    assert rent.average == Money.from_minor(-1599)
    assert rent.committed == Money.from_minor(-1599)
    assert rent.amount.is_zero, "a subtraction that leaves nothing projects zero"
    assert all(one.amount.minor_units <= 0 for one in december.categories), "never the other side"
    december_committed = next(one for one in committed if one.month == DECEMBER)
    assert december_committed.amount == Money.from_minor(-1599)


@pytest.mark.anyio
async def test_FCT_S19_the_months_the_household_has_are_the_ones_it_uses(
    database: TestDatabase,
) -> None:
    """`FCT-S19`, `FCT-R18`: two complete months of history, used and said so.

    Only September and October hold a row, so those are the months the projection is modelled from
    and the answer names them. August is not a month of noughts to be averaged in — it is a month
    nothing is known about, and counting it as nought would halve the figure by accident.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam)
    await a_row(
        database,
        checking,
        amount_minor=-30000,
        category_id=groceries,
        posted_date=TWELFTH_OF_SEPTEMBER,
    )
    await a_row(
        database,
        checking,
        amount_minor=-36000,
        category_id=groceries,
        posted_date=TWELFTH_OF_OCTOBER,
    )

    projected = await the_projected(database, viewer=sam)

    december = in_the_month(projected, DECEMBER)
    assert december.months_used == (SEPTEMBER, OCTOBER)
    assert not december.has_no_history_to_work_from
    assert of_name(december.categories, GROCERIES).amount == Money.from_minor(-33000)


@pytest.mark.anyio
async def test_FCT_S19_with_no_history_every_projection_is_zero_and_it_is_said(
    database: TestDatabase,
) -> None:
    """`FCT-S19`, `FCT-R18`: nothing behind the horizon projects nought, and the answer says so.

    A household with an account and no transaction in any of the three months behind the horizon has
    no history to work from: every category is carried with a nought — `CAT-R29`'s own habit, so no
    reader has to supply it — and the answer says it has none, which is the fact `FCT-R25` and the
    basis statement are worded from (`FCT-R28`).
    """
    sam = await the_viewer(database)
    await an_account(database, sam)

    projected = await the_projected(database, viewer=sam)

    assert [one.month for one in projected] == [NOVEMBER, DECEMBER, JANUARY, FEBRUARY]
    for period in projected:
        assert period.has_no_history_to_work_from
        assert period.months_used == ()
        assert period.spending.is_zero
        assert period.income.is_zero
    december = in_the_month(projected, DECEMBER)
    assert len(december.categories) == 12, "every expense category is carried, nought and all"
    assert len(december.income_categories) == 2, "and the income pair with them"
    assert all(one.amount.is_zero for one in december.categories)


@pytest.mark.anyio
async def test_FCT_S20_income_is_projected_the_same_way_and_carried_with_its_months(
    database: TestDatabase,
) -> None:
    """`FCT-S20`, `FCT-R19` to `R21`: +50000 a month projects +50000, labelled and taken apart.

    Income is read from the `INCOME` categories by exactly the arithmetic the spending side uses, so
    December's projected income is +50000 — the same figure the household earned in each of the
    three months — labelled projected, carried with the per-category figures it was built from, and
    naming the months it was averaged from.
    """
    sam = await the_viewer(database)
    salary = await the_category(database, SALARY)
    checking = await an_account(database, sam)
    for posted_date in (TWELFTH_OF_AUGUST, TWELFTH_OF_SEPTEMBER, TWELFTH_OF_OCTOBER):
        await a_row(
            database,
            checking,
            amount_minor=50000,
            category_id=salary,
            posted_date=posted_date,
            description="SALARY - Northfield Systems",
        )

    projected = await the_projected(database, viewer=sam)

    december = in_the_month(projected, DECEMBER)
    assert december.kind is Kind.PROJECTED
    assert december.income == Money.from_minor(50000)
    assert december.months_used == THE_MONTHS
    assert of_name(december.income_categories, SALARY).amount == Money.from_minor(50000)
    other = of_name(december.income_categories, "Other Income")
    assert other.amount.is_zero, "the other income category is carried, with a nought"
    assert [one.name for one in december.categories if not one.amount.is_zero] == []
