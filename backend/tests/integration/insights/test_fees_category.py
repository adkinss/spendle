"""The category `INS-R20` tracks, crossed from the categories area: `INS-R20`, `CAT-R37`.

`INS-R20` reads spending in "the "Fees" category that setup created (`CAT-R03`), tracked by that
category's id so renaming it keeps the rule working". Which row that is cannot be answered from the
name it has, because a member may rename it (`CAT-R02`) — so `CAT-R37` has setup record the name it
gave each row, and `spendle.categories.adapters.defaults.SqlSetupCategories` is the read of that
record, which is what this area's `spendle.insights.application.ports.TheFeesCategory` asks for.

**This slice added no production code, and that is stated rather than hidden.** The port was
declared and this adapter written in the earlier work of slice 7.3, and `find_by_default_name`'s
rename case is already proven in
`tests/integration/categories/test_setup_categories.py`, through the real API. What was not
proven is the rest of what `INS-R20` rests on: that a *deleted* category answers nothing, so the
rule stays silent; and that the lookup is by the name **setup recorded** rather than the name
the row has now, which is the whole reason `CAT-R37` records one. Those are proven here against
the real schema and the real adapter, and no fake stands in for either.

**So the tests cannot fail for a missing-module reason, and their teeth are shown by breaking the
read.** A test that passes the first time it runs proves less than one that was seen to fail, so the
adapter's two filters were each removed in turn and these tests were watched to fail — recorded in
`PLAN.md` as `slice-7-3l-mutation` — and then put back. What each test bites on is named in it.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.categories.adapters import tables
from spendle.categories.adapters.defaults import SqlSetupCategories
from spendle.categories.domain.categories import CategoryColor, CategoryKind
from spendle.identity.adapters import tables as identity_tables
from tests.support import identity
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 16, 13, 0, tzinfo=UTC)
#: `CAT-R03`, `INS-R20`: the one word `CAT-R37` records, and the only name setup wrote this under.
THE_RECORDED_NAME = "Fees"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


async def a_household(connection: AsyncConnection) -> str:
    """The one household of `IDN-R01`, which every category in a test points at."""
    household_id = str(uuid.uuid4())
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


async def add_category_row(connection: AsyncConnection, household_id: str, **overrides: Any) -> str:
    """A category as setup writes one (`CAT-R03`), with `default_name` recorded (`CAT-R37`)."""
    values: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "household_id": household_id,
        "name": THE_RECORDED_NAME,
        "kind": CategoryKind.EXPENSE.value,
        "color": CategoryColor.CHART_3.value,
        "created_at": NOW,
        "default_name": THE_RECORDED_NAME,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.categories).values(**values))
    return str(values["id"])


async def looked_up(connection: AsyncConnection, household_id: str) -> tuple[str, str] | None:
    """`INS-R20`'s question, asked of the real adapter over the real schema."""
    return await SqlSetupCategories(connection).find_by_default_name(
        THE_RECORDED_NAME, household_id=household_id
    )


@pytest.mark.anyio
async def test_INS_R20_the_setup_category_crosses_as_its_id_and_the_name_it_has(
    database: TestDatabase,
) -> None:
    """`INS-R20`, `CAT-R37`: two plain strings cross — the id the rule is tracked by, and the name.

    The id is what makes the rule keep working after a rename and the name is what a sentence calls
    the category, so both have to arrive; a read that answered a name alone would break the rule the
    first time a member renamed it. This bites on the id: a read that answered the name twice, or
    the row's `name_key`, fails here.
    """
    async with database.connect() as connection, connection.begin():
        household_id = await a_household(connection)
        fees = await add_category_row(connection, household_id)

    async with database.connect() as connection:
        found = await looked_up(connection, household_id)

    assert found == (fees, THE_RECORDED_NAME)


@pytest.mark.anyio
async def test_INS_R20_and_CAT_R37_a_rename_keeps_the_id_and_answers_the_new_name(
    database: TestDatabase,
) -> None:
    """`INS-R20`, `CAT-R02`, `CAT-R37`: the member's rename is the name, and the id is unmoved.

    `CAT-R02` lets a member rename the category, and `INS-R20` keeps the rule working through it, so
    what crosses after a rename is the same id with the name the member gave it.
    """
    async with database.connect() as connection, connection.begin():
        household_id = await a_household(connection)
        fees = await add_category_row(connection, household_id)

    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.update(tables.categories)
            .where(tables.categories.c.id == fees)
            .values(name="Bank charges")
        )

    async with database.connect() as connection:
        found = await looked_up(connection, household_id)

    assert found == (fees, "Bank charges")


@pytest.mark.anyio
async def test_INS_R20_a_deleted_category_crosses_as_nothing(
    database: TestDatabase,
) -> None:
    """`INS-R20`, `CAT-R08`: a deleted category answers nothing, which is the rule staying silent.

    "If that category is deleted, the rule SHALL stay silent" — and a category that is gone is not a
    row a read could answer with, so the silence is this `None` and there is no flag for a rule to
    read. This bites on the household filter's neighbour, the recorded name: a read that looked the
    row up by anything else, or that answered a row it had not found, fails here.
    """
    async with database.connect() as connection, connection.begin():
        household_id = await a_household(connection)
        fees = await add_category_row(connection, household_id)

    async with database.connect() as connection, connection.begin():
        await connection.execute(sa.delete(tables.categories).where(tables.categories.c.id == fees))

    async with database.connect() as connection:
        found = await looked_up(connection, household_id)

    assert found is None


@pytest.mark.anyio
async def test_INS_R20_and_CAT_R37_the_lookup_is_the_recorded_name_not_the_one_it_has_now(
    database: TestDatabase,
) -> None:
    """`INS-R20`, `CAT-R37`: the row setup made is found after a rename, and a new "Fees" is not it.

    The renamed setup category went on being the one `INS-R20` tracks — its `default_name` is still
    `Fees` — and the member then created a category *named* "Fees", which is a different row. A read
    that looked up the current name would answer the new category's id, would track the wrong row
    from then on, and would call the household's fees by another category's name. This is the test
    that bites hardest, because the wrong answer here is a plausible-looking pair of strings rather
    than a failure.
    """
    async with database.connect() as connection, connection.begin():
        household_id = await a_household(connection)
        fees = await add_category_row(connection, household_id)

    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.update(tables.categories)
            .where(tables.categories.c.id == fees)
            .values(name="Bank charges")
        )
        named_fees = await add_category_row(
            connection, household_id, name="Fees", default_name=None
        )

    async with database.connect() as connection:
        found = await looked_up(connection, household_id)

    assert named_fees != fees
    assert found == (fees, "Bank charges")


@pytest.mark.anyio
async def test_INS_R20_this_households_fees_are_the_only_ones_it_answers_with(
    database: TestDatabase,
) -> None:
    """`INS-R20`, `CAT-R11`: the household is part of the lookup, not a check afterwards.

    A household is a singleton (`IDN-R01`), so the second household here is one that does not
    exist — a row that is not there answers nothing, and a read that had dropped the household from
    its query would answer with the first household's fees instead of `None`.
    """
    async with database.connect() as connection, connection.begin():
        household_id = await a_household(connection)
        await add_category_row(connection, household_id)

    async with database.connect() as connection:
        theirs = await looked_up(connection, str(uuid.uuid4()))

    assert theirs is None
