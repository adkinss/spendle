"""The categories schema and the rules it makes impossible to break: slice 4.2 of `PLAN.md`.

The database is the real one — these tests are handed a database made by the real migrations — and
every row is written through the area's own metadata, which is what the repositories use. A
migration that drifts from `spendle.categories.adapters.tables` fails this file.

Five of `004`'s rules belong to the schema rather than to a rule in Python, and they are held here
where no later code can write around them:

- `CAT-R02`: a name unique in the household without regard to case and across both kinds. The
  comparison is a generated column, `lower(btrim(name))`, and the uniqueness is a key over it, so
  `"Groceries"` and `"groceries"` cannot both be stored whatever writes them.
- `CAT-R04`: at most a hundred categories to a household. The count is a deferred constraint
  trigger, because it is a fact about a group of rows rather than the row just written — and
  deferring it is what lets one commit delete a category and make another.
- `CAT-R05`: a colour from the project's chart palette, and two categories may share one.
- `CAT-R07`: a kind settled when the category is made. A `BEFORE UPDATE` trigger refuses a change of
  one, which makes "its kind never changes" a fact about the schema rather than about the code that
  happens not to offer the act.
- `CAT-R08`: a transaction, a split part and a rule point at a category by a key that refuses the
  delete of a row they still name (`ON DELETE RESTRICT`). The act is to move them, then delete, so
  the key is what makes a forgotten move fail loudly rather than quietly.
- `CAT-R12`: a priority unique in the household, and at least one condition on every rule. The rules
  themselves are slice 4.3's; what is here is the shape they will be written into.

The keys to `households`, `members` and `accounts` leave this area, so the migration writes them and
`FOREIGN_KEYS` in `spendle.categories.adapters.tables` is the list this file reads back from
PostgreSQL's own catalogue. The two keys this slice adds to another area's tables —
`transactions.category_id` and `transaction_splits.category_id` — are listed and checked the same
way by that area's `tests/integration/accounts/test_schema.py`.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from typing import Any

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables as account_tables
from spendle.categories.adapters import tables
from spendle.identity.adapters import tables as identity_tables
from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_support
from tests.support import identity
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
# The two tables by name, so a helper can count or clear one without building SQL from a string.
TABLES: dict[str, sa.Table] = {
    "categories": tables.categories,
    "category_rules": tables.category_rules,
    # Slice 4.4's revision: what an application of a rule changed (`CAT-R20`, `CAT-R21`).
    "rule_application_changes": tables.rule_application_changes,
}
# `TRUNCATE` and not `DELETE`: it fires no row trigger, so clearing the tables does not run the
# uniqueness of `CAT-R02` or the count of `CAT-R04`. The identity rows every category points at are
# cleared with them, because each test makes its own household.
TRUNCATE_ALL = sa.text(f"TRUNCATE TABLE {', '.join(sorted(TABLES))}, households, members CASCADE")


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(_truncate(database))


async def _truncate(database: TestDatabase) -> None:
    """Clear this area's tables and the identity rows they point at."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(TRUNCATE_ALL)


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends.

    The count of `CAT-R04` is a deferred constraint trigger, so it fires at that commit rather than
    at the statement that looked wrong, which is what `CAT-R08`'s move-then-delete needs.
    """
    async with database.connect() as connection, connection.begin():
        yield connection


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


async def add_household(connection: AsyncConnection, **overrides: Any) -> str:
    """The household a category belongs to (`IDN-R02`), through the identity area's table."""
    values: dict[str, Any] = {
        "id": new_id(),
        "name": "The Smiths",
        "currency": "USD",
        "time_zone": "America/New_York",
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(identity_tables.households).values(**values))
    return str(values["id"])


async def add_category(connection: AsyncConnection, household_id: str, **overrides: Any) -> str:
    """A category — `CAT-R01`'s record — or one with the fields a test changes."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "name": "Groceries",
        "kind": "EXPENSE",
        "color": "chart-3",
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.categories).values(**values))
    return str(values["id"])


async def add_rule(
    connection: AsyncConnection, household_id: str, category_id: str, **overrides: Any
) -> str:
    """A rule — `CAT-R12`'s record — or one with the fields a test changes."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "category_id": category_id,
        "priority": 10,
        "state": "ACTIVE",
        "description_test": "CONTAINS",
        "description_value": "WHOLE FOODS",
        "payee_test": None,
        "payee_value": None,
        "amount_min_minor": None,
        "amount_max_minor": None,
        "account_id": None,
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.category_rules).values(**values))
    return str(values["id"])


