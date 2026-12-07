"""The month control and a past month over real HTTP — slice 8.3's half of `DSH-S01` to `S03`.

`DSH-R01` makes the dashboard open on the month the *household* is in, `DSH-R02` makes the control
offer that month and the twelve before it and nothing later, and `DSH-R02` with `SPD-R22` makes a
past month show its own actual figures rather than a projection into a month already lived. The
default itself the routes took in slice 8.2 — a request that names no month is answered about the
current one — so what is proven here is that the month is the zone's and not UTC's, the thirteen
chips the control offers, and the three tiles' actuals with the kind of figure each one is.

The kind is the API's half of `DSH-S03`'s "each labelled as an actual figure": the wrapper says
what kind of figure a tile carries (`ACTUAL`, `ACTUAL_COMMITTED_PROJECTED`, `PROJECTION`) and the
words on the tile — Income, Spend, Net, Forecasted Spend, Cash Flow — are the screen's own, as
every other word a screen says is (`SPD-R08`, and `stale` and `partial` for the same reason).
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.dashboard.domain.panels import PanelName
from tests.support import accounts, api, categories, dashboard, forecast, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

CHECKING = "Everyday Checking"
GROCERIES = "Groceries"
SALARY = "Salary"
NOVEMBER = "2026-11"
OCTOBER = "2026-10"
#: `DSH-R02`: the thirteen months the control offers a household in November 2026, oldest first.
THE_THIRTEEN = [
    "2025-11",
    "2025-12",
    "2026-01",
    "2026-02",
    "2026-03",
    "2026-04",
    "2026-05",
    "2026-06",
    "2026-07",
    "2026-08",
    "2026-09",
    "2026-10",
    "2026-11",
]
#: `FCT-R01`: the four months a forecast read at this clock covers, whatever month is shown.
THE_HORIZON = ["2026-11", "2026-12", "2027-01", "2027-02"]
#: `DSH-R16`: the six months of history the chart draws behind October.
THE_MONTHS_BEFORE_OCTOBER = ["2026-04", "2026-05", "2026-06", "2026-07", "2026-08", "2026-09"]
#: `DSH-S01`, `SPD-R06`: half past midnight on 1 December in UTC, which is still the evening of 30
#: November where the household is — so the month the screen opens on is the zone's, not UTC's.
JUST_PAST_MIDNIGHT_IN_DECEMBER = datetime(2026, 12, 1, 0, 30, tzinfo=UTC)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The phase's own fixed clock (`DSH-S01`): 15 November 2026 where the household is."""
    return FixedClock(forecast.NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application a test reads the month control and the panels from."""
    return api.app_on(database, clock=clock)


async def an_account(client: httpx.AsyncClient, *, token: str, name: str) -> str:
    """One account of the household's, made the way a member makes one (`ACC-R05`)."""
    made = await accounts.create_account(client, token=token, name=name)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def the_category(client: httpx.AsyncClient, name: str) -> str:
    """The id of one of the fourteen categories setup made (`CAT-R03`)."""
    held = (await categories.read_categories(client)).json()["categories"]
    return str(categories.of_name(held, name=name)["id"])


async def a_transaction(
    client: httpx.AsyncClient,
    *,
    token: str,
    account_id: str,
    amount: str,
    on: str,
    category: str,
    description: str,
) -> None:
    """One transaction in one category, written the way a member writes one (`ACC-R19`)."""
    written = await accounts.create_transaction(
        client,
        token=token,
        account_id=account_id,
        posted_date=on,
        amount=amount,
        description=description,
        category_id=await the_category(client, category),
    )
    assert written.status_code == 201, written.text


@pytest.mark.anyio
async def test_DSH_S01_the_dashboard_opens_on_the_month_the_household_is_in(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S01`, `DSH-R01`, `SPD-R06`: the household's own month, and not the instant's in UTC.

    The second half is the reading that matters: at half past midnight on 1 December in UTC the
    household of `America/New_York` is still in November, so the month shown is November and not
    December — a default read from the instant without the zone would put a dashboard three weeks
    early on a month nobody is in.
    """
    async with api.signed_in(app) as (reading, _token):
        control = await dashboard.read_the_month_control(reading)
        assert control.status_code == 200, control.text
        assert control.json()["selected"] == NOVEMBER

    december_utc = api.app_on(database, clock=FixedClock(JUST_PAST_MIDNIGHT_IN_DECEMBER))
    async with api.joined(december_utc) as (reading, _token):
        panels = await dashboard.read_every_panel(reading)

    assert panels[PanelName.INCOME]["month"] == NOVEMBER
    assert panels[PanelName.SPEND]["month"] == NOVEMBER
    assert panels[PanelName.CHART]["month"] == NOVEMBER
    assert panels[PanelName.CATEGORIES]["month"] == NOVEMBER


@pytest.mark.anyio
async def test_DSH_S02_the_control_offers_this_month_and_the_twelve_before_it(app: ASGIApp) -> None:
    """`DSH-S02`, `DSH-R02`: thirteen months, none later than this one, November 2025 the oldest.

    Reading the control for November 2026 answers November 2026 and the twelve months before it —
    November 2025 among them and December 2026 not — and a read that names November 2025 finds that
    month offered, as the oldest one, while the thirteen chips stay the current month's window
    rather than the shown month's.
    """
    async with api.signed_in(app) as (reading, _token):
        this_month = await dashboard.read_the_month_control(reading)
        assert this_month.status_code == 200, this_month.text

        oldest = await dashboard.read_the_month_control(reading, month="2025-11")
        assert oldest.status_code == 200, oldest.text

    control = this_month.json()
    assert control["selected"] == NOVEMBER
    assert control["current"] == NOVEMBER
    assert control["offered"] == THE_THIRTEEN
    assert "2026-12" not in control["offered"], "a month later than this one is offered"

    shown_as_oldest = oldest.json()
    assert shown_as_oldest["selected"] == "2025-11"
    assert shown_as_oldest["current"] == NOVEMBER
    assert shown_as_oldest["offered"] == THE_THIRTEEN, (
        "the thirteen chips are the current month's window, not the shown month's"
    )
    assert shown_as_oldest["offered"][0] == shown_as_oldest["selected"] == "2025-11"


@pytest.mark.anyio
async def test_DSH_S03_a_past_month_shows_its_actuals_as_income_spend_and_net(
    app: ASGIApp,
) -> None:
    """`DSH-S03`, `DSH-R02`, `SPD-R22`: October's own figures, each of them an actual.

    October is behind the horizon and behind the month the household is in, so the three tiles are
    that month's actuals — income +$4,200.00, spending -$3,180.00 and net +$1,020.00, the figures
    the approved `past-month.html` draws — and each carries the kind of figure it is, an actual, and
    never a projection into a month already lived. The third tile is the month's net rather than the
    period in progress the same panel answers for the current month, and the chart draws the
    forecast's own four months beside its history whatever month is selected (`DSH-R16`,
    `FCT-R01`).
    """
    async with api.signed_in(app) as (reading, token):
        checking = await an_account(reading, token=token, name=CHECKING)
        await a_transaction(
            reading,
            token=token,
            account_id=checking,
            amount="4200.00",
            on="2026-10-25",
            category=SALARY,
            description="ACME PAYROLL",
        )
        await a_transaction(
            reading,
            token=token,
            account_id=checking,
            amount="-3180.00",
            on="2026-10-08",
            category=GROCERIES,
            description="WHOLE FOODS",
        )
        income = await dashboard.read_panel(reading, PanelName.INCOME, month=OCTOBER)
        spend = await dashboard.read_panel(reading, PanelName.SPEND, month=OCTOBER)
        net = await dashboard.read_panel(reading, PanelName.CASH_FLOW, month=OCTOBER)
        chart = await dashboard.read_panel(reading, PanelName.CHART, month=OCTOBER)
        this_month = await dashboard.read_panel(reading, PanelName.CASH_FLOW)

    for answered in (income, spend, net, chart, this_month):
        assert answered.status_code == 200, answered.text

    assert dashboard.the_figures(income.json()) == {
        "month": OCTOBER,
        "counted": 2,
        "spending_minor": -318_000,
        "income_minor": 420_000,
        "net_minor": 102_000,
        "uncategorized_income_minor": 0,
    }
    for answered, panel in ((income, "income"), (spend, "spend"), (net, "cashflow")):
        body = answered.json()
        assert body["panel"] == panel
        assert body["month"] == OCTOBER, panel
        assert body["kind"] == "ACTUAL", panel
    assert dashboard.the_figures(spend.json())["spending_minor"] == -318_000
    assert dashboard.the_figures(net.json())["net_minor"] == 102_000

    # The same panel for the month the household is in is the period in progress, which is a
    # projection and is about no month at all (`DSH-R24`, `DSH-R27`).
    assert this_month.json()["kind"] == "PROJECTION"
    assert this_month.json()["month"] is None
    assert "has_a_pay_schedule" in dashboard.the_figures(this_month.json())

    # The chart is no tile and wears no kind, and its forecast half is still the horizon's months.
    chart_body = chart.json()
    assert chart_body["kind"] is None
    assert chart_body["month"] == OCTOBER
    assert [one["month"] for one in dashboard.the_figures(chart_body)["forecast"]] == THE_HORIZON
    assert [
        one["month"] for one in dashboard.the_figures(chart_body)["history"]
    ] == THE_MONTHS_BEFORE_OCTOBER
