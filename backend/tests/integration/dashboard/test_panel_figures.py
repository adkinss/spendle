"""What each panel's own answer carries: the API side of `DSH-S12`, `S14` to `S28` — slice 8.5.

The seven routes have existed since 8.2 and the areas behind them own every figure (`DSH-R04`,
decision **D17**), so what is proven here is what each panel's *answer* holds — the month's income
and its change from the month before (`DSH-R13`, `DSH-S14`), the month's spending as its three kinds
summed with the forecast's own basis statement beside it (`DSH-R14`, `DSH-S15`), the pay period in
progress with its low point, its period and the account it draws (`DSH-R24` to `R28`, `DSH-S16`,
`S25`, `S27`, `S28`), the chart's six history months and its forecast months (`DSH-R16`, `DSH-S17`),
the next thirty days (`DSH-R19`, `DSH-S19`, `S20`), the month taken apart with the money no category
holds as its own row (`DSH-R20`, `DSH-S21`), and the ninth reason a panel can be incomplete — a
source that stopped reporting an account (`DSH-R12`, `SYN-R45`).

**The half that is the screen's is named rather than quietly skipped.** Four of the phase's
scenarios are the approved screen's own and cannot be held from an API: `DSH-S09` (a viewport 1280
pixels wide and one 390), `DSH-S10` (a figure rendered with its symbol, separators, two decimals and
a tabular figure), `DSH-S11` (a state carrying text as well as colour) and `DSH-S18` (the chart's
legend, its axis unit and range, and the projection's pattern). They belong to slice 8.6, the
Dashboard UI, and no test here names them. Four more are held here *and* there, because each has an
answer half and a sentence half: `DSH-S12` (a Viewer and a member read the same seven panels, each
scoped to the accounts they may read — "no control that changes anything" is the screen's),
`S20` (the panel answers with no bills and no placeholder, where the words "nothing is due" are the
screen's), `S21` (the rows are ordered and the uncategorized money is its own row, where the colours
are the screen's) and `S26` (the third panel's is the only shortfall on the wire, where what the
drawing shows is the screen's).

**Every household here is arranged into the schema and read over real HTTP.** The account rows, the
category rows and the bills are written through the areas' own acts or their own row writers
(`tests/support/accounts`), the sync is one this application really ran against the fake bank of
`003` section 4, and the seven routes are read with `tests/support/dashboard`. Nothing is doubled: a
figure a panel answers with is the figure the area that owns it computed.
"""

from __future__ import annotations

import asyncio
import json
from datetime import date

import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.accounts import Visibility
from spendle.bills.domain.detection import Cadence
from spendle.dashboard.domain.panels import PanelName
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_support
from tests.support import api, bills, categories, dashboard, forecast, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

GROCERIES = "Groceries"
DINING = "Dining"
SALARY = "Salary"
HOUSING = "Housing"
TRANSPORTATION = "Transportation"
CHECKING = "Everyday Checking"
RAINY_DAY = "Rainy Day"
BROADBAND = "Broadband"
RENT = "RENT - Northfield Property"
NOVEMBER = "2026-11"
OCTOBER = "2026-10"
#: `DSH-R13`: the two incomes `DSH-S14` compares — 500.00 in November against 400.00 in October.
NOVEMBER_INCOME = "500.00"
OCTOBER_INCOME = "400.00"
#: `DSH-S21`: the month taken apart — 300.00 of groceries, 120.00 of dining, 40.00 with no category.
GROCERIES_IN_NOVEMBER = "-300.00"
DINING_IN_NOVEMBER = "-120.00"
UNCATEGORIZED_IN_NOVEMBER = "-40.00"
#: `DSH-S19`: one bill inside `BIL-R33`'s thirty days and one well outside them.
THE_BILL_DUE = "2026-11-18"
THE_BILL_AMOUNT = "-64.50"
THE_BILL_DUE_LATER = "2026-12-30"
#: `DSH-S16`, `S25`: the four Fridays a fortnightly schedule is read from and the dates its period
#: in progress is measured between.
THE_PAY_DAYS = [date(2026, 10, 2), date(2026, 10, 16), date(2026, 10, 30), date(2026, 11, 13)]
THE_PERIOD = ("2026-11-13", "2026-11-26")
THE_NEXT_PAY_DAY = "2026-11-27"
#: `FCT-R15`, `R16`: the three complete months behind the horizon, averaging -720.00 — which
#: November's own 16 remaining days scale to 384.00, the figure `DSH-S16` works from.
THE_THREE_MONTHS = (-72600, -72000, -71400)
THE_MONTHS_ARE = (date(2026, 8, 12), date(2026, 9, 12), date(2026, 10, 12))
#: `DSH-S16`: the balance the period opens at, and the two bills that fall inside it.
THE_BALANCE_IT_OPENS_AT = 31040
THE_BILLS_IN_THE_PERIOD = ((date(2026, 11, 19), -6450), (date(2026, 11, 22), -1800))
#: `FCT-R32`: one pay of the household's, which is what a schedule is read from.
THE_PAY = "2800.00"
#: `FCT-R01`: the four months a forecast read at this clock covers, and the six behind the chart.
THE_HORIZON = ["2026-11", "2026-12", "2027-01", "2027-02"]
THE_HISTORY_MONTHS = ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10"]


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The phase's own fixed clock (`DSH-S01`): the evening of 15 November 2026 in the household's
    zone."""
    return FixedClock(forecast.NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application the panels are read from, over a database the migrations made.

    `SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1"` is on for the one test that syncs for real, so the sync it
    measures is one this application really wrote (`SYN-R07`, `SYN-R03`'s test-only setting).
    """
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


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


