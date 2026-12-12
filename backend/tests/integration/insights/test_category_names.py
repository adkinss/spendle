"""The household's categories, crossed from the categories area: `INS-R17`, `INS-R20`.

`INS-R17` measures one category's spending against its own baseline and calls it by name, while the
rows that spending is made of are the accounts area's and carry only a `category_id`
(`CAT-R33`, `spendle.shared.domain.categorisation.SiftedTransaction`). So the insights area declares
a port and the categories area answers it
(`spendle.categories.adapters.insights.TheCategoriesForTheInsights`), and what crosses is
`(the category's id, the name a member reads)` for each of the household's categories.

**What this file proves is the crossing, not the arithmetic.** The rows are written through the
real metadata against a database built by the real migrations, the read is the categories area's
own adapter over its own repository, and every assertion is about which pairs arrive and what they
carry.

**The name is the one it has now, and a deleted category is not a pair.** `CAT-R02` lets a member
rename a category, and a sentence has to call it what the member sees; `CAT-R08` lets one be
deleted, and the categories a household holds are then those that remain. `CAT-R11` puts the
household in the query rather than in a check afterwards.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

import pytest
import sqlalchemy as sa

from spendle.accounts.adapters.candidates import SqlRuleCandidates
from spendle.accounts.adapters.categorised import SqlCategorisedRows
from spendle.accounts.adapters.known import SqlKnownAccounts
from spendle.accounts.adapters.totals import SqlCountedTransactions
from spendle.accounts.adapters.waiting import SqlWaitingTransactions
from spendle.bills.adapters.categorised import SqlBillsForCategories
from spendle.categories.adapters import tables
from spendle.categories.adapters.database import create_database
from spendle.categories.adapters.insights import TheCategoriesForTheInsights
from spendle.categories.domain.categories import CategoryColor, CategoryKind
from spendle.identity.adapters import tables as identity_tables
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.identity.adapters.exporting import SqlTheHouseholdFiles
from spendle.tags.adapters.on_categories import SqlChosenRowsTags, SqlTiedTags
from tests.support import identity
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 16, 13, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@asynccontextmanager
async def the_read(database: TestDatabase) -> AsyncIterator[TheCategoriesForTheInsights]:
    """`INS-R17`: the categories area's own read, over this file's real database (`PLAN.md` §3).

    The database is the categories area's own, made by the real migrations, with the six readers of
    other areas' tables handed in exactly as the composition root hands them — a transaction here
    constructs them, and this read uses none of them.
    """
    made = create_database(
        database.url,
        trail=SqlAuditTrail,
        categorised=SqlCategorisedRows,
        billed=SqlBillsForCategories,
        accounts=SqlKnownAccounts,
        rule_transactions=SqlRuleCandidates,
        waiting_transactions=SqlWaitingTransactions,
        counted_transactions=SqlCountedTransactions,
        exporting=SqlTheHouseholdFiles,
        tied_tags=SqlTiedTags,
        chosen_rows_tags=SqlChosenRowsTags,
    )
    try:
        yield TheCategoriesForTheInsights(database=made)
    finally:
        await made.dispose()


async def a_household(database: TestDatabase) -> str:
    """The one household of this instance, which every category in a test points at."""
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


async def add_category(database: TestDatabase, household_id: str, **overrides: Any) -> str:
    """A category, written as the schema allows one to be written (`CAT-R01`)."""
    values: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "household_id": household_id,
        "name": "Groceries",
        "kind": CategoryKind.EXPENSE.value,
        "color": CategoryColor.CHART_3.value,
        "created_at": NOW,
    }
    values.update(overrides)
    async with database.connect() as connection, connection.begin():
        await connection.execute(sa.insert(tables.categories).values(**values))
    return str(values["id"])


@pytest.mark.anyio
async def test_INS_R17_the_households_categories_cross_as_their_ids_and_the_names_they_have(
    database: TestDatabase,
) -> None:
    """`INS-R17`, `CAT-R02`: a category's id and its current name, which a sentence calls it.

    The id is what a row's spending is grouped by and the name is what a finding calls the category,
    so both have to arrive — for *every* category of the household and not only the one a rule is
    about, because which categories have spending is the accounts area's answer and not this read's.
    """
    household_id = await a_household(database)
    groceries = await add_category(database, household_id)
    salary = await add_category(
        database, household_id, name="Salary", kind=CategoryKind.INCOME.value
    )

    async with the_read(database) as read:
        found = await read.all_of_household(household_id=household_id)

    assert sorted(found) == sorted([(groceries, "Groceries"), (salary, "Salary")])


@pytest.mark.anyio
async def test_INS_R17_a_renamed_category_crosses_by_the_name_it_has_now(
    database: TestDatabase,
) -> None:
    """`INS-R17`, `CAT-R02`: the member's rename is the name a finding uses.

    A sentence that called the category by the name it had when it was made would name a category a
    member no longer has (`INS-R04`).
    """
    household_id = await a_household(database)
    groceries = await add_category(database, household_id)

    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.update(tables.categories)
            .where(tables.categories.c.id == groceries)
            .values(name="Food and drink")
        )

    async with the_read(database) as read:
        found = await read.all_of_household(household_id=household_id)

    assert found == ((groceries, "Food and drink"),)


@pytest.mark.anyio
async def test_INS_R17_a_deleted_category_is_not_a_pair(
    database: TestDatabase,
) -> None:
    """`INS-R17`, `CAT-R08`: a category the household deleted is not one it holds.

    `CAT-R08` lets a member delete a category, and what the rows that carried it then say is the
    accounts area's own accounting; what is this area's is that a deleted category is no longer a
    category of the household, so it is not a pair a finding could name.
    """
    household_id = await a_household(database)
    groceries = await add_category(database, household_id)
    deleted = await add_category(database, household_id, name="Holidays")

    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.delete(tables.categories).where(tables.categories.c.id == deleted)
        )

    async with the_read(database) as read:
        found = await read.all_of_household(household_id=household_id)

    assert found == ((groceries, "Groceries"),)


@pytest.mark.anyio
async def test_INS_R17_this_households_categories_are_the_only_ones_that_cross(
    database: TestDatabase,
) -> None:
    """`INS-R17`, `CAT-R11`: the household is part of the read, not a check afterwards.

    A household is a singleton (`IDN-R01`), so the second household here is one that does not
    exist — and a read that had dropped the household from its query would hand another household's
    categories to a finding about this one.
    """
    household_id = await a_household(database)
    await add_category(database, household_id)

    async with the_read(database) as read:
        theirs = await read.all_of_household(household_id=str(uuid.uuid4()))

    assert theirs == ()
