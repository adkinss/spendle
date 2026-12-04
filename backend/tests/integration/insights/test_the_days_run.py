"""`INS-R09`'s once-a-day moment: the worker's own insights job (`INS-S09`'s third, slice 7.4g3).

The engine's four moments are a sync, an import, a new day and an ask. The first two and the ask are
7.4g2's; what is here is the day — the second of the four jobs `OPS-R12` names, which the worker
runs beside the day's syncs. A new day is the moment that is not an event, so what the job decides
is whether the household's own hour has come and whether its engine has run since it, which is the
fact the run's own record holds (`INS-R10`'s row: one per rule, per run).

Everything goes through the real application and the real composition: the household is set up
through the setup route, its rows are the rows the rules read, and the job is built the way
`spendle.entrypoints.worker` builds it — the same settings, the same clock, the same databases — so
what a test drives is the thing the process runs rather than a stand-in for it. What each test
watches is a finding that is present *only* because the day's run happened, and the record that says
the run happened at all.

**The fee is deliberately small.** `INS-R17` needs a month at least `5000` minor units and 25 per
cent above the household's own three-month average, and a household just set up has no average — so
a first month of any size would make `CATEGORY_ABOVE_USUAL` fire beside the fees, and `BANK_FEES`
would not be the one finding a run over this household makes.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.entrypoints.worker import build_the_days_work
from spendle.insights.adapters import tables as insights_tables
from spendle.insights.application.the_day import DayRun
from spendle.insights.domain.the_day import NotRun
from spendle.shared.domain.clock import Clock
from tests.support import accounts as accounts_api
from tests.support import api, categories, identity, insights
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

#: `SPD-R05`: the instant these tests begin at, which is 04:00 where the household is — before the
#: hour its own settings give it. `api.SETUP_FIELDS` sets the zone and `DEFAULT_SYNC_HOUR` the hour,
#: so 06:00 New York is 11:00 UTC in December.
BEFORE_THE_HOUR = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)
#: `SYN-R21`, `INS-R09`: the household's hour itself, 13:00 the same day, and the next day's hour.
AT_THE_HOUR = datetime(2026, 12, 16, 11, 0, tzinfo=UTC)
LATER_THE_SAME_DAY = datetime(2026, 12, 16, 18, 0, tzinfo=UTC)
TOMORROWS_HOUR = datetime(2026, 12, 17, 11, 0, tzinfo=UTC)
#: `INS-R27`: a window wide enough for the one finding these tests have.
A_PAGE = 20
#: `INS-R20`: the fee one row carries, the day it posted, and what that row is worth a month.
THE_FEE_MINOR = -1200
THE_FEE_POSTED = date(2026, 12, 10)
ONE_FEE_A_MONTH = 400
#: `INS-R06`: the six rules of version 1, one report each — which is what one run's record holds,
#: and what tells one run of this household from two.
THE_SIX_RULES = 6
TWO_RUNS = 2 * THE_SIX_RULES


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, which a test moves to the hour and past it."""
    return FixedClock(BEFORE_THE_HOUR)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application, over this file's database and this file's clock (`FCT-R03`)."""
    return api.app_on(database, clock=clock)


async def run_the_days_insights(database: TestDatabase, *, clock: Clock) -> DayRun:
    """`INS-R09`, `OPS-R12`: one pass of the day's insights, as the worker builds and runs it.

    The job is built by `spendle.entrypoints.worker`, exactly as `tests/support/sync.py` builds and
    runs the day's syncs, so what these tests drive is the composition the process uses — the same
    settings, the same clock, and the databases the root makes rather than ones a test assembles.
    """
    work = build_the_days_work(api.settings_for(database), clock=clock)
    return await work.insights()


async def the_fees_category_id(database: TestDatabase) -> str:
    """`CAT-R03`, `CAT-R37`: the category setup made as "Fees", which `INS-R20` tracks by id."""
    found = [
        row
        for row in await categories.category_rows(database)
        if row["default_name"] == insights.THE_FEES_NAME
    ]
    assert len(found) == 1, f"{len(found)} categories carry the setup name of the fees category"
    return str(found[0]["id"])


async def a_statement_account(client: httpx.AsyncClient, *, token: str) -> str:
    """`ACC-R05`: a manual account, which is where the row the rules read is written."""
    made = await accounts_api.create_account(client, token=token, name="Statement Account")
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def a_fee_arranged(database: TestDatabase, *, account_id: str) -> None:
    """`ACC-R18`, `INS-R20`: one row in the fees category, written as the real row it is.

    No sync and no import writes it, so nothing else in these tests runs the engine: the finding is
    there because the day's run happened and for no other reason.
    """
    household_id = str((await identity.the_household(database))["id"])
    async with insights.committed(database) as connection:
        await insights.add_fee_charge(
            connection,
            household_id,
            account_id,
            on=THE_FEE_POSTED,
            category_id=await the_fees_category_id(database),
            amount_minor=THE_FEE_MINOR,
        )


async def the_one_finding(client: httpx.AsyncClient) -> dict[str, Any]:
    """`INS-R20`, `INS-R29`: the household's one finding, as this member's list answers it."""
    read = await insights.read_the_list(client, limit=A_PAGE)
    assert read.status_code == 200, read.text
    held = read.json()["insights"]
    assert [one["insight"]["rule"] for one in held] == ["BANK_FEES"], held
    return dict(held[0])


def the_monthly_estimate(one: dict[str, Any]) -> int:
    """`INS-R20`, `INS-R29`: what that finding is worth a month — its window over three months."""
    estimate = one["insight"]["estimate"]
    assert estimate is not None, "a BANK_FEES finding carries an estimate (`INS-R04`)"
    return int(estimate["amount_minor"])


async def the_runs_on_the_record(database: TestDatabase) -> int:
    """`INS-R10`, `INS-R09`: how many rule reports the engine's own record holds."""
    return await insights.stored_rows(database, insights_tables.insight_runs)