async def count_of(database: TestDatabase, table: str) -> int:
    """How many rows a table holds, counted by the database."""
    counted = TABLES[table]
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(counted))
        return int(found.scalar_one())


async def a_household_with_an_account(database: TestDatabase) -> tuple[str, str]:
    """A household, its Founder and one account (`ACC-R01`), for the rows a category is named by.

    The account and the member behind it are written through their own areas' support, and the
    transaction a test then writes is the accounts area's own table: what a category's key is held
    against is a row that area made, not a row this file built to suit it.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
    founder_id = await identity.add_member(
        database, login_name="sam", created_at=NOW, role=Role.OWNER
    )
    account_id = await accounts_support.add_account(
        database, household_id=household_id, owner_member_id=founder_id
    )
    return household_id, account_id


async def add_transaction(
    connection: AsyncConnection, household_id: str, account_id: str, **overrides: Any
) -> str:
    """A stored transaction — `ACC-R18`'s record — or one with the fields a test changes."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "account_id": account_id,
        "posted_date": date(2026, 11, 20),
        "amount_minor": -2500,
        "description": "Whole Foods Mkt 104",
        "payee": None,
        "note": None,
        "category_id": None,
        "origin": "SYNC",
        "source_id": f"fitid-{uuid.uuid4().hex[:8]}",
        "fingerprint": None,
        "excluded_from_reports": False,
        "created_at": NOW,
        "deleted_at": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(account_tables.transactions).values(**values))
    return str(values["id"])


async def add_split(
    connection: AsyncConnection, transaction_id: str, category_id: str, amount_minor: int
) -> str:
    """One part of a split (`ACC-R31`)."""
    split_id = new_id()
    await connection.execute(
        sa.insert(account_tables.transaction_splits).values(
            id=split_id,
            transaction_id=transaction_id,
            category_id=category_id,
            amount_minor=amount_minor,
        )
    )
    return split_id


async def a_split_naming(
    database: TestDatabase,
    *,
    household_id: str,
    account_id: str,
    amount: int,
    parts: list[tuple[str, int]],
) -> str:
    """A transaction and the parts it is split into, written in one commit (`ACC-R31`, `ACC-R32`).

    One commit is what the split rules are about: the parts and the whole are checked together, at
    the commit, so a helper that wrote them one at a time would be refused on the first part and
    would never reach the state a test is arranging.
    """
    async with committed(database) as connection:
        transaction_id = await add_transaction(
            connection, household_id, account_id, amount_minor=amount, source_id=None
        )
        for category_id, part in parts:
            await add_split(connection, transaction_id, category_id, part)
    return transaction_id


async def category_row(database: TestDatabase, category_id: str) -> dict[str, Any] | None:
    """One category as the database holds it, or nothing when it is gone (`CAT-R08`)."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(tables.categories).where(tables.categories.c.id == category_id)
        )
        row = found.mappings().first()
        return None if row is None else dict(row)


async def transaction_row(database: TestDatabase, transaction_id: str) -> dict[str, Any] | None:
    """One transaction as the database holds it (`ACC-R18`)."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(account_tables.transactions).where(
                account_tables.transactions.c.id == transaction_id
            )
        )
        row = found.mappings().first()
        return None if row is None else dict(row)


async def add_change(
    connection: AsyncConnection,
    *,
    household_id: str,
    rule_id: str,
    category_id: str,
    transaction_id: str,
    member_id: str,
    previous_category_id: str | None = None,
    **overrides: Any,
) -> str:
    """One row of an application of a rule (`CAT-R20`, `CAT-R21`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "application_id": new_id(),
        "household_id": household_id,
        "rule_id": rule_id,
        "category_id": category_id,
        "previous_category_id": previous_category_id,
        "transaction_id": transaction_id,
        "applied_by_member_id": member_id,
        "applied_at": NOW,
        "undone_at": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.rule_application_changes).values(**values))
    return str(values["id"])


async def columns_of(database: TestDatabase, table: str) -> set[str]:
    """The column names a table really has, read from PostgreSQL rather than from our metadata."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.text(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_name = :table AND table_schema = current_schema()"
            ),
            {"table": table},
        )
        return {str(row[0]) for row in found}


