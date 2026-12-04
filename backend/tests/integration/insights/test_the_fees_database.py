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

from spendle.accounts.adapters.insights import ReadableTransactionsForTheInsights
from spendle.categories.adapters import tables
from spendle.categories.adapters.defaults import SqlSetupCategories
from spendle.categories.domain.categories import CategoryColor, CategoryKind
from spendle.identity.adapters import tables as identity_tables
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.insights.adapters.database import create_database
from spendle.insights.application.ports import Database, Insights
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.insights import readable_bills_for_the_insights, the_last_sync

NOW = datetime(2026, 12, 16, 13, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@asynccontextmanager
async def the_database(database: TestDatabase) -> AsyncIterator[Database]:
    """`INS-R20`: this area's database, with the categories area's reader handed in."""
    async with the_last_sync(database) as last_sync:
        made = create_database(
            database.url,
            trail=SqlAuditTrail,
            fees_categories=SqlSetupCategories,
            readable_transactions=ReadableTransactionsForTheInsights,
            readable_bills=readable_bills_for_the_insights,
            last_sync=last_sync,
            clock=the_clock(),
        )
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


def the_clock() -> FixedClock:
    """The folder's clock, which is what mints an evidence row an id (`SPD-R05`)."""
    return FixedClock.at(2026, 12, 16, 8, 0, time_zone="America/New_York")


@pytest.mark.anyio
async def test_SPD_R26_a_transaction_hands_over_this_areas_own_store(
    database: TestDatabase,
) -> None:
    """`SPD-R26`, `INS-R11`: the run's own store, built on the transaction it is given.

    A run does both its readings of this area's rows inside one transaction of this area's own
    database: `known_of_household` before the rules are asked and `save` after them. So the same
    place that hands over `CAT-R37`'s reader has to hand over the store, or the run would have to
    open a connection nobody gave it. This proves the one it is handed is a real store over the
    real tables: a household that has never had a run holds no insight, and the read says so with
    no row of its own, because a store built anywhere but this connection would not answer at all.
    """
    household_id, _ = await a_household_with_fees(database)

    async with the_database(database) as made, made.repositories() as repositories:
        assert isinstance(repositories.insights, Insights)
        known = await repositories.insights.known_of_household(household_id)

    assert known == []