@pytest.mark.anyio
async def test_INS_S09_the_new_days_run_is_what_makes_the_finding(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`INS-S09`'s third moment, `INS-R09`: a new day, and the engine has run.

    The household's rows are arranged and no engine has run over them, so the list is empty. Before
    the household's own hour the day's run is not yet owed and the list is still empty; at the hour
    the day turns, the run happens, and the finding is there — which is what `INS-S09` asks of this
    moment: "the engine has run and any new finding is present".
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await a_statement_account(sam, token=sam_token)
        await a_fee_arranged(database, account_id=account_id)

        early = await run_the_days_insights(database, clock=clock)
        assert early.outcome is None, "the hour has not come, so no run happened"
        assert early.passed_over is NotRun.BEFORE_THE_HOUR
        assert (await insights.read_the_list(sam, limit=A_PAGE)).json()["insights"] == []

        clock.set(AT_THE_HOUR)
        ran = await run_the_days_insights(database, clock=clock)
        assert ran.outcome is not None, "the hour has come, and it is the day's run"
        assert ran.passed_over is None
        assert the_monthly_estimate(await the_one_finding(sam)) == ONE_FEE_A_MONTH


@pytest.mark.anyio
async def test_INS_R09_a_day_runs_the_engine_once_and_a_new_day_runs_it_again(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`INS-R09`: "once a day" — the hour settles the day, and tomorrow's hour is a new day.

    The record is what says so, and it is the run's own row rather than a note kept elsewhere: one
    run writes one report per rule, a pass later the same day writes nothing at all, and the next
    day's hour writes the day's run again. The finding is one throughout, because `INS-R07` keys it.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await a_statement_account(sam, token=sam_token)
        await a_fee_arranged(database, account_id=account_id)

        clock.set(AT_THE_HOUR)
        assert (await run_the_days_insights(database, clock=clock)).outcome is not None
        assert await the_runs_on_the_record(database) == THE_SIX_RULES

        clock.set(LATER_THE_SAME_DAY)
        again = await run_the_days_insights(database, clock=clock)
        assert again.outcome is None, "today's run has happened, and it is not run twice"
        assert again.passed_over is NotRun.ALREADY_RUN_TODAY
        assert await the_runs_on_the_record(database) == THE_SIX_RULES

        clock.set(TOMORROWS_HOUR)
        assert (await run_the_days_insights(database, clock=clock)).outcome is not None
        assert await the_runs_on_the_record(database) == TWO_RUNS
        assert the_monthly_estimate(await the_one_finding(sam)) == ONE_FEE_A_MONTH


@pytest.mark.anyio
async def test_IDN_R01_an_instance_that_is_not_set_up_has_no_day_to_run(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`IDN-R01`, `INS-R09`: while no household exists there is no day, no run and no record.

    The instant is the household's hour so that the hour cannot be what settles this: what settles
    it is that there is no household to read a zone or an hour from, and no run is made for a
    household made up by a read.
    """
    clock.set(AT_THE_HOUR)

    ran = await run_the_days_insights(database, clock=clock)

    assert ran.outcome is None
    assert ran.passed_over is None, "there is nothing to say about a day nobody has set up"
    assert await the_runs_on_the_record(database) == 0