async def foreign_keys_of(database: TestDatabase) -> set[tuple[str, str, str, str]]:
    """Every foreign key this area's tables really carry, read from PostgreSQL's own catalogue.

    The metadata of an area cannot hold a reference to another area's table, so the keys to
    `households` and `accounts` live in the migration alone; this is what reads them back and makes
    a missing one fail here rather than in a route.
    """
    statement = sa.text(
        "SELECT c.conrelid::regclass::text AS held_by,"
        "       a.attname AS on_column,"
        "       c.confrelid::regclass::text || '.' || f.attname AS points_at,"
        "       CASE c.confdeltype"
        "         WHEN 'r' THEN 'RESTRICT' WHEN 'c' THEN 'CASCADE' WHEN 'n' THEN 'SET NULL'"
        "         WHEN 'd' THEN 'SET DEFAULT' ELSE 'NO ACTION' END AS on_delete"
        "  FROM pg_constraint c"
        "  JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]"
        "  JOIN pg_attribute f ON f.attrelid = c.confrelid AND f.attnum = c.confkey[1]"
        " WHERE c.contype = 'f' AND c.conrelid::regclass::text IN :tables"
    ).bindparams(sa.bindparam("tables", expanding=True))
    async with database.connect() as connection:
        found = await connection.execute(statement, {"tables": sorted(TABLES)})
        return {(str(row[0]), str(row[1]), str(row[2]), str(row[3])) for row in found}


@pytest.mark.anyio
async def test_CAT_R01_a_category_row_holds_exactly_the_facts_the_requirement_names(
    database: TestDatabase,
) -> None:
    """`CAT-R01`, `CAT-R37`: an id, the household, a name, a kind, a colour and a creation time.

    Nothing else is here, and in particular no fact belongs to a member: `CAT-R11` says every member
    reads the same set, and a column nothing could filter on is that rule written into the schema.
    `default_name` is the one column the user's amendment of 2026-12-03 added
    (`docs/amendments/004-the-name-setup-recorded.md`), and it is here because `CAT-R37` names it.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        category_id = await add_category(connection, household_id, name="Groceries")

    held = await category_row(database, category_id)
    assert held is not None
    assert set(held) == {
        "id",
        "household_id",
        "name",
        "name_key",
        "kind",
        "color",
        "created_at",
        "default_name",
    }
    assert held["default_name"] is None, "a category a member made records no name setup gave it"
    assert str(held["household_id"]) == household_id
    assert (held["name"], held["kind"], held["color"], held["created_at"]) == (
        "Groceries",
        "EXPENSE",
        "chart-3",
        NOW,
    )
    # `CAT-R02`'s comparison is the row's own: the key is the name folded, and nothing reads it.
    assert held["name_key"] == "groceries"
    assert not {"member_id", "owner_member_id", "visibility"} & set(held)


@pytest.mark.anyio
async def test_CAT_R02_a_name_is_unique_without_regard_to_case_and_across_both_kinds(
    database: TestDatabase,
) -> None:
    """`CAT-R02`: `"groceries"` is `"Groceries"`, and an income category holds it just the same.

    The household is part of the key, but only one household can exist (`IDN-R01`), so the
    cross-household half of the rule is a fact about the key rather than a state a test can arrange.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        await add_category(connection, household_id, name="Groceries")

    for taken in ("groceries", "GROCERIES", "gRoCeRiEs", "Groceries"):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_category(connection, household_id, name=taken)

    # The other kind is no escape: `CAT-R02` compares the name, not the name and the kind.
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_category(connection, household_id, name="Groceries", kind="INCOME")
    assert await count_of(database, "categories") == 1


