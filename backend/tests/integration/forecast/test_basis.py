"""What a forecast says about itself: `FCT-S26` to `FCT-S28`, over a real household.

A forecast has no route until the screens arrive (slice 6.6), so the read is driven through
`tests/support/forecast.acts_on`, and the bills are made by the bills area's own acts. The sync of
`FCT-S28` is a real one: the connection is claimed and validated through the API against the fake
bank of `003` section 4, over a real socket, so the instant the statement names is one this
application wrote rather than one a fixture arranged.

- `FCT-S26` — six confirmed bills and three complete months across eleven categories, and the
  statement names all four figures (`FCT-R28`).
- `FCT-S27` — every amount in the statement equals the figure it describes (`FCT-R29`).
- `FCT-S28` — a last successful sync twenty hours before the reading is named with its age
  (`FCT-R30`, `SPD-R24`).
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta

import pytest
from starlette.types import ASGIApp

from spendle.bills.domain.detection import Cadence
from spendle.forecast.domain.forecast import Forecast
from spendle.shared.domain.money import Money, sum_money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_support
from tests.support import api, categories, forecast, identity, sync
from tests.support import bills as bills_support
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

AUGUST = YearMonth(2026, 8)
SEPTEMBER = YearMonth(2026, 9)
OCTOBER = YearMonth(2026, 10)
NOVEMBER = YearMonth(2026, 11)
THE_MONTHS = (AUGUST, SEPTEMBER, OCTOBER)
CHECKING = "Everyday Checking"
#: `CAT-R03`'s twelve expense categories less one, so eleven of them hold something (`FCT-S26`).
ELEVEN_CATEGORIES = (
    "Groceries",
    "Dining",
    "Housing",
    "Utilities",
    "Transportation",
    "Insurance",
    "Health",
    "Entertainment",
    "Shopping",
    "Subscriptions",
    "Other Spending",
)
#: What one month's row in each of those eleven categories comes to, and what eleven of them
#: average.
A_MONTHS_ROW = -10000
SIX_BILLS = (
    ("RENT - Northfield Property", -160000, 1),
    ("HOME INSURANCE - Northfield Mutual", -24000, 5),
    ("SUBSCRIPTIONS - Northfield Stream", -9599, 15),
    ("WATER - Northfield Utilities", -3250, 18),
    ("INTERNET - Northfield Fibre", -30500, 22),
    ("GYM - Northfield Fitness", -2000, 25),
)
#: `FCT-R28`: what the six bills above commit in one month, in minor units.
THE_SIX_BILLS_TOTAL = -229349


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
    """The application, with `SYN-R03`'s test-only setting on, which is how the fake is reached."""
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


@pytest.fixture(autouse=True)
def the_household_is_set_up(app: ASGIApp) -> None:
    """The real setup's household, so the member and the fourteen categories are real rows."""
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


async def the_category(database: TestDatabase, name: str) -> str:
    """The id of one of the fourteen categories setup made (`CAT-R03`)."""
    for row in await categories.category_rows(database):
        if row["name"] == name:
            return str(row["id"])
    raise AssertionError(f"the household holds no category named {name}")


async def an_account(database: TestDatabase, household: Viewer, *, name: str) -> str:
    """An account of the household, written straight to the schema (`ACC-R05`, `ACC-R11`)."""
    return await accounts_support.add_account(
        database,
        household_id=household.household_id,
        owner_member_id=household.member_id,
        name=name,
    )


def the_tenth_of(month: YearMonth) -> date:
    """A day inside one of the months a projection is modelled from (`FCT-R15`)."""
    return date(month.year, month.month, 10)


async def a_row(
    database: TestDatabase, account_id: str, *, month: YearMonth, category_id: str
) -> str:
    """One transaction of one month, written straight to the schema (`ACC-R18`)."""
    return await accounts_support.add_transaction(
        database,
        account_id=account_id,
        amount_minor=A_MONTHS_ROW,
        description="WHOLE FOODS MKT 104",
        posted_date=the_tenth_of(month),
        category_id=category_id,
    )


async def a_bill(
    database: TestDatabase,
    *,
    viewer: Viewer,
    description: str,
    amount_minor: int,
    next_due_date: date,
    account_id: str,
) -> str:
    """A monthly bill a member adds by hand, which is how a bill exists at all (`BIL-R13`)."""
    async with bills_support.acts_on(database, now=forecast.NOW) as acts:
        bill = await acts.add(
            viewer=viewer,
            description=description,
            expected_amount_minor=amount_minor,
            cadence=Cadence.MONTHLY,
            next_due_date=next_due_date,
            account_id=account_id,
        )
    return bill.id


async def the_forecast(
    database: TestDatabase, *, viewer: Viewer, now: datetime = forecast.NOW
) -> Forecast:
    """A forecast, read the way a screen reads one."""
    async with forecast.acts_on(database, now=now) as acts:
        return await acts.read_forecast(viewer=viewer)


