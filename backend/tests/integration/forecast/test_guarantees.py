"""The guarantees a forecast makes: `FCT-S21` to `FCT-S25`, and the period record of `FCT-R26`.

A forecast has no route until the screens arrive (slice 6.6), so the read is driven through
`tests/support/forecast.acts_on` over a real database — the store, the rules and the scope are the
real ones. What is not real is nothing: the rows are written straight to the schema because "a month
of data" is what a scenario says, and how a row arrives is the sync's and the import's own.

- `FCT-S21` — every row a forecast reads is unchanged afterwards (`FCT-R24`).
- `FCT-S22` — two complete months and a sync that has never succeeded are both named, and no account
  is (`FCT-R18`, `FCT-R25`, `FCT-R30`, `FCT-R14`).
- `FCT-S23` — the answer is the same figures the dashboard's panels and any API caller read, because
  there is one computation behind all three (`FCT-R26`, `FCT-R31`, `SPD-R36`).
- `FCT-S24` — a `VIEWER` reads it and is refused a change by role (`FCT-R27`, `IDN-R12`).
- `FCT-S25` — two reads at one clock are identical, and no forecast is stored anywhere
  (`FCT-R04`, `FCT-R22`, `FCT-R24`).
- `FCT-R26` — every period carries its income, spending, actual, committed and projected figures,
  each labelled as the kind of figure it is (`SPD-R22`).
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import pytest
import sqlalchemy as sa
from starlette.types import ASGIApp

from spendle.accounts.adapters import tables as account_tables
from spendle.accounts.domain.accounts import Visibility
from spendle.bills.adapters import tables as bill_tables
from spendle.bills.domain.detection import Cadence
from spendle.categories.adapters import tables as category_tables
from spendle.forecast.domain.figures import Kind, LabelledAmount
from spendle.forecast.domain.forecast import Forecast
from spendle.identity.adapters import tables as identity_tables
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Role, Viewer
from spendle.sync.adapters import tables as sync_tables
from tests.support import accounts as accounts_support
from tests.support import api, categories, forecast, identity
from tests.support import bills as bills_support
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOVEMBER = YearMonth(2026, 11)
DECEMBER = YearMonth(2026, 12)
JANUARY = YearMonth(2027, 1)
FEBRUARY = YearMonth(2027, 2)
SEPTEMBER = YearMonth(2026, 9)
OCTOBER = YearMonth(2026, 10)
A_DAY_IN_SEPTEMBER = date(2026, 9, 12)
A_DAY_IN_OCTOBER = date(2026, 10, 12)
A_DAY_IN_NOVEMBER = date(2026, 11, 5)
TWENTIETH_OF_NOVEMBER = date(2026, 11, 20)
CHECKING = "Everyday Checking"
SAM_ONLY = "Sam's Own Card"
GROCERIES = "Groceries"
RENT = "RENT - Northfield Property"
A_BILL_SAM_ALONE_SEES = "COUNSELLING - Northfield Therapy"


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
    """The application the household is set up through, and the one a Viewer is refused by."""
    return api.app_on(database, clock=clock)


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


async def another_member(
    database: TestDatabase, *, login_name: str, role: Role = Role.MEMBER
) -> Viewer:
    """One more member of the household, written straight to the schema (`IDN-R12`)."""
    await identity.add_member(database, login_name=login_name, created_at=forecast.NOW, role=role)
    return await the_viewer(database, login_name=login_name, role=role)


async def the_category(database: TestDatabase, name: str) -> str:
    """The id of one of the fourteen categories setup made (`CAT-R03`)."""
    for row in await categories.category_rows(database):
        if row["name"] == name:
            return str(row["id"])
    raise AssertionError(f"the household holds no category named {name}")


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


async def a_row(
    database: TestDatabase,
    account_id: str,
    *,
    amount_minor: int,
    category_id: str | None = None,
    posted_date: date = A_DAY_IN_NOVEMBER,
    description: str = "WHOLE FOODS MKT 104",
) -> str:
    """One transaction of the household, written straight to the schema (`ACC-R18`)."""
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
    account_id: str | None = None,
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


async def the_forecast(database: TestDatabase, *, viewer: Viewer) -> Forecast:
    """A forecast, read the way a screen reads one."""
    async with forecast.acts_on(database) as acts:
        return await acts.read_forecast(viewer=viewer)


async def every_row(database: TestDatabase) -> dict[str, list[dict[str, Any]]]:
    """Every row of every table a forecast reads, as the database holds it (`FCT-S21`)."""
    return {
        "accounts": await accounts_support.rows(database, account_tables.accounts),
        "transactions": await accounts_support.rows(database, account_tables.transactions),
        "bills": await bills_support.rows(database, bill_tables.bills),
        "occurrences": await bills_support.rows(database, bill_tables.bill_occurrences),
        "categories": await bills_support.rows(database, category_tables.categories),
        "connections": await bills_support.rows(database, sync_tables.connections),
        "members": await identity.rows(database, identity_tables.members),
    }


async def the_stored_tables(database: TestDatabase) -> tuple[str, ...]:
    """Every table the schema holds, so "nothing is stored" can be read rather than assumed."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.text(
                "select table_name from information_schema.tables "
                "where table_schema = 'public' order by table_name"
            )
        )
        return tuple(str(row[0]) for row in found)


