"""The dashboard's budget, over twelve months and 20,000 rows — `DSH-S08`, `DSH-R07`, `SPD-R33`.

`DSH-R07` is the first requirement in this spec that is about *cost* rather than about a figure, and
it is the one a screen fails invisibly: every panel can be right and the screen still useless
because the household it is drawn for is the household that has used the application for a year.
So the scenario is measured at the size it names — twelve months of history and twenty thousand
transactions — on the first request of a process that has read nothing, and the seven routes are
asked for together the way a browser asks for them rather than one after another.
the way a browser asks for them rather than one after another.

What is measured is the whole screen's answer and not one panel's: `DSH-R07` is written about the
screen, and what proves the measurement is not a hollow one is asserted after it, in the same test:
the figures came back, over the twelve months the seed wrote, and the rows really are in the tables.
"""

from __future__ import annotations

import asyncio
import time

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.dashboard.domain.panels import PanelName
from tests.support import accounts, api, categories, dashboard, forecast, identity
from tests.support.dashboard import TWENTY_THOUSAND, seed_twelve_months_of_history
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

CHECKING = "Everyday Checking"
GROCERIES = "Groceries"
SALARY = "Salary"
#: `DSH-R07`: the budget, in seconds, and the number of history months the seed writes.
THE_BUDGET_SECONDS = 2.0
THE_HISTORY_MONTHS = 6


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
    """The application the seven panels are measured on."""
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


@pytest.mark.anyio
async def test_DSH_S08_the_dashboard_answers_a_year_of_history_inside_the_budget(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S08`, `DSH-R07`, `SPD-R33`: 12 months and 20,000 transactions, answered in under 2s.

    The household is a real one: it is set up through the real flow, its account is made through the
    route, and the twelve months of rows go into the accounts area's tables — so what is timed is
    the seven reads the areas really make over a household of that size. The seven routes are
    gathered, which is what a browser's seven fetches are, and the budget is asserted over their
    togetherness: `DSH-R07` is about the screen rendering, and a screen that renders in two
    seconds by waiting for one panel at a time has not rendered in two seconds.
    """
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token, name=CHECKING)
        written = await seed_twelve_months_of_history(
            database,
            account_id=account_id,
            expense_category_id=await the_category(sam, GROCERIES),
            income_category_id=await the_category(sam, SALARY),
        )
        assert written == TWENTY_THOUSAND, "the seed is not the size the scenario names"

        started = time.perf_counter()
        answered = await asyncio.gather(
            *(dashboard.read_panel(sam, one) for one in dashboard.THE_SEVEN_PANELS)
        )
        elapsed = time.perf_counter() - started

    for name, one in zip(dashboard.THE_SEVEN_PANELS, answered, strict=True):
        assert one.status_code == 200, f"{name.value} answered {one.status_code}: {one.text}"
    assert elapsed < THE_BUDGET_SECONDS, f"the screen's seven panels took {elapsed:.2f} seconds"

    # `DSH-R07`: and the answer was a real one over the twelve months the seed wrote — six months of
    # history, each carrying the month's two sides (`DSH-R16`), a running balance with days to draw
    # (`FCT-R34`) and a month taken apart (`DSH-R20`). A budget met by answering nothing would be no
    # budget at all.
    panels = {
        name: one.json() for name, one in zip(dashboard.THE_SEVEN_PANELS, answered, strict=True)
    }
    history = dashboard.the_figures(panels[PanelName.CHART])["history"]
    assert len(history) == THE_HISTORY_MONTHS
    assert all(one["spending_minor"] < 0 for one in history), "a history month holds no spending"
    assert all(one["income_minor"] > 0 for one in history), "a history month holds no pay"
    assert dashboard.the_figures(panels[PanelName.BALANCE])["days"], "the line has no days"
    assert dashboard.the_figures(panels[PanelName.CATEGORIES])["spending"], "no category rows"
    assert await accounts.count_of_transactions(database) >= TWENTY_THOUSAND