@pytest.fixture(autouse=True)
def the_household_is_set_up(app: ASGIApp) -> None:
    """The real setup's household, so the fourteen categories of `CAT-R03` are the spec's own."""
    asyncio.run(_set_the_instance_up(app))


async def _set_the_instance_up(app: ASGIApp) -> None:
    """One browser sets the instance up, and signs out again (`IDN-R01`, `IDN-R38`)."""
    async with api.signed_in(app):
        return


async def an_account(
    database: TestDatabase,
    household: Viewer,
    *,
    name: str = CHECKING,
    visibility: Visibility = Visibility.SHARED,
    opening_balance_minor: int = 0,
) -> str:
    """An account of the household, written straight to the schema (`ACC-R05`, `ACC-R11`).

    Written rather than requested for the reason `tests/support/accounts` writes rows at all: what
    these panels are read against is a household's *history* — a balance with rows already in it —
    and a member's own request would set an opening balance before the rows existed (`ACC-R15`).
    """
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
    for row in await categories.category_rows(database):
        if row["name"] == name:
            return str(row["id"])
    raise AssertionError(f"the household holds no category named {name}")


async def a_row(
    database: TestDatabase,
    account_id: str,
    *,
    amount_minor: int,
    category_id: str | None,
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
    amount: str = THE_PAY,
) -> str:
    """`FCT-R32`: one salary row, which is what a pay schedule is read from."""
    return await accounts_support.add_transaction(
        database,
        account_id=account_id,
        amount_minor=int(amount.replace(".", "")),
        description="NORTHFIELD PAYROLL",
        posted_date=posted_date,
        category_id=category_id,
    )


async def the_three_months(database: TestDatabase, account_id: str, *, category_id: str) -> None:
    """`FCT-R15`: the three complete months behind the horizon, averaging -720.00.

    One category, so what November projects is that average scaled to the days it has left: 384.00,
    which is the figure `DSH-S16` works from.
    """
    for amount_minor, posted_date in zip(THE_THREE_MONTHS, THE_MONTHS_ARE, strict=True):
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
    """A monthly bill a member adds, which is how a bill exists at all (`BIL-R13`).

    The bills area's own act over that area's own database, so the panels read a bill this
    application really wrote and its dates are `BIL-R16`'s own twelve.
    """
    async with bills.acts_on(database, now=forecast.NOW) as acts:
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


async def the_household_of_the_period(database: TestDatabase) -> tuple[Viewer, str]:
    """`DSH-S16`, `S25`: `FCT-S29`'s household, against the balance the scenario names.

    Four pays a fortnight apart with the last on Friday 2026-11-13, three complete months of one
    category averaging -720.00, and an account holding **310.40** on the day the clock stands at —
    which is the balance `DSH-S16` says the period in progress opens at. The opening is that figure
    with the rows already in it taken back out (`ACC-R15`): 310.40 less the 11,200.00 of pays and
    less the 2,160.00 the three months spent, so the account's balance *at the reference date* is
    the scenario's own figure and nothing else.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    salary = await the_category(database, SALARY)
    housing = await the_category(database, HOUSING)
    rows_before_today = sum(int(THE_PAY.replace(".", "")) for _ in THE_PAY_DAYS) + sum(
        THE_THREE_MONTHS
    )
    checking = await an_account(
        database, sam, opening_balance_minor=THE_BALANCE_IT_OPENS_AT - rows_before_today
    )
    for posted_date in THE_PAY_DAYS:
        await a_pay(database, checking, category_id=salary, posted_date=posted_date)
    await the_three_months(database, checking, category_id=groceries)
    for due, amount_minor in THE_BILLS_IN_THE_PERIOD:
        await a_bill(
            database,
            viewer=sam,
            description=RENT if amount_minor == -6450 else BROADBAND,
            amount_minor=amount_minor,
            next_due_date=due,
            category_id=housing,
            account_id=checking,
        )
    return sam, checking


# ----------------------------------------------------------------------------------------------
# `DSH-S14`, `DSH-S15`: the two tiles whose figures are more than one area's answer.
# ----------------------------------------------------------------------------------------------


@pytest.mark.anyio
async def test_DSH_S14_the_monthly_income_panel_shows_its_change_from_the_month_before(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S14`, `DSH-R13`: 500.00 against October's 400.00 is +100.00 and +25 per cent.

    The comparison is the panel's own answer rather than the screen's arithmetic over two reads,
    and that is `DSH-R13`'s reading: a month's income totals carry no count, so without a fact
    saying the month before *held* rows a reader cannot tell a month that really came to nothing
    from a month nothing happened in (`SPD-R25`) — and `DSH-R13` says a month with none to compare
    with shows no comparison rather than a nought.
    """
    sam = await the_viewer(database)
    salary = await the_category(database, SALARY)
    checking = await an_account(database, sam)
    await a_row(
        database, checking, amount_minor=40000, category_id=salary, posted_date=date(2026, 10, 9)
    )
    await a_row(
        database, checking, amount_minor=50000, category_id=salary, posted_date=date(2026, 11, 5)
    )

    async with api.joined(app, login_name="sam") as (client, _token):
        answered = await dashboard.read_panel(client, PanelName.INCOME, month=NOVEMBER)
        assert answered.status_code == 200, answered.text
        panel = answered.json()

    assert panel["figures"]["income_minor"] == 50000, "the month's own income"
    assert panel["comparison"] == {
        "month": OCTOBER,
        "income_minor": 40000,
        "change_minor": 10000,
        "in_tenths_of_a_percent": 250,
    }, "the change from the month before, as a signed amount and a percentage"