@pytest.mark.anyio
async def test_CAT_R02_a_name_is_one_to_forty_characters_and_is_stored_as_it_is_compared(
    database: TestDatabase,
) -> None:
    """`CAT-R02`, with slice 2.2's lesson: a padded name is not a name.

    `btrim` on its own trims spaces, and the domain strips every kind of whitespace, so the check
    names the others too: a name of a tab is refused as the blank it is (`0004`'s own note).
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)

    for shape in ("", " ", "\t", "  Groceries", "Groceries  ", "GROCERIES\n", "n" * 41):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_category(connection, household_id, name=shape)

    async with committed(database) as connection:
        shortest = await add_category(connection, household_id, name="n")
        longest = await add_category(connection, household_id, name="n" * 40)
    assert await count_of(database, "categories") == 2
    read_back = await category_row(database, shortest)
    assert read_back is not None
    assert read_back["name"] == "n"
    at_the_limit = await category_row(database, longest)
    assert at_the_limit is not None
    assert len(str(at_the_limit["name"])) == 40


@pytest.mark.anyio
async def test_CAT_R05_a_colour_comes_from_the_palette_and_two_categories_may_share_one(
    database: TestDatabase,
) -> None:
    """`CAT-R05`: the eight slots and nothing else, and a shared colour is not a refusal."""
    async with committed(database) as connection:
        household_id = await add_household(connection)
        for slot in ("chart-1", "chart-8"):
            await add_category(connection, household_id, name=f"A category in {slot}", color=slot)

    for outside in ("chart-9", "crimson", "#ff0000", "CHART-1", "chart_1", ""):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_category(connection, household_id, name="Another", color=outside)

    # Two of one colour: the set is fourteen and the palette is eight, so this has to be allowed.
    async with committed(database) as connection:
        await add_category(connection, household_id, name="Health", color="chart-1")
    assert await count_of(database, "categories") == 3


@pytest.mark.anyio
async def test_CAT_R07_a_kind_is_settled_when_the_category_is_made_and_cannot_be_changed(
    database: TestDatabase,
) -> None:
    """`CAT-R07`: an update that changes the kind is refused; a rename and a recolour are not."""
    async with committed(database) as connection:
        household_id = await add_household(connection)
        groceries = await add_category(connection, household_id, name="Groceries")

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.update(tables.categories)
                .where(tables.categories.c.id == groceries)
                .values(kind="INCOME")
            )

    # The other half of the rule, and the reason it is about the kind rather than about updating:
    # `CAT-R06`'s rename and recolour are ordinary updates, and they leave the kind as it was.
    async with committed(database) as connection:
        await connection.execute(
            sa.update(tables.categories)
            .where(tables.categories.c.id == groceries)
            .values(name="Food", color="chart-4")
        )
    assert await count_of(database, "categories") == 1
    held = await category_row(database, groceries)
    assert held is not None
    assert (held["name"], held["name_key"], held["color"], held["kind"]) == (
        "Food",
        "food",
        "chart-4",
        "EXPENSE",
    )


@pytest.mark.anyio
async def test_CAT_R04_a_household_holds_at_most_a_hundred_categories_whatever_writes_them(
    database: TestDatabase,
) -> None:
    """`CAT-R04`: the hundred-and-first is refused, and a delete beside a create is not one.

    The count is deferred, which is what makes the refusal about the household's state at the commit
    rather than about the statement that looked wrong: one commit may delete a category and make
    another, and the household is never a hundred and one at a moment anybody can see.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        held = [
            await add_category(connection, household_id, name=f"Category {number}")
            for number in range(100)
        ]
    assert await count_of(database, "categories") == 100

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_category(connection, household_id, name="The hundred and first")
    assert await count_of(database, "categories") == 100

    async with committed(database) as connection:
        await connection.execute(
            sa.delete(tables.categories).where(tables.categories.c.id == held[0])
        )
        await add_category(connection, household_id, name="Its replacement")
    assert await count_of(database, "categories") == 100


