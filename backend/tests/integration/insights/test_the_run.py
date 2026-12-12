"""The run: the household's own data, the six rules, and the answer this area stores (`INS-R07`).

Slice 7.3's eighteenth task. `INS-R07` has the engine compute every rule over the stored data, and
`INS-R09` has that happen after a sync, after an import, once a day and on demand, so what this file
proves is that the whole chain is reachable, and that a run finding nothing leaves nothing behind.
The half with rows a rule finds something in -- `INS-S07`'s second run, `INS-S10`'s failing rule --
is the next task's.

**The crossings are the real ones.** The household, the categories that name a row and the category
setup made as "Fees" come through this area's own adapters over the real database, which the real
migrations made. The accounts and bills crossings answer with nothing, because a household with no
rows is what this file is about and each has its own test over its own tables.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime

import pytest
import sqlalchemy as sa

from spendle.accounts.adapters.candidates import SqlRuleCandidates
from spendle.accounts.adapters.categorised import SqlCategorisedRows
from spendle.accounts.adapters.insights import ReadableTransactionsForTheInsights
from spendle.accounts.adapters.known import SqlKnownAccounts
from spendle.accounts.adapters.totals import SqlCountedTransactions
from spendle.accounts.adapters.waiting import SqlWaitingTransactions
from spendle.bills.adapters.categorised import SqlBillsForCategories
from spendle.categories.adapters import tables as categories_tables
from spendle.categories.adapters.database import create_database as categories_database
from spendle.categories.adapters.defaults import SqlSetupCategories
from spendle.categories.adapters.exporting import SqlTheCategoryFiles
from spendle.categories.adapters.insights import TheCategoriesForTheInsights
from spendle.categories.adapters.starting import SqlStartingCategories
from spendle.identity.adapters import tables as identity_tables
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.identity.adapters.database import create_database as identity_database
from spendle.identity.adapters.exporting import SqlTheHouseholdFiles
from spendle.identity.adapters.insights import TheHouseholdForTheInsights
from spendle.insights.adapters import tables
from spendle.insights.adapters.database import create_database as insights_database
from spendle.insights.application.run import RunTheInsights
from spendle.insights.application.survey import ReadTheSurvey
from spendle.insights.domain.engine import RunOutcome
from spendle.shared.domain.billing import BillsAsRead
from spendle.shared.domain.categorisation import SiftedTransaction
from spendle.shared.domain.timezone import Zone
from spendle.tags.adapters.on_categories import SqlChosenRowsTags, SqlTiedTags
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.insights import readable_bills_for_the_insights, the_last_sync

#: `SPD-R05`: the instant a run is made at.
NOW = datetime(2026, 12, 16, 23, 30, tzinfo=UTC)

#: `INS-R06`: the six rules of version 1, in the order a run asks them (`INS-R08`).
THE_SIX = (
    "PRICE_INCREASED",
    "DUPLICATE_SUBSCRIPTION",
    "CATEGORY_ABOVE_USUAL",
    "BILL_EARLIER_OR_EXTRA",
    "NEW_REPEATING_CHARGE",
    "BANK_FEES",
)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


class RowsOfTheHousehold:
    """The accounts crossing, answering with the rows a test arranged."""

    def __init__(self, rows: Sequence[SiftedTransaction] = ()) -> None:
        self.given = tuple(rows)

    async def __call__(
        self,
        *,
        household_id: str,
        since: date,
        until: date,
        member_id: str | None = None,
    ) -> list[SiftedTransaction]:
        """Every row this file arranged, whatever span the read names.

        The member is taken and not used: a run reads the household's own data (`INS-R07`), so the
        only caller of this double names no member at all.
        """
        return list(self.given)


class BillsOfTheHousehold:
    """The bills crossing, answering with the one reading a test arranged."""

    def __init__(self, answer: BillsAsRead | None = None) -> None:
        self.answer = BillsAsRead() if answer is None else answer

    async def all_for_the_insights(self, *, household_id: str, zone: Zone) -> BillsAsRead:
        """The one answer this file arranged."""
        return self.answer


async def a_household(database: TestDatabase) -> str:
    """`IDN-R01`: the household a run is for, in a zone its days are its own (`SPD-R05`)."""
    household_id = str(uuid.uuid4())
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(identity_tables.households).values(
                id=household_id,
                name="The Smiths",
                currency="USD",
                time_zone="America/New_York",
                created_at=NOW,
            )
        )
    return household_id


@asynccontextmanager
async def the_run(database: TestDatabase) -> AsyncIterator[RunTheInsights]:
    """`INS-R07`: the run over this file's real database (`PLAN.md` section 3).

    Four databases are made, each by the real migrations and each with what the composition root
    hands it, so this is the arrangement of the application rather than one invented for a test.
    """
    held = identity_database(
        database.url,
        starting=lambda connection: SqlStartingCategories(connection, clock=FixedClock(NOW)),
        exporting=SqlTheHouseholdFiles,
    )
    named = categories_database(
        database.url,
        trail=SqlAuditTrail,
        categorised=SqlCategorisedRows,
        billed=SqlBillsForCategories,
        accounts=SqlKnownAccounts,
        rule_transactions=SqlRuleCandidates,
        waiting_transactions=SqlWaitingTransactions,
        counted_transactions=SqlCountedTransactions,
        exporting=SqlTheCategoryFiles,
        tied_tags=SqlTiedTags,
        chosen_rows_tags=SqlChosenRowsTags,
    )
    async with the_last_sync(database) as last_sync:
        mine = insights_database(
            database.url,
            trail=SqlAuditTrail,
            fees_categories=SqlSetupCategories,
            readable_transactions=ReadableTransactionsForTheInsights,
            readable_bills=readable_bills_for_the_insights,
            last_sync=last_sync,
            clock=FixedClock(NOW),
        )
        try:
            yield RunTheInsights(
                household=TheHouseholdForTheInsights(database=held),
                survey=ReadTheSurvey(
                    household=TheHouseholdForTheInsights(database=held),
                    bills=BillsOfTheHousehold(),
                    transactions=RowsOfTheHousehold(),
                    categories=TheCategoriesForTheInsights(database=named),
                    database=mine,
                    clock=FixedClock(NOW),
                ),
                database=mine,
                clock=FixedClock(NOW),
            )
        finally:
            await held.dispose()
            await named.dispose()
            await mine.dispose()


async def stored_rows(database: TestDatabase, table: sa.Table) -> int:
    """How many rows one of this area's tables holds, counted by the database itself."""
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(table))
        return int(found.scalar_one())