@pytest.mark.anyio
async def test_DSH_S15_the_forecasted_spend_panel_totals_its_three_kinds_and_carries_the_basis(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S15`, `DSH-R14`: -80.00 spent, -15.99 committed and -40.00 projected is -135.99.

    The panel's figure is the month's total spending, which `DSH-R14` defines as actual plus
    committed plus projected, and the three cross separately so nothing is added together
    silently (`SPD-R22`): what is held here is that each is the forecast endpoint's own figure for
    that month, that the three come to the month's total, and that the answer the panel names
    carries `FCT-R28`'s basis statement for the same figures.

    The scenario's own figures are 8,000, 1,599 and 2,140; the projection is modelled from three
    whole months and scaled to the days November has left (16 of 30), so 2,140 minor units is not a
    figure the model can return — 2,140 of 16/30 is 4,012.5. The household here is the same shape
    with figures the model really produces: three months averaging -75.00 project 40.00 over the
    days that remain, and the scenario's *meaning* — the three kinds, their sum, and the statement
    beside them — is what is held.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    housing = await the_category(database, HOUSING)
    checking = await an_account(database, sam)
    await a_row(
        database, checking, amount_minor=-8000, category_id=groceries, posted_date=date(2026, 11, 5)
    )
    for amount_minor, posted_date in zip((-7600, -7500, -7400), THE_MONTHS_ARE, strict=True):
        await a_row(
            database,
            checking,
            amount_minor=amount_minor,
            category_id=groceries,
            posted_date=posted_date,
        )
    await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-1599,
        next_due_date=date(2026, 11, 20),
        category_id=housing,
        account_id=checking,
    )

    async with api.joined(app, login_name="sam") as (client, _token):
        answered = await dashboard.read_panel(client, PanelName.SPEND, month=NOVEMBER)
        assert answered.status_code == 200, answered.text
        forecast_answer = await forecast.read_forecast(client)
        assert forecast_answer.status_code == 200, forecast_answer.text
        panel, whole = answered.json(), forecast_answer.json()

    figures = dashboard.the_figures(panel)
    assert panel["kind"] == "ACTUAL_COMMITTED_PROJECTED", "the three kinds are named, not summed"
    assert figures["spending_actual_minor"] == -8000
    assert figures["spending_committed_minor"] == -1599
    assert figures["spending_projected_minor"] == -4000
    assert (
        figures["spending_actual_minor"]
        + figures["spending_committed_minor"]
        + figures["spending_projected_minor"]
        == -13599
    ), "the month's total spending, as the three kinds summed (`DSH-R14`)"

    period = next(one for one in whole["periods"] if one["month"] == NOVEMBER)
    assert (figures["spending_actual_minor"], figures["spending_committed_minor"]) == (
        next(one["amount_minor"] for one in period["spending"] if one["kind"] == "ACTUAL"),
        next(one["amount_minor"] for one in period["spending"] if one["kind"] == "COMMITTED"),
    ), "each kind is the forecast endpoint's own figure, not a second reading of it (`DSH-R04`)"

    basis = whole["basis"]
    assert basis["bills_counted"] == 1
    assert basis["committed_total_minor"] == figures["spending_committed_minor"]
    assert basis["projected_total_minor"] == -7500, "the month's own average, as `FCT-R28` names it"
    assert "1 bill" in basis["statement"]
    assert "-$15.99" in basis["statement"], basis["statement"]


@pytest.mark.anyio
async def test_DSH_S14_the_monthly_income_panel_with_nothing_to_compare_shows_nothing(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S14`, `DSH-R13`: a household whose October is empty shows +500.00 and no comparison.

    Nothing about the *figure* changes: the month is the month. What is absent is the comparison,
    because the month before held no rows at all (`CAT-R29`'s count), and an absent comparison is
    not a comparison of nought (`SPD-R25`).
    """
    sam = await the_viewer(database)
    salary = await the_category(database, SALARY)
    checking = await an_account(database, sam)
    await a_row(
        database, checking, amount_minor=50000, category_id=salary, posted_date=date(2026, 11, 5)
    )

    async with api.joined(app, login_name="sam") as (client, _token):
        answered = await dashboard.read_panel(client, PanelName.INCOME, month=NOVEMBER)
        assert answered.status_code == 200, answered.text
        panel = answered.json()

    assert panel["figures"]["income_minor"] == 50000
    assert panel["comparison"] is None, "no October data is no comparison, not a change of nought"


@pytest.mark.anyio
async def test_DSH_S31_the_monthly_income_panel_names_money_in_with_no_category(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S31`, `DSH-R13`, `CAT-R33`: +500.00 came in with no category; the income is unchanged.

    The household was paid 300.00 into Salary and received 500.00 that no category holds. The income
    figure is the Salary money alone (`CAT-R31`); the 500.00 is answered beside it so the screen can
    say it came in, because it is in no income figure (`SPD-R25`). The 40.00 spent with no category
    stays on the spending side and is not taken off the 500.00.
    """
    sam = await the_viewer(database)
    salary = await the_category(database, SALARY)
    checking = await an_account(database, sam)
    await a_row(
        database, checking, amount_minor=30000, category_id=salary, posted_date=date(2026, 11, 5)
    )
    await a_row(
        database, checking, amount_minor=50000, category_id=None, posted_date=date(2026, 11, 6)
    )
    await a_row(
        database, checking, amount_minor=-4000, category_id=None, posted_date=date(2026, 11, 7)
    )

    async with api.joined(app, login_name="sam") as (client, _token):
        answered = await dashboard.read_panel(client, PanelName.INCOME, month=NOVEMBER)
        assert answered.status_code == 200, answered.text
        panel = answered.json()

    figures = dashboard.the_figures(panel)
    assert figures["income_minor"] == 30000, "the income figure is the categorised income alone"
    assert figures["uncategorized_income_minor"] == 50000, "money in with no category is not named"


# ----------------------------------------------------------------------------------------------
# `DSH-S16`, `S25`, `S28`: the pay period in progress, its low point and what a household with no
# schedule is still told.
# ----------------------------------------------------------------------------------------------


@pytest.mark.anyio
async def test_DSH_S16_the_cash_flow_panel_shows_the_periods_low_point_of_the_household(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S16`, `DSH-R24`: the low point is **-60.10 on 2026-11-26**, and it is a shortfall.

    The household is `FCT-S29`'s, and its account holds 310.40 on the day the clock stands at. The
    month's remaining variable spending is 384.00 over the sixteen days that remain — 24.00 a day —
    two bills of 64.50 and 18.00 fall due inside the period, and the twelve days the period itself
    covers carry 288.00 of that spread: 310.40 less 288.00 less 82.50 is -60.10, reached on the
    period's own last day, the day before the pay of the 27th. The figure is the forecast's own
    (`FCT-R35`), and the panel's job is to carry it with its date and its sign (`SPD-R03`,
    `DSH-R10`).
    """
    _sam, checking = await the_household_of_the_period(database)

    async with api.joined(app, login_name="sam") as (client, _token):
        answered = await dashboard.read_panel(client, PanelName.CASH_FLOW)
        assert answered.status_code == 200, answered.text
        panel = answered.json()

    figures = dashboard.the_figures(panel)
    assert panel["kind"] == "PROJECTION", "a running balance nobody has lived yet"
    assert panel["month"] is None, "the period in progress is about now, whatever month is shown"
    assert figures["account_id"] == checking
    assert figures["balance_it_starts_from_minor"] == THE_BALANCE_IT_OPENS_AT == 31040
    assert figures["low_point_minor"] == -6010, "the scenario's own low point"
    assert figures["low_point_on"] == "2026-11-26", "the period's last day, before the next pay"
    assert figures["is_shortfall"] is True, "below nought is a shortfall, and it is a fact here"


@pytest.mark.anyio
async def test_DSH_S25_the_cash_flow_panel_names_its_period_its_next_pay_day_and_its_account(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S25`, `DSH-R25`: 13 to 26 November, the next pay on the 27th, and the account it draws.

    `DSH-R25` is a rule about a figure never being shown without saying what it is over: the four
    parts of the period, the next income date the schedule names (`FCT-R32`) and the account whose
    running balance it walks (`FCT-R34`) all travel with the figure. A household paid every second
    Friday is the household whose periods cross a month boundary by construction (`FCT-S30`), which
    is why the period runs 13 to 26 November rather than the calendar month the screen is showing.
    """
    _sam, checking = await the_household_of_the_period(database)

    async with api.joined(app, login_name="sam") as (client, _token):
        answered = await dashboard.read_panel(client, PanelName.CASH_FLOW)
        assert answered.status_code == 200, answered.text
        panel = answered.json()

    figures = dashboard.the_figures(panel)
    assert (figures["period_first_day"], figures["period_last_day"]) == THE_PERIOD
    assert figures["next_pay_day"] == THE_NEXT_PAY_DAY
    assert figures["account_id"] == checking
    assert figures["account_name"] == CHECKING, "the account is named, not only identified"
    assert panel["kind"] == "PROJECTION"


@pytest.mark.anyio
async def test_DSH_S28_a_household_with_no_regular_income_is_told_so_and_shown_what_is_known(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S28`, `DSH-R28`: no pay schedule, no invented period — and the balance and bill remain.

    The household's history holds no regular income, so `FCT-R32` reads no schedule and `DSH-R28`
    forbids inventing one or falling back on the calendar month. What the panel *does* know crosses
    all the same: the account the answer fell back on, its balance, and the bills committed before
    the next thirty days are out — which the bills panel answers with its own row.
    """
    sam = await the_viewer(database)
    housing = await the_category(database, HOUSING)
    checking = await an_account(database, sam, opening_balance_minor=20000)
    await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-2500,
        next_due_date=date(2026, 11, 20),
        category_id=housing,
        account_id=checking,
    )

    async with api.joined(app, login_name="sam") as (client, _token):
        answered = await dashboard.read_panel(client, PanelName.CASH_FLOW)
        assert answered.status_code == 200, answered.text
        due = await dashboard.read_panel(client, PanelName.BILLS)
        assert due.status_code == 200, due.text

    figures = dashboard.the_figures(answered.json())
    assert figures["has_a_pay_schedule"] is False
    assert (figures["period_first_day"], figures["period_last_day"]) == (None, None)
    assert figures["low_point_minor"] is None
    assert figures["low_point_on"] is None, "nothing projected is nothing to fall short of"
    assert figures["is_shortfall"] is False, "nothing is short when nothing is projected"
    assert figures["account_id"] == checking, "the account whose balance it does know"
    assert figures["balance_it_starts_from_minor"] == 20000

    bills = dashboard.the_figures(due.json())["bills"]
    assert [(one["due_date"], one["amount_minor"]) for one in bills] == [("2026-11-20", -2500)]


# ----------------------------------------------------------------------------------------------
# `DSH-S17`, `S19`, `S20`, `S21`: the chart's window, the next thirty days, and the month taken
# apart.
# ----------------------------------------------------------------------------------------------


@pytest.mark.anyio
async def test_DSH_S17_the_chart_holds_six_actual_months_and_the_forecast_months(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S17`, `DSH-R16`: May to October as actual spending, November to February as forecast.

    The two halves are different shapes on purpose: the six history months are the categories
    area's own month (`CAT-R34`, two sides and a net), and the four forecast months are the
    forecast's own (`FCT-R26`, five figures with the kind of each). A month is never in both halves,
    which is what the window `DSH-R16` names is for.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam)
    for index in range(len(THE_HISTORY_MONTHS) + 1):
        month = [*THE_HISTORY_MONTHS, NOVEMBER][index]
        year, number = (int(part) for part in month.split("-"))
        await a_row(
            database,
            checking,
            amount_minor=-10000 - index,
            category_id=groceries,
            posted_date=date(year, number, 12),
        )

    async with api.joined(app, login_name="sam") as (client, _token):
        answered = await dashboard.read_panel(client, PanelName.CHART, month=NOVEMBER)
        assert answered.status_code == 200, answered.text
        panel = answered.json()

    figures = dashboard.the_figures(panel)
    assert panel["month"] == NOVEMBER, "the chart is drawn for the month the screen shows"
    assert [one["month"] for one in figures["history"]] == THE_HISTORY_MONTHS
    assert [one["month"] for one in figures["forecast"]] == THE_HORIZON
    assert all(
        set(one)
        == {
            "month",
            "counted",
            "spending_minor",
            "income_minor",
            "net_minor",
            "uncategorized_income_minor",
        }
        for one in figures["history"]
    ), "a history month is `CAT-R34`'s own answer, actual figures and nothing projected"
    assert all(
        set(one)
        == {
            "month",
            "income_actual_minor",
            "income_projected_minor",
            "spending_actual_minor",
            "spending_committed_minor",
            "spending_projected_minor",
            "has_enough_history_to_project_from",
        }
        for one in figures["forecast"]
    ), "a forecast month is `FCT-R26`'s own answer, five figures each with its kind"
    assert figures["history"][-1]["spending_minor"] < 0, "the months behind it really spent"
    assert figures["history"][0]["month"] == "2026-05", "six months, oldest first"


@pytest.mark.anyio
async def test_DSH_S19_the_bills_panel_holds_only_what_is_due_in_the_next_thirty_days(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S19`, `DSH-R19`: a bill in three days is held, one in forty-five is not.

    `BIL-R33` covers the next thirty days ordered by date and names, for each entry, the bill, its
    amount, its date, its state and its account — and this panel is that list and nothing else. The
    count the panel shows is the answer's own: the window is the whole of it, so nothing is hidden
    behind the figure.
    """
    sam = await the_viewer(database)
    housing = await the_category(database, HOUSING)
    checking = await an_account(database, sam)
    soon = await a_bill(
        database,
        viewer=sam,
        description=RENT,
        amount_minor=-6450,
        next_due_date=date(2026, 11, 18),
        category_id=housing,
        account_id=checking,
    )
    later = await a_bill(
        database,
        viewer=sam,
        description=BROADBAND,
        amount_minor=-3200,
        next_due_date=date(2026, 12, 30),
        category_id=housing,
        account_id=checking,
    )

    async with api.joined(app, login_name="sam") as (client, _token):
        answered = await dashboard.read_panel(client, PanelName.BILLS)
        assert answered.status_code == 200, answered.text
        panel = answered.json()

    bills = dashboard.the_figures(panel)["bills"]
    assert len(bills) == 1, "the count the panel shows is the answer's own list"
    held = bills[0]
    assert (held["bill_id"], held["due_date"], held["amount_minor"]) == (
        soon,
        "2026-11-18",
        -6450,
    )
    assert held["state"], "the state crosses as its own word"
    assert held["state_text"], "and with the word a member reads"
    assert held["account_id"] == checking, "the account it leaves"
    assert all(one["bill_id"] != later for one in bills), "forty-five days out is not in the window"
    assert panel["month"] is None, "the next thirty days are counted from the clock, not a month"


@pytest.mark.anyio
async def test_DSH_S20_the_bills_panel_with_nothing_due_answers_with_nothing_at_all(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S20`, `DSH-R19`: nothing due is no rows, no placeholder and no invented nought.

    `DSH-R19`'s last sentence is that the panel says so rather than showing an empty box — the
    sentence is the screen's, and what the API can hold is the half under it: with nothing inside
    `BIL-R33`'s window the answer is an empty list, so a screen has nothing it could draw as a bill.
    """
    sam = await the_viewer(database)
    housing = await the_category(database, HOUSING)
    checking = await an_account(database, sam)
    await a_bill(
        database,
        viewer=sam,
        description=BROADBAND,
        amount_minor=-3200,
        next_due_date=date(2026, 12, 30),
        category_id=housing,
        account_id=checking,
    )

    async with api.joined(app, login_name="sam") as (client, _token):
        answered = await dashboard.read_panel(client, PanelName.BILLS)
        assert answered.status_code == 200, answered.text
        panel = answered.json()

    assert dashboard.the_figures(panel)["bills"] == []
    assert panel["freshness"]["has_never_succeeded"] is True, "and nothing is stale about a date"
    assert panel["stale"] is None, "a bill's own dates cannot age (`DSH-R22`)"


@pytest.mark.anyio
async def test_DSH_S21_the_categories_panel_orders_its_rows_and_keeps_uncategorized_its_own(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S21`, `DSH-R20`: 300.00 of groceries, then 120.00 of dining, then 40.00 with none.

    Largest first is the categories area's own order (`CAT-R29`), and the uncategorized money is
    reported separately rather than folded into a category (`CAT-R33`), which is why it is a figure
    of its own here and not a row among the categories: a reader can see that the month's
    categorisation is incomplete without being told it inside a category's amount.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    dining = await the_category(database, DINING)
    checking = await an_account(database, sam)
    for amount_minor, category_id in ((-30000, groceries), (-12000, dining)):
        await a_row(
            database,
            checking,
            amount_minor=amount_minor,
            category_id=category_id,
            posted_date=date(2026, 11, 6),
        )
    await a_row(
        database,
        checking,
        amount_minor=-4000,
        category_id=None,
        posted_date=date(2026, 11, 7),
        description="A CARD PAYMENT",
    )

    async with api.joined(app, login_name="sam") as (client, _token):
        answered = await dashboard.read_panel(client, PanelName.CATEGORIES, month=NOVEMBER)
        assert answered.status_code == 200, answered.text
        panel = answered.json()

    figures = dashboard.the_figures(panel)
    assert [
        (one["name"], one["amount_minor"]) for one in figures["spending"] if one["amount_minor"]
    ] == [("Groceries", -30000), ("Dining", -12000)], "largest first, and only what was spent"
    assert figures["uncategorized_minor"] == -4000, "the money no category holds, its own row"
    assert figures["counted"] == 3, "three rows, however they are arranged"


# ----------------------------------------------------------------------------------------------
# `DSH-S27`, `S26`, `S12`: the running balance's own days, the one shortfall on the wire, and what
# a Viewer is told.
# ----------------------------------------------------------------------------------------------


@pytest.mark.anyio
async def test_DSH_S27_the_balance_panel_draws_the_forecasts_own_days_and_takes_no_month(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S27`, `DSH-R27`: one line over the horizon, every point the day the forecast returned.

    `DSH-R27` makes the balance a panel of its own with its own axis, because a balance is not a
    magnitude of spending — and *which* days it draws is `FCT-R34`'s own answer, so nothing here is
    recomputed: the panel's days are held equal to the line the forecast endpoint answered for the
    same account. The panel takes no month at all, which is the API's half of the scenario's second
    sentence: a projection begins today whatever month the screen shows, and the sentence saying so
    is the screen's (`DSH-R27`, slice 8.6).
    """
    _sam, checking = await the_household_of_the_period(database)

    async with api.joined(app, login_name="sam") as (client, _token):
        answered = await dashboard.read_panel(client, PanelName.BALANCE)
        assert answered.status_code == 200, answered.text
        whole = await forecast.read_forecast(client)
        assert whole.status_code == 200, whole.text
        panel, answer = answered.json(), whole.json()

    figures = dashboard.the_figures(panel)
    assert panel["month"] is None, "a line over the horizon is about now, not about a month"
    assert figures["account_id"] == checking
    assert figures["starts_on"] == "2026-11-15", "the projection begins on the day it is read"
    assert figures["ends_on"] == "2027-02-28", "and covers the horizon's own last day"
    line = next(one for one in answer["cash_flow"]["accounts"] if one["account_id"] == checking)
    assert figures["days"] == line["days"], "every point is the day the forecast returned"
    assert len(figures["days"]) > 1, "a line of days, not one point"
    assert figures["days"][0]["on"] == figures["starts_on"]
    assert figures["has_a_pay_schedule"] is True


@pytest.mark.anyio
async def test_only_the_cash_flow_panel_carries_a_shortfall_of_the_seven(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-R26`, `DSH-S26`: one surplus or shortfall on the wire, and it is the third panel's.

    `DSH-R26` replaced the old *Potential Savings* panel so the screen could never show two figures
    that disagree about whether the household is short, and this is that rule held where an API can
    hold it: of the seven answers, the third panel's is the only one carrying a low point, a date it
    falls on or a shortfall. The scenario's other half — that nothing else *shows* a calendar
    month's net beside it — is about the drawing and is held by the screen's own test in slice 8.6.
    """
    _sam, _checking = await the_household_of_the_period(database)

    async with api.joined(app, login_name="sam") as (client, _token):
        panels = await dashboard.read_every_panel(client)

    short = panels[PanelName.CASH_FLOW]
    assert dashboard.the_figures(short)["is_shortfall"] is True, "this household is short"
    written = json.dumps(short)
    assert "low_point" in written, "the third panel's own figure"
    assert "shortfall" in written, "and its own word"

    for name, panel in panels.items():
        if name is PanelName.CASH_FLOW:
            continue
        said = json.dumps(panel)
        assert "shortfall" not in said, f"the {name.value} panel carries a shortfall of its own"
        assert "low_point" not in said, f"the {name.value} panel carries a low point of its own"


@pytest.mark.anyio
async def test_DSH_S12_a_viewer_and_a_member_read_the_same_seven_panels_each_scoped(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S12`, `DSH-R11`: both read all seven, and each sees only the accounts they may read.

    `DSH-R11` gives every member the seven panels, and `ACC-R12` is what each *shows*: the member
    who owns a private account has its spending in their figures and the Viewer — who may not read
    it — has a smaller month without it, from the same route, with nothing saying anything is
    missing. The scenario's other half, that a Viewer sees no control that changes anything, is the
    screen's; that a Viewer's read changes nothing is `IDN-R12`'s, held where the routes are
    (`tests/unit`'s structural check) and by every one of these seven being a `GET`.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    shared = await an_account(database, sam)
    secret = await an_account(database, sam, name=RAINY_DAY, visibility=Visibility.PRIVATE)
    for account_id, amount_minor in ((shared, -8000), (secret, -12345)):
        await a_row(
            database,
            account_id,
            amount_minor=amount_minor,
            category_id=groceries,
            posted_date=date(2026, 11, 5),
        )
    await identity.add_member(
        database, login_name="robin", created_at=forecast.NOW, role=Role.VIEWER
    )

    async with api.joined(app, login_name="sam") as (client, _token):
        as_the_owner = await dashboard.read_every_panel(client, month=NOVEMBER)
    async with api.joined(app, login_name="robin") as (client, _token):
        as_the_viewer = await dashboard.read_every_panel(client, month=NOVEMBER)

    assert set(as_the_owner) == set(as_the_viewer) == set(PanelName), "the same seven panels"
    assert dashboard.the_figures(as_the_owner[PanelName.INCOME])["spending_minor"] == -20345
    assert dashboard.the_figures(as_the_viewer[PanelName.INCOME])["spending_minor"] == -8000
    assert secret not in json.dumps(as_the_viewer), "and nothing of it, anywhere"
    assert RAINY_DAY not in json.dumps(as_the_viewer)


# ----------------------------------------------------------------------------------------------
# `DSH-R12`: the third reason a panel can be incomplete — a source that stopped reporting an
# account.
# ----------------------------------------------------------------------------------------------


@pytest.mark.anyio
async def test_a_source_that_stopped_reporting_makes_the_synced_panels_say_so_in_the_viewers_scope(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`DSH-R12`, `SYN-R45`: the reason 8.2 left unbuilt, decided in the viewer's own scope.

    The household maps two reported accounts — one shared and one private to sam — syncs
    successfully, and then the bank answers with *no* accounts at all: `SYN-R45` marks an account
    the source stopped naming once a later answer that worked left it out, so both are marked. The
    six panels that rest on synced data say their figures are incomplete and carry the facts the
    sentence needs — which account, and the instant the source last named it — while the bills panel
    draws the household's own dates and says nothing. A member who may not read the private account
    is told the same reason for the account they *can* read and nothing whatever about the other:
    not an id, a name, an instant or a count.
    """
    sam = await the_viewer(database)
    with FakeBank(
        account_set=sync.an_account_set_of(
            sync.a_reported_account("checking-1", CHECKING, "USD"),
            sync.a_reported_account("savings-1", RAINY_DAY, "USD"),
        )
    ) as bank:
        async with api.joined(app, login_name="sam") as (owner, token):
            connection_id = await sync.a_claimed_connection(
                owner, token=token, bank=bank, name="Northfield Bank"
            )
            validated = await sync.validate_connection(owner, connection_id, token=token)
            assert validated.status_code == 200, validated.text
            reported = (await sync.read_reported_accounts(owner, connection_id, token=token)).json()
            assert sorted(one["source_account_id"] for one in reported["accounts"]) == [
                "checking-1",
                "savings-1",
            ], "both accounts the bank reports, in whatever order the read answers"
            by_source = {one["source_account_id"]: one for one in reported["accounts"]}
            mapped = await sync.map_reported_account(
                owner,
                connection_id,
                str(by_source["checking-1"]["id"]),
                token=token,
                name=CHECKING,
            )
            assert mapped.status_code == 200, mapped.text
            secret = await sync.map_reported_account(
                owner,
                connection_id,
                str(by_source["savings-1"]["id"]),
                token=token,
                name=RAINY_DAY,
                visibility="PRIVATE",
                owner_member_id=sam.member_id,
            )
            assert secret.status_code == 200, secret.text
            shared = str(mapped.json()["reported_account"]["spendle_account_id"])
            hidden = str(secret.json()["reported_account"]["spendle_account_id"])

            bank.account_set = sync.an_account_set_of()
            again = await sync.sync_an_hour_later(owner, connection_id, clock=clock, token=token)
            assert again.status_code == 200, again.text
            assert again.json()["run"]["outcome"] == "SUCCEEDED", again.text

    await identity.add_member(
        database, login_name="robin", created_at=forecast.NOW, role=Role.VIEWER
    )
    async with api.joined(app, login_name="sam") as (owner, _token):
        as_the_owner = await dashboard.read_every_panel(owner)
    async with api.joined(app, login_name="robin") as (viewer, _token):
        as_the_viewer = await dashboard.read_every_panel(viewer)

    # `DSH-R12`: the reason a source stopped reporting is one of two this household has — the four
    # panels that show a projection also have fewer than the three complete months `FCT-R15` models
    # from, and say both; the bills panel draws the household's own dates and says neither.
    projecting = (PanelName.SPEND, PanelName.CASH_FLOW, PanelName.BALANCE, PanelName.CHART)
    for name, panel in as_the_owner.items():
        reasons = ["A_SOURCE_STOPPED_REPORTING"] if name is not PanelName.BILLS else []
        if name in projecting:
            reasons.append("TOO_LITTLE_HISTORY")
        assert panel["partial"] == reasons, name
        assert len(panel["stopped_reporting"]) == (0 if name is PanelName.BILLS else 2), name
    stopped = as_the_owner[PanelName.CHART]["stopped_reporting"]
    assert {one["account_id"] for one in stopped} == {shared, hidden}
    assert all(one["last_reported_at"] for one in stopped), "the instant the source last named it"

    assert as_the_viewer[PanelName.CHART]["partial"] == [
        "A_SOURCE_STOPPED_REPORTING",
        "TOO_LITTLE_HISTORY",
    ]
    assert [one["account_id"] for one in as_the_viewer[PanelName.CHART]["stopped_reporting"]] == [
        shared
    ], "the account robin may read, and only that one"
    assert hidden not in json.dumps(as_the_viewer)
    assert RAINY_DAY not in json.dumps(as_the_viewer)