@pytest.mark.anyio
async def test_CAT_R12_a_rule_holds_its_priority_and_state_and_needs_at_least_one_condition(
    database: TestDatabase,
) -> None:
    """`CAT-R12`, `CAT-R13`: a category, a priority, one of two states, and a condition that exists.

    The conditions themselves are slice 4.3's; what this holds is that the table can carry each of
    `CAT-R13`'s four, and that a row with none of them is not a rule.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        groceries = await add_category(connection, household_id, name="Groceries")
        await add_rule(connection, household_id, groceries, priority=10)
        # An amount range and no description test: the four conditions are alternatives (`CAT-R13`).
        await add_rule(
            connection,
            household_id,
            groceries,
            priority=20,
            description_test=None,
            description_value=None,
            amount_min_minor=-5000,
            amount_max_minor=-1000,
        )
    assert await count_of(database, "category_rules") == 2

    refuses = (
        {"description_test": None, "description_value": None},
        {"state": "OFF"},
        {"description_test": "LOOKS_LIKE"},
        {"description_test": "CONTAINS", "description_value": None},
        {"description_test": None, "description_value": "WHOLE FOODS"},
        {"payee_test": "EQUALS", "payee_value": "   "},
        {"amount_min_minor": -1000, "amount_max_minor": -5000},
    )
    for refused in refuses:
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_rule(connection, household_id, groceries, priority=30, **refused)
    assert await count_of(database, "category_rules") == 2


@pytest.mark.anyio
async def test_CAT_R12_a_priority_is_unique_in_the_household(database: TestDatabase) -> None:
    """`CAT-R12`: two rules cannot share a priority, which is what makes `CAT-R15`'s order total.

    The priority is the household's rather than the category's: two rules for one category still
    need two priorities, which is the answer `CAT-S21`'s "the second is refused" depends on.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        groceries = await add_category(connection, household_id, name="Groceries")
        await add_rule(connection, household_id, groceries, priority=10)

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_rule(
                connection,
                household_id,
                groceries,
                priority=10,
                description_value="TRADER JOES",
            )

    async with committed(database) as connection:
        await add_rule(connection, household_id, groceries, priority=11)
    assert await count_of(database, "category_rules") == 2


@pytest.mark.anyio
async def test_CAT_R08_a_key_refuses_the_delete_of_a_category_a_row_still_names(
    database: TestDatabase,
) -> None:
    """`CAT-R08`: a transaction, a split part and a rule each hold the delete until they are moved.

    The act is to move them and then delete, in one commit (`SPD-R26`), and slice 4.2's store does
    exactly that. What is held here is the other half of the rule: the key refuses a delete that
    forgot to move something, so a category cannot go while a row still names it — which makes
    "nothing moved" a refusal rather than a quiet loss of the rows that pointed at it.
    """
    household_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        groceries = await add_category(connection, household_id, name="Groceries")
        dining = await add_category(connection, household_id, name="Dining")
        await add_rule(connection, household_id, groceries, priority=10)
        await add_transaction(connection, household_id, account_id, category_id=groceries)
    await a_split_naming(
        database,
        household_id=household_id,
        account_id=account_id,
        amount=-3000,
        parts=[(groceries, -2000), (dining, -1000)],
    )

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.delete(tables.categories).where(tables.categories.c.id == groceries)
            )
    assert await count_of(database, "categories") == 2

    # Moved first — every row that named it, in one commit — and then the delete is ordinary.
    async with committed(database) as connection:
        await connection.execute(
            sa.update(account_tables.transactions)
            .where(account_tables.transactions.c.category_id == groceries)
            .values(category_id=dining)
        )
        await connection.execute(
            sa.update(account_tables.transaction_splits)
            .where(account_tables.transaction_splits.c.category_id == groceries)
            .values(category_id=dining)
        )
        await connection.execute(
            sa.update(tables.category_rules)
            .where(tables.category_rules.c.category_id == groceries)
            .values(category_id=dining)
        )
        await connection.execute(
            sa.delete(tables.categories).where(tables.categories.c.id == groceries)
        )
    assert (await category_row(database, groceries)) is None
    assert await count_of(database, "categories") == 1


@pytest.mark.anyio
async def test_the_keys_the_area_declares_are_the_ones_the_database_carries(
    database: TestDatabase,
) -> None:
    """`PLAN.md` section 3: an area's metadata may not name another area's table.

    The migration therefore writes the keys to `households` and `accounts`, and `FOREIGN_KEYS` is
    the list they are read back against: a missing or a stray key fails here rather than in a route.
    """
    assert await foreign_keys_of(database) == set(tables.FOREIGN_KEYS)


@pytest.mark.anyio
async def test_each_table_holds_the_columns_the_area_declares(database: TestDatabase) -> None:
    """The application's view of the two tables against PostgreSQL's own, so neither drifts."""
    for table in sorted(TABLES):
        assert await columns_of(database, table) == set(TABLES[table].columns.keys()), table


