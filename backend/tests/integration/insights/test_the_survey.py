"""The read that gathers a survey, as one reading of the household's rows: `INS-R07`, `INS-R21`.

`INS-R07` has the engine compute every rule over the household's stored data, read once for the
whole run. This file is about that read itself: which household it is for, the day it was read, the
span it asks for, and how the rows it is given become the survey's own records.

**What is crossed, and what stands in.** Three of the five crossings are exercised for real, over
the real database, through the areas' own adapters: the household (`TheHouseholdForTheInsights`),
the categories that name a row (`TheCategoriesForTheInsights`) and the category setup made as "Fees"
(`SqlSetupCategories`, through this area's own database). The other two — the transactions a month
is made of, and the bills area's five records — are satisfied here by readers built from literal
records, because each has its own test over its own tables (`test_sifted_transactions.py`,
`test_the_fees_database.py`) and what this file has to prove is the assembly: that the read asks for
the right span, slices it by month, caps a short month at its own length, drops a row nothing can
name, and hands the fees category its own rows.

**The span is asserted through the reader, and the slicing through the rows.** One reading asks the
accounts crossing once for everything the survey needs — the three baseline months and the fees
window together — so the double records the days it was asked for, and the rows it answers with
cover every month a test needs to see sliced."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import pytest
import sqlalchemy as sa

from spendle.accounts.adapters.candidates import SqlRuleCandidates
from spendle.accounts.adapters.categorised import SqlCategorisedRows
from spendle.accounts.adapters.insights import ReadableTransactionsForTheInsights
from spendle.accounts.adapters.known import SqlKnownAccounts
from spendle.accounts.adapters.totals import SqlCountedTransactions
from spendle.accounts.adapters.waiting import SqlWaitingTransactions
from spendle.bills.adapters.categorised import SqlBillsForCategories
from spendle.categories.adapters import tables
from spendle.categories.adapters.database import create_database as categories_database
from spendle.categories.adapters.defaults import SqlSetupCategories
from spendle.categories.adapters.exporting import SqlTheCategoryFiles
from spendle.categories.adapters.insights import TheCategoriesForTheInsights
from spendle.categories.adapters.starting import SqlStartingCategories
from spendle.categories.domain.categories import CategoryColor, CategoryKind
from spendle.identity.adapters import tables as identity_tables
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.identity.adapters.database import create_database as identity_database
from spendle.identity.adapters.exporting import SqlTheHouseholdFiles
from spendle.identity.adapters.insights import TheHouseholdForTheInsights
from spendle.insights.adapters.database import create_database as insights_database
from spendle.insights.application.survey import ReadTheSurvey
from spendle.insights.domain.survey import BillRow, MonthOfSpending, PaymentRow
from spendle.shared.domain.billing import (
    BillAsRead,
    BillsAsRead,
    DueDateAsRead,
    PaymentAsRead,
)
from spendle.shared.domain.categorisation import CountedPart, SiftedTransaction
from spendle.shared.domain.timezone import YearMonth, Zone
from spendle.tags.adapters.on_categories import SqlChosenRowsTags, SqlTiedTags
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.insights import readable_bills_for_the_insights, the_last_sync

#: `SPD-R05`: the instant a run is made at, and the household's zone is not the one it is stored in.
NOW = datetime(2026, 12, 16, 23, 30, tzinfo=UTC)
#: A read day that is the 31st, so every baseline month is read to a day February does not have.
MAY_END = datetime(2026, 5, 31, 12, 0, tzinfo=UTC)
BERLIN = "Europe/Berlin"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


class RowsOfTheHousehold:
    """The accounts crossing as a test reads it: literal rows, and the span they were asked for.

    `SiftedTransactionsForTheInsights` is the real one, and `test_sifted_transactions.py` is where
    it is proved. What is this file's is the days the read asks it for: the rows below arrive
    whatever the span, and the slicing they make is asserted rather than assumed."""

    def __init__(self, rows: Sequence[SiftedTransaction] = ()) -> None:
        self.given = tuple(rows)
        self.asked: list[tuple[str, date, date]] = []
        #: `INS-R07`: the members the read named, which for a run is always nothing.
        self.members_asked: list[str | None] = []

    async def __call__(
        self,
        *,
        household_id: str,
        since: date,
        until: date,
        member_id: str | None = None,
    ) -> list[SiftedTransaction]:
        """Every row this file arranged, whatever span the read names.

        A run asks for the household's own rows and names no member (`INS-R07`), so the member is
        recorded rather than acted on: what this file proves is the days the read asks for.
        """
        self.asked.append((household_id, since, until))
        self.members_asked.append(member_id)
        return list(self.given)


class BillsOfTheHousehold:
    """The bills crossing as a test reads it: one answer, and what it was asked (`INS-R07`)."""

    def __init__(self, answer: BillsAsRead | None = None) -> None:
        self.answer = BillsAsRead() if answer is None else answer
        self.asked: tuple[str, Zone] | None = None

    async def all_for_the_insights(self, *, household_id: str, zone: Zone) -> BillsAsRead:
        """The one answer this file arranged, for the household it was asked about."""
        self.asked = (household_id, zone)
        return self.answer


@dataclass(frozen=True)
class Harness:
    """The read under test, and the two readers a test inspects once it has run."""

    read: ReadTheSurvey
    rows: RowsOfTheHousehold
    bills: BillsOfTheHousehold


@asynccontextmanager
async def the_read(
    database: TestDatabase,
    *,
    now: datetime = NOW,
    rows: Sequence[SiftedTransaction] = (),
    bills: BillsAsRead | None = None,
) -> AsyncIterator[Harness]:
    """`INS-R07`: the read, over this file's real database (`PLAN.md` section 3).

    Three databases are made, each by the real migrations and each with what the composition root
    hands it: the identity area's (with the categories area's writer of `CAT-R03`'s set), the
    categories area's (with the six readers of other areas' tables) and this area's own (with the
    categories area's reader of `CAT-R37`'s record). Nothing here is doubled but the two crossings
    whose own tests live elsewhere.
    """
    held = identity_database(
        database.url,
        starting=lambda connection: SqlStartingCategories(connection, clock=FixedClock(now)),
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
            clock=FixedClock(now),
        )
        given, bills_reader = RowsOfTheHousehold(rows), BillsOfTheHousehold(bills)
        try:
            yield Harness(
                read=ReadTheSurvey(
                    household=TheHouseholdForTheInsights(database=held),
                    bills=bills_reader,
                    transactions=given,
                    categories=TheCategoriesForTheInsights(database=named),
                    database=mine,
                    clock=FixedClock(now),
                ),
                rows=given,
                bills=bills_reader,
            )
        finally:
            await held.dispose()
            await named.dispose()
            await mine.dispose()


async def add_household(database: TestDatabase, **overrides: Any) -> str:
    """`IDN-R01`, `SPD-R05`: the one household of this instance, keeping Berlin's days."""
    values: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "name": "The Smiths",
        "currency": "USD",
        "time_zone": BERLIN,
        "created_at": NOW,
    }
    values.update(overrides)
    async with database.connect() as connection, connection.begin():
        await connection.execute(sa.insert(identity_tables.households).values(**values))
    return str(values["id"])