@pytest.mark.anyio
async def test_IDN_R10_a_run_for_an_unset_up_household_answers_nothing(
    database: TestDatabase,
) -> None:
    """`IDN-R10`, `INS-R07`: no household, so there is nothing to read another area's rows for.

    The run asks who it is for before it reads anything at all, and a household still to be set up
    is not a household this may invent one for.
    """
    async with the_run(database) as run:
        outcome = await run()

    assert outcome is None


@pytest.mark.anyio
async def test_INS_R07_a_run_over_a_household_with_nothing_to_find_stores_nothing(
    database: TestDatabase,
) -> None:
    """`INS-R07`, `INS-R06`: the six rules are asked, and one that finds nothing leaves no row.

    The whole chain is exercised: the household is read, the survey is assembled out of the real
    tables, the six rules are asked in their own order and the engine settles their silence. What a
    run over an empty household must leave behind is exactly nothing.
    """
    await a_household(database)

    async with the_run(database) as run:
        outcome = await run()

    assert isinstance(outcome, RunOutcome)
    assert [report.rule for report in outcome.reports] == list(THE_SIX)
    assert outcome.failures == (), "a rule failed over a household with nothing to read"
    assert outcome.insights == ()
    assert await stored_rows(database, tables.insights) == 0
    assert await stored_rows(database, tables.insight_evidence) == 0


@pytest.mark.anyio
async def test_INS_R08_two_runs_over_one_household_answer_the_same_thing(
    database: TestDatabase,
) -> None:
    """`INS-R08`: the same data and the same reference time, twice, with one answer.

    The second run reads back out of the store what the first run wrote (`INS-R09`), so this is two
    separate runs rather than one run asked twice, and their answers are compared as records.
    """
    await a_household(database)

    async with the_run(database) as run:
        first = await run()
        second = await run()

    assert first == second


@pytest.mark.anyio
async def test_INS_R14_a_run_changes_no_row_another_area_owns(database: TestDatabase) -> None:
    """`INS-R14`, `SPD-R21`: the run reads stored data and leaves every other area's rows alone.

    A run really happened -- it asked all six rules -- because comparing two snapshots across a run
    that did nothing at all would prove nothing about a run.
    """
    await a_household(database)
    watched = ("households", "categories")
    before = {name: await stored_rows(database, _the_table(name)) for name in watched}

    async with the_run(database) as run:
        outcome = await run()

    assert outcome is not None
    assert [report.rule for report in outcome.reports] == list(THE_SIX)
    after = {name: await stored_rows(database, _the_table(name)) for name in watched}
    assert after == before


def _the_table(name: str) -> sa.Table:
    """The table a test watches, by the name the two areas' adapters give it."""
    held = {"households": identity_tables.households, "categories": categories_tables.categories}
    return held[name]