async def a_month_of_history_and_six_bills(database: TestDatabase, *, viewer: Viewer) -> str:
    """`FCT-S26`'s household: three complete months across eleven categories, and six bills.

    Every one of the eleven categories holds a row in each of the three months behind the horizon,
    so the months averaged are all three and the categories are the eleven with something to
    project; `Fees` is the twelfth expense category and holds nothing, which is what keeps the
    statement's count at eleven rather than twelve.
    """
    checking = await an_account(database, viewer, name=CHECKING)
    for month in THE_MONTHS:
        for name in ELEVEN_CATEGORIES:
            await a_row(
                database,
                checking,
                month=month,
                category_id=await the_category(database, name),
            )
    for description, amount_minor, day in SIX_BILLS:
        await a_bill(
            database,
            viewer=viewer,
            description=description,
            amount_minor=amount_minor,
            next_due_date=date(2026, 11, day),
            account_id=checking,
        )
    return checking


@pytest.mark.anyio
async def test_FCT_S26_the_statement_names_the_bills_the_average_and_the_categories(
    database: TestDatabase,
) -> None:
    """`FCT-S26`, `FCT-R28`: six bills, their total, the three-month average and eleven categories.

    Every fact the rule names is here: the bills counted and what they commit, the months averaged,
    the categories and what they average to. The counts and totals are read as figures and the same
    facts are read as words, because a statement is read by a member rather than by a program.
    """
    sam = await the_viewer(database)
    await a_month_of_history_and_six_bills(database, viewer=sam)

    answer = await the_forecast(database, viewer=sam)
    statement = answer.basis

    assert statement.bills_counted == 6
    assert statement.committed_total == Money.from_minor(THE_SIX_BILLS_TOTAL)
    assert statement.months_averaged == THE_MONTHS
    assert statement.categories_counted == 11
    assert statement.projected_total == Money.from_minor(A_MONTHS_ROW * len(ELEVEN_CATEGORIES))

    words = statement.as_words()
    assert "6 bills" in words
    assert "$2,293.49" in words
    assert "3-month average of variable spending" in words
    assert "11 categories" in words
    assert "$1,100.00" in words
    assert "August to October 2026" in words


@pytest.mark.anyio
async def test_FCT_S27_every_amount_in_the_statement_equals_the_figure_it_describes(
    database: TestDatabase,
) -> None:
    """`FCT-S27`, `FCT-R29`: the statement compared against the answer it was generated from.

    Nothing in the sentence is a second arithmetic: the bills' total is the month's committed
    figure, the count is the bills behind that figure, the months are the ones the projection used,
    and the variable total is the sum of the per-category figures the answer carries. Every amount
    is also
    read back out of the words, which is what makes the sentence and the figures one answer rather
    than two that happen to agree today.
    """
    sam = await the_viewer(database)
    await a_month_of_history_and_six_bills(database, viewer=sam)

    answer = await the_forecast(database, viewer=sam)
    statement = answer.basis
    november = answer.current

    assert statement.committed_total == november.committed.amount
    assert statement.bills_counted == len({one.bill_id for one in november.committed.occurrences})
    assert statement.months_averaged == november.projected.months_used
    monthly = [one.average - one.committed for one in november.projected.categories]
    counted = [one for one in monthly if not one.is_zero]
    assert statement.categories_counted == len(counted) == 11
    assert statement.projected_total == sum_money(counted)

    words = statement.as_words()
    assert statement.committed_total.format() in words
    assert statement.projected_total.format() in words
    assert f"{statement.bills_counted} bills" in words
    assert f"{statement.categories_counted} categories" in words


@pytest.mark.anyio
async def test_FCT_S28_the_last_successful_sync_is_named_with_its_age(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`FCT-S28`, `FCT-R30`, `SPD-R24`: a sync twenty hours before the fixed clock, named with it.

    The sync is a real one: the connection is claimed and then validated through the API against the
    fake bank, and the validation is the call that succeeded — `SYN-R07` writes the time of the last
    successful sync on the attempt that succeeded. Twenty hours later the forecast is read, and the
    instant and the age are both in the answer, which is what a screen showing synced data owes
    (`SPD-R24`). A household nothing has ever synced for is the other case, and says so
    (`FCT-R25`, `FCT-S22`).
    """
    sam = await the_viewer(database)
    with FakeBank() as bank:
        async with api.joined(app) as (owner, owner_token):
            connection_id = await sync.a_claimed_connection(
                owner, token=owner_token, bank=bank, name="Northfield Bank"
            )
            answered = await sync.validate_connection(owner, connection_id, token=owner_token)
            assert answered.status_code == 200, answered.text
            held = await sync.connection_rows(database)

        twenty_hours_later = forecast.NOW + timedelta(hours=20)
        answer = await the_forecast(database, viewer=sam, now=twenty_hours_later)

    assert [row["last_successful_sync_at"] for row in held] == [forecast.NOW]
    assert answer.freshness.last_successful_sync_at == forecast.NOW
    assert answer.freshness.age == timedelta(hours=20)
    assert answer.freshness.has_never_succeeded is False