async def a_category(
    database: TestDatabase,
    household_id: str,
    *,
    name: str = "Groceries",
    default_name: str | None = None,
) -> str:
    """A category, written as the schema allows one (`CAT-R01`), or setup's record of one."""
    values: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "household_id": household_id,
        "name": name,
        "kind": CategoryKind.EXPENSE.value,
        "color": CategoryColor.CHART_3.value,
        "created_at": NOW,
        "default_name": default_name,
    }
    async with database.connect() as connection, connection.begin():
        await connection.execute(sa.insert(tables.categories).values(**values))
    return str(values["id"])


def a_row(
    name: str,
    on: date,
    *,
    category: str | None,
    amount: int = -1000,
    description: str | None = None,
) -> SiftedTransaction:
    """One transaction as the accounts crossing answers with one (`ACC-R18`, `CAT-R33`)."""
    return SiftedTransaction(
        transaction_id=name,
        posted_date=on,
        description=name.upper() if description is None else description,
        amount_minor=amount,
        category_id=category,
    )


@pytest.mark.anyio
async def test_INS_R07_the_survey_is_read_for_the_household_on_the_households_own_day(
    database: TestDatabase,
) -> None:
    """`INS-R07`, `SPD-R05`: the run's instant becomes the household's day, asked once.

    The instant is 23:30 UTC on 16 December and the household keeps Berlin's days, where that is
    already the 17th — so a read that took UTC's day would read a day early. The bills crossing is
    asked with the household and its own zone, and the span starts at the first of the month three
    months back, which is the earliest thing the survey needs: `INS-R20`'s ninety days are never
    earlier than it.
    """
    household_id = await add_household(database)
    bills = BillsAsRead(
        bills=(
            BillAsRead(
                bill_id="netflix",
                label="NETFLIX",
                expected_amount_minor=-1800,
                is_confirmed=True,
                times_a_year=12,
                is_a_subscription=True,
            ),
        ),
        due_dates=(
            DueDateAsRead(
                bill_id="netflix",
                label="NETFLIX",
                due_date=date(2026, 12, 20),
                starts_on=date(2026, 12, 13),
                ends_on=date(2026, 12, 27),
                payments=(
                    PaymentAsRead(
                        transaction_id="paid",
                        amount_minor=-1800,
                        posted_date=date(2026, 12, 20),
                        merchant="NETFLIX",
                    ),
                ),
            ),
        ),
    )

    async with the_read(database, bills=bills) as harness:
        survey = await harness.read()

    assert survey is not None
    assert survey.read_on == date(2026, 12, 17)
    assert harness.rows.asked == [(household_id, date(2026, 9, 1), date(2026, 12, 17))]
    assert harness.bills.asked == (household_id, BERLIN)
    assert survey.bills == (
        BillRow(
            bill_id="netflix",
            label="NETFLIX",
            expected_amount_minor=-1800,
            is_confirmed=True,
            times_a_year=12,
            is_a_subscription=True,
        ),
    )
    assert survey.windows[0].due_date == date(2026, 12, 20)
    assert survey.payments == (
        PaymentRow(
            bill_id="netflix",
            transaction_id="paid",
            amount_minor=-1800,
            posted_date=date(2026, 12, 20),
            merchant="NETFLIX",
        ),
    )