@pytest.mark.anyio
async def test_FCT_S21_reading_a_forecast_changes_no_row(database: TestDatabase) -> None:
    """`FCT-S21`, `FCT-R24`: every row is read and none is written.

    A forecast is derived from stored data and stores nothing (`FCT-R04`, `SPD-R21`), so the proof
    is a comparison: every row of every table a forecast reads — the transactions, the bills and
    their dates, the categories, the accounts and the household's members — is read before and after
    the read, and the two are equal. The audit trail is in it too: a read that recorded itself would
    be a write, and `IDN-R51` lists the acts the trail keeps.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam, name=CHECKING)
    await a_row(database, checking, amount_minor=-8000, category_id=groceries)
    await a_row(
        database,
        checking,
        amount_minor=-2999,
        category_id=groceries,
        posted_date=A_DAY_IN_SEPTEMBER,
    )
    await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        next_due_date=TWENTIETH_OF_NOVEMBER,
        account_id=checking,
    )
    before = await every_row(database)

    answer = await the_forecast(database, viewer=sam)

    assert answer.current.spending_actual == LabelledAmount(Money.from_minor(-8000), Kind.ACTUAL)
    assert await every_row(database) == before


@pytest.mark.anyio
async def test_FCT_S22_two_months_of_history_and_a_sync_that_has_never_succeeded(
    database: TestDatabase,
) -> None:
    """`FCT-S22`, `FCT-R18`, `FCT-R25`, `FCT-R30`, `FCT-R14`: the answer names both, and no account.

    The household has two complete months of history — nothing was counted in August, so the
    projection uses September and October and says so — and nothing has ever synced, which the
    answer states by naming no sync at all rather than an age of nought. The rows on `sam`'s own
    private account are in neither the figures nor the statement, which is the whole of `SPD-R12`:
    a forecast names no account, so the silence cannot be told from an absent account.
    """
    sam = await the_viewer(database)
    alex = await another_member(database, login_name="alex")
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam, name=CHECKING)
    await a_row(
        database,
        checking,
        amount_minor=-30000,
        category_id=groceries,
        posted_date=A_DAY_IN_SEPTEMBER,
    )
    await a_row(
        database,
        checking,
        amount_minor=-36000,
        category_id=groceries,
        posted_date=A_DAY_IN_OCTOBER,
    )
    sam_alone = await an_account(database, sam, name=SAM_ONLY, visibility=Visibility.PRIVATE)
    await a_row(
        database,
        sam_alone,
        amount_minor=-5000,
        category_id=groceries,
        posted_date=A_DAY_IN_OCTOBER,
    )
    await a_bill(
        database,
        viewer=sam,
        description=A_BILL_SAM_ALONE_SEES,
        amount_minor=-777,
        next_due_date=TWENTIETH_OF_NOVEMBER,
        account_id=sam_alone,
    )

    answer = await the_forecast(database, viewer=alex)

    assert answer.current.projected.months_used == (SEPTEMBER, OCTOBER)
    assert answer.freshness.last_successful_sync_at is None
    assert answer.freshness.age is None
    assert answer.freshness.has_never_succeeded is True

    groceries_projection = next(
        one for one in answer.current.projected.categories if one.name == GROCERIES
    )
    assert groceries_projection.average == Money.from_minor(-33000), "two months, not three"
    assert groceries_projection.amount == Money.from_minor(-17600), "16 days of that average"
    assert all(
        one.description != A_BILL_SAM_ALONE_SEES
        for period in answer.periods
        for one in period.committed.occurrences
    )
    assert SAM_ONLY not in answer.basis.as_words()
    assert A_BILL_SAM_ALONE_SEES not in answer.basis.as_words()

    sams_own = await the_forecast(database, viewer=sam)
    assert A_BILL_SAM_ALONE_SEES in [
        one.description for one in sams_own.current.committed.occurrences
    ]


@pytest.mark.anyio
async def test_FCT_S23_the_page_and_the_panels_read_the_one_computation(
    database: TestDatabase,
) -> None:
    """`FCT-S23`, `FCT-R26`, `FCT-R31`, `SPD-R36`: three callers, one set of figures.

    `FCT-R31` returns a forecast to the dashboard, the Forecast page and any API caller from *one*
    computation, so the answer is not merely equal to the three reads it is made of — it *is* them:
    the period's actual, its committed figure and its projection are the very records
    `read_actual`, `read_committed` and `read_projected` return, period for period. The routes that
    carry it arrive with the screens (slice 6.6) and the dashboard's panels in phase 8; what is
    proven here is that both will be handed one answer rather than three that agree.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam, name=CHECKING)
    await a_row(database, checking, amount_minor=-8000, category_id=groceries)
    await a_row(
        database,
        checking,
        amount_minor=-30000,
        category_id=groceries,
        posted_date=A_DAY_IN_SEPTEMBER,
    )
    await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        next_due_date=TWENTIETH_OF_NOVEMBER,
        account_id=checking,
    )

    async with forecast.acts_on(database) as acts:
        answer = await acts.read_forecast(viewer=sam)
        actual = await acts.read_actual(viewer=sam)
        committed = await acts.read_committed(viewer=sam)
        projected = await acts.read_projected(viewer=sam)

    assert answer.current.actual == actual
    assert [one.committed for one in answer.periods] == list(committed)
    assert [one.projected for one in answer.periods] == list(projected)
    for period, one_committed, one_projected in zip(
        answer.periods, committed, projected, strict=True
    ):
        assert period.spending_committed == LabelledAmount(
            amount=one_committed.amount, kind=Kind.COMMITTED
        )
        assert period.spending_projected.amount == one_projected.spending


