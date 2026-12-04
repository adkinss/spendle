"""The fee reader a transaction makes, handed in by the composition root: `INS-R20`, `CAT-R37`.

`INS-R20`'s answer is `SqlSetupCategories`, built from a connection, and the read that assembles a
survey opens no connection of its own. So this area's database takes that adapter as a constructor
argument and builds it per transaction — the arrangement the bills area uses for `BIL-R06`'s income
categories, which `TheFeesCategory`'s own docstring names. This file proves that reader is real: the
database is built by the real migrations and the rows written through the real metadata.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import pytest
import sqlalchemy as sa

from spendle.categories.adapters import tables
from spendle.categories.adapters.defaults import SqlSetupCategories
from spendle.categories.domain.categories import CategoryColor, CategoryKind
from spendle.identity.adapters import tables as identity_tables
from spendle.insights.adapters.database import create_database
from spendle.insights.application.ports import Database
from tests.support import identity
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 16, 13, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@asynccontextmanager
async def the_database(database: TestDatabase) -> AsyncIterator[Database]:
    """`INS-R20`: this area's database, with the categories area's reader handed in."""
    made = create_database(database.url, fees_categories=SqlSetupCategories)
    try:
        yield made
    finally:
        await made.dispose()


async def a_household_with_fees(database: TestDatabase) -> tuple[str, str]:
    """A household and the category setup made as "Fees" (`CAT-R03`, `CAT-R37`)."""
    household_id, fees = str(uuid.uuid4()), str(uuid.uuid4())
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
        await connection.execute(
            sa.insert(tables.categories).values(
                id=fees,
                household_id=household_id,
                name="Fees",
                kind=CategoryKind.EXPENSE.value,
                color=CategoryColor.CHART_3.value,
                created_at=NOW,
                default_name="Fees",
            )
        )
    return household_id, fees


@pytest.mark.anyio
async def test_INS_R20_a_transaction_of_this_area_answers_with_the_households_fees_category(
    database: TestDatabase,
) -> None:
    """`INS-R20`, `CAT-R37`: the reader the connection makes is the categories area's own.

    The answer is the pair `INS-R20` is tracked by, read inside one transaction of this area's own
    database (`SPD-R26`) from the row setup recorded (`CAT-R37`).
    """
    household_id, fees = await a_household_with_fees(database)

    async with the_database(database) as made, made.repositories() as repositories:
        found = await repositories.fees_categories.find_by_default_name(
            "Fees", household_id=household_id
        )

    assert found == (fees, "Fees")


@pytest.mark.anyio
async def test_INS_R20_another_households_fees_category_is_not_the_one_loaded(
    database: TestDatabase,
) -> None:
    """`INS-R20`, `CAT-R11`: the household is in the query, and nothing is a row that is not there.

    A household is a singleton (`IDN-R01`), so the second household here does not exist: a lookup
    that had dropped the household would answer with the first household's fees instead of `None`.
    """
    await a_household_with_fees(database)

    async with the_database(database) as made, made.repositories() as repositories:
        theirs = await repositories.fees_categories.find_by_default_name(
            "Fees", household_id=str(uuid.uuid4())
        )

    assert theirs is None