@pytest.mark.anyio
async def test_INS_R17_the_month_is_read_to_the_day_and_the_baseline_is_three_months(
    database: TestDatabase,
) -> None:
    """`INS-R17`: this month read to the read day, and the three months behind it read the same way.

    The rows here cover 18 December — after the read day — and 20 October, after the 17th of its own
    month: neither may be in a slice, because `INS-R17` measures a month up to the same day of it. A
    month with nothing in it is nought rather than absent, so the average is over three of them.
    """
    household_id = await add_household(database)
    groceries = await a_category(database, household_id)
    rows = [
        a_row("dec-5", date(2026, 12, 5), category=groceries, amount=-1000),
        a_row("dec-17", date(2026, 12, 17), category=groceries, amount=-2000),
        a_row("dec-18", date(2026, 12, 18), category=groceries, amount=-4000),
        a_row("sep-10", date(2026, 9, 10), category=groceries, amount=-500),
        a_row("oct-20", date(2026, 10, 20), category=groceries, amount=-700),
        a_row("nov-3", date(2026, 11, 3), category=groceries, amount=-300),
    ]

    async with the_read(database, rows=rows) as harness:
        survey = await harness.read()

    assert survey is not None
    (category,) = survey.categories
    assert (category.category_id, category.label) == (groceries, "Groceries")
    assert [one.transaction_id for one in category.transactions] == ["dec-5", "dec-17"]
    assert category.baseline_months == (
        MonthOfSpending(month=YearMonth(2026, 9), amount_minor=-500),
        MonthOfSpending(month=YearMonth(2026, 10), amount_minor=0),
        MonthOfSpending(month=YearMonth(2026, 11), amount_minor=-300),
    )


@pytest.mark.anyio
async def test_INS_R17_a_short_month_is_read_to_its_own_last_day(
    database: TestDatabase,
) -> None:
    """`INS-R17`: a baseline month is capped at its own length, so February has no 31st.

    The read day here is 31 May, so each of the three months behind it is read from its 1st to the
    31st — and February has twenty-eight days, so a row on its 28th is the last the slice holds. A
    read that built that day as `date(2026, 2, 31)` would fail on the arithmetic rather than answer.
    """
    household_id = await add_household(database)
    groceries = await a_category(database, household_id)
    rows = [
        a_row("feb-27", date(2026, 2, 27), category=groceries, amount=-100),
        a_row("feb-28", date(2026, 2, 28), category=groceries, amount=-200),
    ]

    async with the_read(database, now=MAY_END, rows=rows) as harness:
        survey = await harness.read()

    assert survey is not None
    (category,) = survey.categories
    assert category.baseline_months == (
        MonthOfSpending(month=YearMonth(2026, 2), amount_minor=-300),
        MonthOfSpending(month=YearMonth(2026, 3), amount_minor=0),
        MonthOfSpending(month=YearMonth(2026, 4), amount_minor=0),
    )
    assert harness.rows.asked == [(household_id, date(2026, 2, 1), date(2026, 5, 31))]