@pytest.mark.anyio
async def test_FCT_S24_a_viewer_reads_the_forecast_and_their_change_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`FCT-S24`, `FCT-R27`, `IDN-R12`: read for every member, refused by role for a Viewer.

    A forecast is a read of shared data, so a `VIEWER` is answered like anybody else — there is no
    role in the read at all (`FCT-R27`). The change they attempt is refused before it is made, in
    the role's own words (`IDN-R50`), and the refusal comes from the request rather than from the
    forecast: the same Viewer reads it and may not write anything.
    """
    sam = await the_viewer(database)
    checking = await an_account(database, sam, name=CHECKING)
    await identity.add_member(database, login_name="vic", created_at=forecast.NOW, role=Role.VIEWER)
    vic = await the_viewer(database, login_name="vic", role=Role.VIEWER)

    async with forecast.acts_on(database) as acts:
        answer = await acts.read_forecast(viewer=vic)
    assert [one.month for one in answer.periods] == [NOVEMBER, DECEMBER, JANUARY, FEBRUARY]

    async with api.joined(app, login_name="vic") as (client, token):
        refused = await bills_support.add_bill(
            client,
            token=token,
            description=RENT,
            expected_amount="-15.99",
            cadence="MONTHLY",
            next_due_date="2026-11-20",
            account_id=checking,
        )

    assert refused.status_code == 403, refused.text
    assert refused.json()["error"]["code"] == "forbidden"
    assert await bills_support.bill_rows(database) == [], "the refused bill was not written"


@pytest.mark.anyio
async def test_FCT_S25_two_reads_of_one_clock_are_identical_and_nothing_is_stored(
    database: TestDatabase,
) -> None:
    """`FCT-S25`, `FCT-R04`, `FCT-R22`, `FCT-R24`: recomputed from scratch, and the same answer.

    The whole horizon is recomputed rather than read back (`FCT-R04`), so there is no stored
    forecast for the second read to differ from: the two answers are equal in every part, and the
    schema holds no table that could have kept one. That is what makes "identical in every amount,
    label and ordering" (`FCT-S04`) a property of the arithmetic rather than of a cache.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam, name=CHECKING)
    await a_row(database, checking, amount_minor=-8000, category_id=groceries)
    await a_row(
        database,
        checking,
        amount_minor=-30000,
        category_id=groceries,
        posted_date=A_DAY_IN_SEPTEMBER,
    )
    await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        next_due_date=TWENTIETH_OF_NOVEMBER,
        account_id=checking,
    )

    first = await the_forecast(database, viewer=sam)
    second = await the_forecast(database, viewer=sam)

    assert first == second
    stored = await the_stored_tables(database)
    assert [one for one in stored if "forecast" in one or "projection" in one] == []
    assert [one.month for one in first.periods] == [NOVEMBER, DECEMBER, JANUARY, FEBRUARY]


