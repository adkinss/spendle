"""The actual figures of a month over the real tables: `FCT-S05`, `FCT-S06`.

A forecast has no route until the screens arrive (slice 6.6), so the read is driven through
`tests/support/forecast.acts_on` over the household the *real* setup made — its fourteen categories
(`CAT-R03`), the real tables, and the categories area's own one computation for a month's figures.
The rows are written straight to the schema through `tests/support/accounts`, because each scenario
says "November transactions": what is held here is which rows a forecast's actual figures are handed
and what they come to, and how a row arrives is the sync's and the import's own.

- `FCT-S05` — the forecast's actual spending and income are the categories endpoint's own, figure
  for figure, because there is one computation behind both (`CAT-R34`, `SPD-R36`).
- `FCT-S06` — a transfer pair and a transaction marked "leave out of reports" are in neither
  (`ACC-R28`, `ACC-R23`, `CAT-R30`).
- `FCT-S39` — the two rows of a paid-through pair: the purchase is in the actual and the funding is
  not, because the category totals the actual is made of leave it out (`ACC-R74`).

The month is not an argument of the read: `FCT-R06` is about *the current month's* figures, and
`FCT-R02` is what says which month that is, so the clock decides it. One test moves the clock to
show that it does, and to show that the month is the household's own calendar rather than UTC's
(`SPD-R06`).
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.accounts import AccountType, Visibility
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_support
from tests.support import api, categories, forecast, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOVEMBER = YearMonth(2026, 11)
DECEMBER = YearMonth(2026, 12)
A_DAY_IN_NOVEMBER = date(2026, 11, 12)
GROCERIES = "Groceries"
SALARY = "Salary"
CHECKING = "Everyday Checking"
SAVINGS = "Rainy Day Savings"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, which is the phase's own (`FCT-S01`)."""
    return FixedClock(forecast.NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application the household is set up through (`IDN-R01`).

    Nothing here reaches the bank or a file: the rows a scenario needs are written straight to the
    schema, and what the setup is for is the household and the set it comes with (`CAT-R03`).
    """
    return api.app_on(database, clock=clock)


@pytest.fixture(autouse=True)
def the_household_is_set_up(database: TestDatabase, app: ASGIApp) -> None:
    """The real setup's household, so the fourteen categories of `CAT-R03` are the spec's own."""
    asyncio.run(_set_the_instance_up(app))


async def _set_the_instance_up(app: ASGIApp) -> None:
    """One browser sets the instance up, and signs out again (`IDN-R01`, `IDN-R38`)."""
    async with api.signed_in(app):
        return


async def the_category(database: TestDatabase, name: str) -> str:
    """The id of one of the fourteen categories setup made (`CAT-R03`)."""
    for row in await categories.category_rows(database):
        if row["name"] == name:
            return str(row["id"])
    raise AssertionError(f"the household holds no category named {name}")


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


async def an_account(
    database: TestDatabase,
    household: Viewer,
    *,
    name: str,
    visibility: Visibility | str = Visibility.SHARED,
    type: AccountType | str = AccountType.CHECKING,
) -> str:
    """An account of the household, written straight to the schema (`ACC-R05`, `ACC-R11`).

    The type is a caller's to name, because which account of a paid-through pair is the wallet is a
    fact about the two types (`ACC-R72`).
    """
    return await accounts_support.add_account(
        database,
        household_id=household.household_id,
        owner_member_id=household.member_id,
        name=name,
        type=type,
        visibility=visibility,
    )


async def a_row(
    database: TestDatabase,
    account_id: str,
    *,
    amount_minor: int,
    category_id: str | None = None,
    description: str = "WHOLE FOODS MKT 104",
    posted_date: date = A_DAY_IN_NOVEMBER,
    excluded: bool = False,
) -> str:
    """One transaction of the month, written straight to the schema (`ACC-R18`)."""
    return await accounts_support.add_transaction(
        database,
        account_id=account_id,
        amount_minor=amount_minor,
        description=description,
        posted_date=posted_date,
        category_id=category_id,
        excluded_from_reports=excluded,
    )


@pytest.mark.anyio
async def test_FCT_S05_the_forecast_and_the_categories_endpoint_read_one_answer(
    database: TestDatabase,
) -> None:
    """`FCT-S05`, `FCT-R06`: -8000 of spending and +50000 of income, from both readers.

    `FCT-R06` makes a forecast's actual figures *the category totals* of `CAT-R29` and `CAT-R31` for
    the month, and `CAT-R34` and `SPD-R36` make those the same figures the categories endpoint
    returns. So the two readers are read here and compared figure for figure: there is one
    computation and the forecast reads it, rather than a second arithmetic that happens to agree.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    salary = await the_category(database, SALARY)
    checking = await an_account(database, sam, name=CHECKING)
    await a_row(database, checking, amount_minor=-8000, category_id=groceries)
    await a_row(database, checking, amount_minor=50000, category_id=salary, description="SALARY")

    async with forecast.acts_on(database) as acts:
        actual = await acts.read_actual(viewer=sam)
    async with categories.acts_on(database) as acts:
        totals = await acts.read_totals(viewer=sam, month=NOVEMBER)

    assert actual.month == NOVEMBER
    assert actual.spending == Money.from_minor(-8000)
    assert actual.income == Money.from_minor(50000)
    # `FCT-R06`, `SPD-R36`: not merely equal — the same figures, read from the one computation.
    assert actual.spending == totals.spending
    assert actual.income == totals.income


@pytest.mark.anyio
async def test_FCT_S06_a_transfer_and_a_row_out_of_reports_are_in_no_actual(
    database: TestDatabase,
) -> None:
    """`FCT-S06`, `FCT-R07`: neither is in the month's actual, and neither reader has to say why.

    The one ordinary row of -1000 is what the month's actual is. The two halves of the transfer
    carry categories a rule could have given them, so a figure that counted them would show -6000 of
    spending and +5000 of income (`ACC-R28`); the flagged row is in its account's list and balance
    and in no figure (`ACC-R23`). Both exclusions are `CAT-R30`'s, made before a row reaches this
    area, which is why `FCT-R07` is a statement about the figures rather than a rule of its own.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    salary = await the_category(database, SALARY)
    checking = await an_account(database, sam, name=CHECKING)
    savings = await an_account(database, sam, name=SAVINGS)
    await a_row(database, checking, amount_minor=-1000, category_id=groceries)
    leaving = await a_row(
        database, checking, amount_minor=-5000, category_id=groceries, description="TRANSFER OUT"
    )
    arriving = await a_row(
        database, savings, amount_minor=5000, category_id=salary, description="TRANSFER IN"
    )
    await accounts_support.link_transfer(
        database, transaction_a_id=leaving, transaction_b_id=arriving
    )
    await a_row(
        database,
        checking,
        amount_minor=-2000,
        category_id=groceries,
        description="OUT OF REPORTS",
        excluded=True,
    )

    async with forecast.acts_on(database) as acts:
        actual = await acts.read_actual(viewer=sam)

    assert actual.month == NOVEMBER
    assert actual.spending == Money.from_minor(-1000)
    assert actual.income.is_zero


@pytest.mark.anyio
async def test_FCT_S39_the_funding_of_a_pair_is_in_no_actual(database: TestDatabase) -> None:
    """`FCT-S39`, `FCT-R07` with `ACC-R74`: the purchase once, and not the row that paid for it.

    Both rows are inside the current month and carry the same category, so a figure that counted the
    funding would say the month spent 5000 for money spent once. `FCT-R07` makes an actual the
    category totals of `CAT-R30`, which is where the funding is left out, so the assertion here is
    about the figure this area reads rather than about a rule of its own.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam, name=CHECKING)
    paypal = await an_account(database, sam, name="PayPal", type=AccountType.WALLET)
    purchase = await a_row(
        database, paypal, amount_minor=-2500, category_id=groceries, description="Coffee Co"
    )
    funding = await a_row(
        database,
        checking,
        amount_minor=-2500,
        category_id=groceries,
        description="PAYPAL *INST XFER",
    )
    await accounts_support.link_paid_through(
        database, purchase_transaction_id=purchase, funding_transaction_id=funding
    )

    async with forecast.acts_on(database) as acts:
        actual = await acts.read_actual(viewer=sam)

    assert actual.month == NOVEMBER
    assert actual.spending == Money.from_minor(-2500)
    assert actual.income.is_zero