@pytest.mark.anyio
async def test_INS_R17_and_INS_R21_a_row_nothing_can_name_is_not_in_a_category(
    database: TestDatabase,
) -> None:
    """`INS-R17`, `CAT-R33`, `CAT-R29`: a row with no category, one naming an unknown one, a split.

    A row carries a category by id and nothing else, so the name to call it by comes from the
    household's own list; a row carrying none, or one naming a category this household does not
    hold, is money no finding is about. A split row counts by its parts, so its value lands in the
    categories its parts name and not in one of its own.
    """
    household_id = await add_household(database)
    groceries = await a_category(database, household_id)
    rent = await a_category(database, household_id, name="Rent")
    split = SiftedTransaction(
        transaction_id="split",
        posted_date=date(2026, 12, 4),
        description="SUPERMARKET AND LANDLORD",
        amount_minor=-2000,
        parts=(
            CountedPart(category_id=groceries, amount_minor=-1500),
            CountedPart(category_id=rent, amount_minor=-500),
        ),
    )
    rows = [
        a_row("none", date(2026, 12, 6), category=None),
        a_row("unknown", date(2026, 12, 7), category=str(uuid.uuid4())),
        a_row("known", date(2026, 12, 8), category=groceries, amount=-900),
        split,
    ]

    async with the_read(database, rows=rows) as harness:
        survey = await harness.read()

    assert survey is not None
    by_id = {one.category_id: one for one in survey.categories}
    assert sorted(by_id) == sorted([groceries, rent])
    assert [(one.transaction_id, one.amount_minor) for one in by_id[groceries].transactions] == [
        ("split", -1500),
        ("known", -900),
    ]
    assert [(one.transaction_id, one.amount_minor) for one in by_id[rent].transactions] == [
        ("split", -500),
    ]


@pytest.mark.anyio
async def test_INS_R20_the_fees_category_crosses_as_its_id_and_the_name_it_has_now(
    database: TestDatabase,
) -> None:
    """`INS-R20`, `CAT-R37`, `CAT-R02`: the fees row is keyed by id and named as the member sees it.

    Setup's record of the category is what names it to the rule (`CAT-R37`) and the member has since
    renamed it, so the id is what keeps the rule working while the current name is what a sentence
    says. The rows are the fees category's own from the span the read asked for, and another
    category's row is not among them.
    """
    household_id = await add_household(database)
    groceries = await a_category(database, household_id)
    fees = await a_category(database, household_id, name="Bank fees", default_name="Fees")
    rows = [
        a_row("fee-new", date(2026, 12, 10), category=fees, amount=-1200),
        a_row("fee-old", date(2026, 9, 5), category=fees, amount=-900),
        a_row("groceries", date(2026, 12, 11), category=groceries, amount=-500),
    ]

    async with the_read(database, rows=rows) as harness:
        survey = await harness.read()

    assert survey is not None
    assert survey.fees is not None
    assert (survey.fees.category_id, survey.fees.label) == (fees, "Bank fees")
    assert [one.transaction_id for one in survey.fees.transactions] == ["fee-old", "fee-new"]


@pytest.mark.anyio
async def test_INS_R20_a_household_without_a_fees_category_has_no_fees_row(
    database: TestDatabase,
) -> None:
    """`INS-R20`, `CAT-R08`: a deleted category is silence, not a row with nothing in it.

    `INS-R20` has the rule stay silent where the household has no such category, and `CAT-R08` lets
    a member delete one — so the read answers nothing here rather than a row a rule would raise a
    finding about.
    """
    household_id = await add_household(database)
    deleted = await a_category(database, household_id, name="Fees", default_name="Fees")
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.delete(tables.categories).where(tables.categories.c.id == deleted)
        )

    async with the_read(database) as harness:
        survey = await harness.read()

    assert survey is not None
    assert survey.fees is None


@pytest.mark.anyio
async def test_INS_R07_an_instance_still_to_be_set_up_has_no_survey(
    database: TestDatabase,
) -> None:
    """`INS-R07`, `IDN-R01`, `IDN-R10`: no household is nothing to read, and nothing is asked.

    There is no household to read another area's rows for, so no crossing may be asked for one: a
    read that went on with an id of its own would query the accounts area for a household that does
    not exist, and `IDN-R10` has the application answer with setup in this state.
    """
    async with the_read(database) as harness:
        survey = await harness.read()

    assert survey is None
    assert harness.rows.asked == []
    assert harness.bills.asked is None