@pytest.mark.anyio
async def test_FCT_R26_every_period_carries_its_five_figures_with_their_kinds(
    database: TestDatabase,
) -> None:
    """`FCT-R26`, `SPD-R22`, `R02`, `R05`: income and spending, actual, committed and projected.

    Each of the five figures the rule names is read for every period of the horizon, and each is
    labelled as the kind of figure it is — the three are never added together silently. The month
    in progress is the only one with an actual, and it carries its days elapsed and remaining; a
    period that has not begun has no actual at all rather than a nought, because nothing has
    happened there yet (`SPD-R25`); the committed figure is on the spending side only, because
    nothing commits money into an account (`FCT-R08`).
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    salary = await the_category(database, "Salary")
    checking = await an_account(database, sam, name=CHECKING)
    await a_row(database, checking, amount_minor=-8000, category_id=groceries)
    await a_row(database, checking, amount_minor=50000, category_id=salary, description="SALARY")
    await a_row(
        database,
        checking,
        amount_minor=-30000,
        category_id=groceries,
        posted_date=A_DAY_IN_SEPTEMBER,
    )
    await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        next_due_date=TWENTIETH_OF_NOVEMBER,
        account_id=checking,
    )

    answer = await the_forecast(database, viewer=sam)

    assert [one.month for one in answer.periods] == [NOVEMBER, DECEMBER, JANUARY, FEBRUARY]
    november = answer.current
    assert november.period.is_in_progress is True
    assert (november.period.days_elapsed, november.period.days_remaining) == (14, 16)
    assert november.spending_actual == LabelledAmount(Money.from_minor(-8000), Kind.ACTUAL)
    assert november.income_actual == LabelledAmount(Money.from_minor(50000), Kind.ACTUAL)
    assert november.spending_committed == LabelledAmount(Money.from_minor(-1599), Kind.COMMITTED)
    assert november.spending_projected == LabelledAmount(Money.from_minor(-16000), Kind.PROJECTED)
    assert november.income_projected == LabelledAmount(Money.from_minor(0), Kind.PROJECTED)

    for later in answer.periods[1:]:
        assert later.period.is_in_progress is False
        assert later.actual is None, "nothing has happened in a month that has not begun"
        assert later.spending_actual is None
        assert later.income_actual is None
        assert later.spending_committed.kind is Kind.COMMITTED
        assert later.spending_projected.kind is Kind.PROJECTED
    assert answer.periods[1].spending_projected == LabelledAmount(
        Money.from_minor(-30000), Kind.PROJECTED
    ), "a whole month is the whole figure (`FCT-R16`)"