@pytest.mark.anyio
async def test_FCT_R06_the_month_read_is_the_month_the_household_is_in(
    database: TestDatabase,
) -> None:
    """`FCT-R06` with `FCT-R02` and `SPD-R06`: the clock says which month, in the household's zone.

    A forecast's actual is *the current month's*, so the read asks for no month of its own. Moving
    the clock moves the answer — and the month is the household's own calendar rather than UTC's:
    half past midnight UTC on 1 December is the evening of 30 November in New York, so the
    household is still in November. That is the same instant-and-zone fact `FCT-S02` reads 14 days
    elapsed from, and `FCT-R02` is what makes the two agree.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam, name=CHECKING)
    await a_row(database, checking, amount_minor=-8000, category_id=groceries)

    async with forecast.acts_on(database) as acts:
        here = await acts.read_actual(viewer=sam)
    async with forecast.acts_on(database, now=datetime(2026, 12, 10, 12, 0, tzinfo=UTC)) as acts:
        later = await acts.read_actual(viewer=sam)
    late = datetime(2026, 12, 1, 0, 30, tzinfo=UTC)
    async with forecast.acts_on(database, now=late) as acts:
        still_november = await acts.read_actual(viewer=sam)

    assert here.month == NOVEMBER
    assert here.spending == Money.from_minor(-8000)
    assert later.month == DECEMBER
    assert later.spending.is_zero, "December holds no rows, so its actual is nothing"
    assert still_november.month == NOVEMBER, "in the household's own zone it is still November"
    assert still_november.spending == Money.from_minor(-8000)