@pytest.mark.anyio
async def test_CAT_R36_a_category_source_is_one_of_three_and_carries_its_category(
    database: TestDatabase,
) -> None:
    """`CAT-R36`, held by `0012`'s two checks rather than by the code that writes the column.

    The first check is the three words, so a fourth cannot be stored whatever writes it. The second
    is the pair: `MEMBER` and `RULE` describe a category and only ever come with one, `REVIEWED`
    describes a decision to have none and only ever comes without, and no source at all is the row
    nothing has decided about yet — with or without a category, which is what a migration's own
    backfill met.
    """
    household_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        groceries = await add_category(connection, household_id)

    for source in ("MEMBER", "RULE"):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_transaction(connection, household_id, account_id, category_source=source)

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_transaction(
                connection,
                household_id,
                account_id,
                category_id=groceries,
                category_source="REVIEWED",
            )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_transaction(
                connection,
                household_id,
                account_id,
                category_id=groceries,
                category_source="A_MEMBER_SET_IT",
            )

    async with committed(database) as connection:
        by_a_member = await add_transaction(
            connection, household_id, account_id, category_id=groceries, category_source="MEMBER"
        )
        by_a_rule = await add_transaction(
            connection, household_id, account_id, category_id=groceries, category_source="RULE"
        )
        reviewed = await add_transaction(
            connection, household_id, account_id, category_source="REVIEWED"
        )
        nothing_yet = await add_transaction(
            connection, household_id, account_id, category_id=groceries
        )

    read_back = []
    for one in (by_a_member, by_a_rule, reviewed, nothing_yet):
        held = await transaction_row(database, one)
        assert held is not None
        read_back.append(held["category_source"])
    assert read_back == ["MEMBER", "RULE", "REVIEWED", None]


@pytest.mark.anyio
async def test_CAT_R21_one_application_records_one_row_per_transaction(
    database: TestDatabase,
) -> None:
    """`CAT-R20` with `SPD-R19`: an application's rows are one per transaction, however often asked.

    The key is over the application and the transaction together, so a second write of the same act
    is refused rather than recorded twice — which is what makes the undo restore each row once.
    """
    household_id, account_id = await a_household_with_an_account(database)
    sam = str((await identity.member_row(database, "sam"))["id"])
    async with committed(database) as connection:
        groceries = await add_category(connection, household_id)
        rule_id = await add_rule(connection, household_id, groceries)
        transaction_id = await add_transaction(connection, household_id, account_id)
        application_id = new_id()
        await add_change(
            connection,
            household_id=household_id,
            rule_id=rule_id,
            category_id=groceries,
            transaction_id=transaction_id,
            member_id=sam,
            application_id=application_id,
        )

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_change(
                connection,
                household_id=household_id,
                rule_id=rule_id,
                category_id=groceries,
                transaction_id=transaction_id,
                member_id=sam,
                application_id=application_id,
            )
    assert await count_of(database, "rule_application_changes") == 1

    # The undo's own instant cannot precede the act it undoes (`CAT-R21`).
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_change(
                connection,
                household_id=household_id,
                rule_id=rule_id,
                category_id=groceries,
                transaction_id=transaction_id,
                member_id=sam,
                undone_at=datetime(2026, 11, 30, 12, 0, tzinfo=UTC),
            )


@pytest.mark.anyio
async def test_CAT_R37_a_category_records_the_name_setup_gave_it_and_nothing_else_does(
    database: TestDatabase,
) -> None:
    """`CAT-R37`, held by `0016`'s check and its partial key rather than by the writer.

    The recorded name is a name when it is there — never a blank, never longer than `CAT-R02` allows
    — and null for every category setup did not make, which is every category a member adds. The key
    makes it one row per household per recorded name, and being partial is what lets the null rows
    exist side by side.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        groceries = await add_category(connection, household_id, name="Groceries")
        fees = await add_category(connection, household_id, name="Fees", default_name="Fees")

    for shape in ("", " ", "\t", "  Fees", "Fees  ", "F\r", "n" * 41):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_category(connection, household_id, name=shape, default_name=shape)

    # One row per household per recorded name: a second "Fees" cannot be stored, whoever writes it.
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_category(connection, household_id, name="Bank charges", default_name="Fees")

    # Nulls do not collide: a member-made category records nothing and may sit beside another one.
    async with committed(database) as connection:
        another = await add_category(connection, household_id, name="Holidays")
    assert another != groceries

    recorded = await category_row(database, fees)
    assert recorded is not None
    assert recorded["default_name"] == "Fees"
    plain = await category_row(database, groceries)
    assert plain is not None
    assert plain["default_name"] is None
