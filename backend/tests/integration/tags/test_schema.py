"""The tags schema and the rules it makes impossible to break: slice 16.3 of `PLAN.md`.

The database is the real one — these tests are handed a database the real migrations made — and
every row is written through the area's own metadata, which is what the repositories will use. A
migration that drifts from `spendle.tags.adapters.tables` fails this file.

Four of `013`'s rules belong to the schema rather than to a rule in Python, and they are held
here where no later code can write around them:

- `TAG-R02`: a name unique in the household without regard to case. The comparison is a
  generated column, `lower(name)`, and the key over it is what makes `Horse` and `horse` one
  name.
- `TAG-R02`: the name's shape — one to thirty characters, the letters `A` to `Z` and `a` to `z`,
  the digits, the underscore, the dash and the space, and one space between two words. One check
  over the whole name, so a tab, a full stop or a name beginning or ending with a space cannot be
  stored whatever writes it.
- `TAG-R03`: a colour from the project's chart palette, and two tags may share one.
- `TAG-R09`: a transaction carries a tag at most once, which is the join table's own key.
- `TAG-R04`: a tag is tied to a category or to none at all, and the key to that category refuses
  the delete of one a tag still names (`ON DELETE RESTRICT`). `TAG-R18`'s act is to move the
  tags and then delete the category, so a forgotten move fails loudly rather than quietly taking
  the tags with it.

`TAG-R08`'s half of the same shape is here too: the key to a tag refuses the delete of one a
transaction still carries, so the act removes the rows and then the tag, in one commit
(`SPD-R26`).

Two counts are *not* among the rules held here. `TAG-R05`'s two hundred tags and `TAG-R09`'s
twenty to a transaction are refused by the acts — `check_room_for_another` in the domain, and
the read slice 16.5 writes — because the checklist for this slice names two constraints, and
neither count is one of them. A trigger could hold either, as `CAT-R04`'s does; that would be a
revision of its own.

The keys to `households`, `categories` and `transactions` leave this area, so the migration
writes them and `FOREIGN_KEYS` in `spendle.tags.adapters.tables` is the list this file reads
back from PostgreSQL's own catalogue.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables as account_tables
from spendle.categories.adapters import tables as category_tables
from spendle.identity.adapters import tables as identity_tables
from spendle.shared.domain.viewer import Role
from spendle.tags.adapters import tables
from tests.support import accounts as accounts_support
from tests.support import identity
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
#: The tags area's two tables by name, so a helper can count or clear one without building SQL
#: from a string.
TABLES: dict[str, sa.Table] = {
    "tags": tables.tags,
    "transaction_tags": tables.transaction_tags,
}
# `TRUNCATE` and not `DELETE`: it fires no row trigger and no check, so clearing the tables is
# about the rows a test wrote. The identity rows every tag points at go with them, because each
# test makes its own household, and PostgreSQL refuses to truncate a table another one still
# points at.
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

    A refused write is refused at the statement, and a test that means to arrange a state has to
    commit it: a connection that rolled back on the way out would leave the next test's rows
    alone rather than its own.
    """
    async with database.connect() as connection, connection.begin():
        yield connection


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


async def add_household(connection: AsyncConnection, **overrides: Any) -> str:
    """The household a tag belongs to (`IDN-R02`), through the identity area's table."""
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
    """A category — `CAT-R01`'s record — which a tag may be tied to (`TAG-R04`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "name": "Dining",
        "kind": "EXPENSE",
        "color": "chart-1",
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(category_tables.categories).values(**values))
    return str(values["id"])


async def add_tag(connection: AsyncConnection, household_id: str, **overrides: Any) -> str:
    """A tag — `TAG-R01`'s record — or one with the fields a test changes."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "name": "Takeout",
        "category_id": None,
        "color": "chart-3",
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.tags).values(**values))
    return str(values["id"])


async def add_transaction(
    connection: AsyncConnection, household_id: str, account_id: str, **overrides: Any
) -> str:
    """A stored transaction — `ACC-R18`'s record — which may carry tags (`TAG-R09`)."""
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


async def add_carrying(
    connection: AsyncConnection, transaction_id: str, tag_id: str, **overrides: Any
) -> None:
    """One row of the join: this transaction carries this tag (`TAG-R09`)."""
    values: dict[str, Any] = {
        "transaction_id": transaction_id,
        "tag_id": tag_id,
        "added_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.transaction_tags).values(**values))


async def count_of(database: TestDatabase, table: str) -> int:
    """How many rows a table holds, counted by the database."""
    counted = TABLES[table]
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(counted))
        return int(found.scalar_one())


async def a_household_with_an_account(database: TestDatabase) -> tuple[str, str]:
    """A household, its Founder and one account (`ACC-R01`), for the rows a tag is carried by.

    The account and the member behind it are written through their own areas' support, and the
    transaction a test then writes is the accounts area's own table: what a tag's key is held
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


async def tag_row(database: TestDatabase, tag_id: str) -> dict[str, Any] | None:
    """One tag as the database holds it, or nothing when it is gone (`TAG-R08`)."""
    async with database.connect() as connection:
        found = await connection.execute(sa.select(tables.tags).where(tables.tags.c.id == tag_id))
        row = found.mappings().first()
        return None if row is None else dict(row)


async def carrying_rows(database: TestDatabase, transaction_id: str) -> list[dict[str, Any]]:
    """The tags one transaction carries, in the order it was given them (`TAG-S11`).

    `added_at` is that order, and the tag's id settles two rows added in one instant, so the
    answer is one answer rather than whichever order PostgreSQL happened to return.
    """
    carried = tables.transaction_tags
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(carried)
            .where(carried.c.transaction_id == transaction_id)
            .order_by(carried.c.added_at, carried.c.tag_id)
        )
        return [dict(row) for row in found.mappings()]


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

    The metadata of an area cannot hold a reference to another area's table, so every key these
    two tables carry — to `households`, `categories` and `transactions` — lives in the migration
    alone; this is what reads them back and makes a missing one fail here rather than in a
    route.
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
async def test_TAG_R01_a_tag_row_holds_exactly_the_facts_the_requirement_names(
    database: TestDatabase,
) -> None:
    """`TAG-R01`: an id, the household, a name, a category or none, a colour and a creation
    time.

    Nothing else is here, and in particular no fact belongs to a member: `TAG-R06` says every
    member reads the same set, and a column nothing could filter on is that rule written into
    the schema.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        dining = await add_category(connection, household_id, name="Dining")
        tag_id = await add_tag(connection, household_id, name="Takeout", category_id=dining)

    held = await tag_row(database, tag_id)
    assert held is not None
    assert set(held) == {
        "id",
        "household_id",
        "name",
        "name_key",
        "category_id",
        "color",
        "created_at",
    }
    assert str(held["household_id"]) == household_id
    assert (held["name"], held["color"], held["created_at"]) == ("Takeout", "chart-3", NOW)
    assert str(held["category_id"]) == dining
    # `TAG-R02`'s comparison is the row's own: the key is the name folded, and nothing reads it.
    assert held["name_key"] == "takeout"
    assert not {"member_id", "owner_member_id", "visibility", "created_by_member_id"} & set(held)


@pytest.mark.anyio
async def test_TAG_R02_a_name_is_unique_in_the_household_without_regard_to_case(
    database: TestDatabase,
) -> None:
    """`TAG-R02`: `Horse` is `horse`, and the comparison spans the whole set.

    The household is part of the key, but only one household can exist (`IDN-R01`), so the
    cross-household half of the rule is a fact about the key rather than a state a test can
    arrange.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        dining = await add_category(connection, household_id, name="Dining")
        await add_tag(connection, household_id, name="horse")

    for taken in ("horse", "HORSE", "Horse", "hOrSe"):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_tag(connection, household_id, name=taken)

    # A tag tied to a category holds its name against a global one, and the other way round: the
    # set is one set (`TAG-R02`, `TAG-R13`).
    for scope in (dining, None):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_tag(connection, household_id, name="Horse", category_id=scope)

    assert await count_of(database, "tags") == 1

    # A name that is not the same name is another tag: the comparison is the whole name.
    async with committed(database) as connection:
        await add_tag(connection, household_id, name="horse-2")
        await add_tag(connection, household_id, name="horse_2")
    assert await count_of(database, "tags") == 3


@pytest.mark.anyio
async def test_TAG_R02_a_name_holds_one_to_thirty_of_the_five_kinds(
    database: TestDatabase,
) -> None:
    """`TAG-R02`: letters, digits, the underscore, the dash and the space, and one to thirty of
    them, with one space between two words.

    The check is one pattern over the whole name rather than a list of characters to refuse, so a
    name holding anything else — a tab, a full stop, a newline — cannot be stored whatever writes
    it; two spaces in a row are refused the same way, and so is a name that begins or ends with the
    one space it is allowed.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        shortest = await add_tag(connection, household_id, name="h")
        longest = await add_tag(connection, household_id, name="n" * 30)
        four_kinds = await add_tag(connection, household_id, name="Takeout_2-night")
        spaced = await add_tag(connection, household_id, name="Take out")
        spaced_at_the_limit = await add_tag(
            connection, household_id, name="n" * 14 + " " + "n" * 15
        )

    for shape in (
        "",
        " ",
        "\t",
        "horse!",
        "horse.",
        "h" * 31,
        "Horse\n",
        "h_or-se!",
        "horse  2",
        "Horse ",
        " Horse",
    ):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_tag(connection, household_id, name=shape)
    assert await count_of(database, "tags") == 5

    read_back = await tag_row(database, shortest)
    assert read_back is not None
    assert read_back["name"] == "h"
    at_the_limit = await tag_row(database, longest)
    assert at_the_limit is not None
    assert len(str(at_the_limit["name"])) == 30
    all_four = await tag_row(database, four_kinds)
    assert all_four is not None
    assert all_four["name"] == "Takeout_2-night"
    # A name holding one space is stored as it was written, and it is what the key folds: the row
    # is `TAG-R02`'s second half, which the key over `name_key` holds.
    held_spaced = await tag_row(database, spaced)
    assert held_spaced is not None
    assert (held_spaced["name"], held_spaced["name_key"]) == ("Take out", "take out")
    held_long = await tag_row(database, spaced_at_the_limit)
    assert held_long is not None
    assert held_long["name"] == "n" * 14 + " " + "n" * 15
    assert len(str(held_long["name"])) == 30


@pytest.mark.anyio
async def test_TAG_R03_a_colour_comes_from_the_palette_and_two_tags_may_share_one(
    database: TestDatabase,
) -> None:
    """`TAG-R03`: the eight slots and nothing else, and a shared colour is not a refusal."""
    async with committed(database) as connection:
        household_id = await add_household(connection)
        for slot in ("chart-1", "chart-8"):
            await add_tag(connection, household_id, name=f"Tag_in_{slot}", color=slot)

    for outside in ("chart-9", "crimson", "#ff0000", "CHART-1", "chart_1", ""):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_tag(connection, household_id, name="Another", color=outside)

    # Two of one colour: the set is two hundred and the palette is eight, so this has to be
    # allowed.
    async with committed(database) as connection:
        await add_tag(connection, household_id, name="Horse", color="chart-1")
    assert await count_of(database, "tags") == 3


@pytest.mark.anyio
async def test_TAG_R04_a_tag_names_a_category_or_nothing_at_all(database: TestDatabase) -> None:
    """`TAG-R04`: the scope is one category or none, and a category that is not there is
    refused.

    That the category belongs to the tag's own household is not held here, and cannot be: the
    key is over the category's id alone, so the schema knows the category is a real one and the
    act is what knows whose it is (`TAG-R04`). What is held is the shape of the scope — a real
    category, or an empty column for a global tag.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        dining = await add_category(connection, household_id, name="Dining")
        global_tag = await add_tag(connection, household_id, name="Horse")
        tied = await add_tag(connection, household_id, name="Takeout", category_id=dining)

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_tag(connection, household_id, name="Orphan", category_id=new_id())
    assert await count_of(database, "tags") == 2

    held_global = await tag_row(database, global_tag)
    assert held_global is not None
    assert held_global["category_id"] is None, "a global tag is tied to nothing"
    held_tied = await tag_row(database, tied)
    assert held_tied is not None
    assert str(held_tied["category_id"]) == dining


@pytest.mark.anyio
async def test_TAG_R04_a_key_refuses_the_delete_of_a_category_a_tag_still_names(
    database: TestDatabase,
) -> None:
    """`TAG-R04` with `TAG-R18`: the tags are moved first, and then the category goes.

    The act of `TAG-R18` is to move every tag tied to the category to the delete's target, or to
    make it global, and then to remove the category — in one commit (`SPD-R26`). What is held
    here is the other half of the rule: the key refuses a delete that forgot to move them, so a
    category cannot go while a tag still names it. Without that, a forgotten move would quietly
    take the tags with it and every transaction carrying one would lose it.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        dining = await add_category(connection, household_id, name="Dining")
        groceries = await add_category(connection, household_id, name="Groceries")
        takeout = await add_tag(connection, household_id, name="Takeout", category_id=dining)

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.delete(category_tables.categories).where(
                    category_tables.categories.c.id == dining
                )
            )
    assert await count_of(database, "tags") == 1

    # Moved first — every tag that named it, in one commit — and then the delete is ordinary.
    async with committed(database) as connection:
        await connection.execute(
            sa.update(tables.tags)
            .where(tables.tags.c.category_id == dining)
            .values(category_id=groceries)
        )
        await connection.execute(
            sa.delete(category_tables.categories).where(category_tables.categories.c.id == dining)
        )
    moved = await tag_row(database, takeout)
    assert moved is not None
    assert str(moved["category_id"]) == groceries

    # The same act with uncategorized as its target makes the tag global (`TAG-R18`).
    async with committed(database) as connection:
        await connection.execute(
            sa.update(tables.tags)
            .where(tables.tags.c.category_id == groceries)
            .values(category_id=None)
        )
        await connection.execute(
            sa.delete(category_tables.categories).where(
                category_tables.categories.c.id == groceries
            )
        )
    global_now = await tag_row(database, takeout)
    assert global_now is not None
    assert global_now["category_id"] is None
    assert await count_of(database, "tags") == 1


@pytest.mark.anyio
async def test_TAG_R08_a_key_refuses_the_delete_of_a_tag_a_transaction_still_carries(
    database: TestDatabase,
) -> None:
    """`TAG-R08`: the carrying rows go first, and then the tag — in one commit (`SPD-R26`).

    The act of `TAG-R08` is to remove the tag from every transaction that carries it and then to
    remove the tag itself. The key is what makes the first half impossible to forget: a tag
    cannot go while a transaction still carries it, so a delete that skipped the removal is a
    failed statement rather than a tag quietly vanishing from three transactions nobody counted.
    """
    household_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        horse = await add_tag(connection, household_id, name="Horse")
        streaming = await add_tag(connection, household_id, name="Streaming")
        first = await add_transaction(connection, household_id, account_id)
        second = await add_transaction(connection, household_id, account_id)
        await add_carrying(connection, first, horse)
        await add_carrying(connection, second, horse)
        await add_carrying(connection, first, streaming)
    assert await count_of(database, "transaction_tags") == 3

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(sa.delete(tables.tags).where(tables.tags.c.id == horse))
    assert await count_of(database, "tags") == 2

    # Removed from every transaction that carried it, and then the tag: one commit, and the
    # other tag each transaction had is untouched.
    async with committed(database) as connection:
        await connection.execute(
            sa.delete(tables.transaction_tags).where(tables.transaction_tags.c.tag_id == horse)
        )
        await connection.execute(sa.delete(tables.tags).where(tables.tags.c.id == horse))
    assert (await tag_row(database, horse)) is None
    assert await count_of(database, "transaction_tags") == 1
    still_carried = await carrying_rows(database, first)
    assert [str(row["tag_id"]) for row in still_carried] == [streaming]


@pytest.mark.anyio
async def test_TAG_R09_a_transaction_carries_a_tag_at_most_once(database: TestDatabase) -> None:
    """`TAG-R09`: the pair is the record, so the same tag twice is refused rather than stored
    twice.

    `SPD-R19` says an act asked twice leaves one row, and the key over the transaction and the
    tag is where that is held: adding a tag a transaction already carries is refused here
    whatever writes it, so a read that counts a transaction's tags never counts one of them
    twice.
    """
    household_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        horse = await add_tag(connection, household_id, name="Horse")
        transaction_id = await add_transaction(connection, household_id, account_id)
        await add_carrying(connection, transaction_id, horse)

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_carrying(connection, transaction_id, horse)
    assert await count_of(database, "transaction_tags") == 1

    # The same tag on another transaction is the ordinary case, and so is another tag on this
    # one.
    async with committed(database) as connection:
        streaming = await add_tag(connection, household_id, name="Streaming")
        other = await add_transaction(connection, household_id, account_id)
        await add_carrying(connection, other, horse)
        await add_carrying(connection, transaction_id, streaming)
    assert await count_of(database, "transaction_tags") == 3


@pytest.mark.anyio
async def test_TAG_R09_the_order_a_transaction_was_given_its_tags_is_stored(
    database: TestDatabase,
) -> None:
    """`TAG-R09` with `TAG-S11`: the pills are in the order the tags were added, and that is
    stored.

    The order is a fact about the act rather than about the tag — a tag's name orders a picker
    (`TAG-R13`), and what a row carries is the order a member gave it — so the join carries the
    instant each one was added, and the read answers in that order whatever order the rows are
    stored in.
    """
    household_id, account_id = await a_household_with_an_account(database)
    later = NOW + timedelta(minutes=5)
    async with committed(database) as connection:
        horse = await add_tag(connection, household_id, name="Horse")
        streaming = await add_tag(connection, household_id, name="Streaming")
        transaction_id = await add_transaction(connection, household_id, account_id)
        # Written the other way round, so an answer that happened to be the insertion order
        # would not be the answer `TAG-S11` asks for.
        await add_carrying(connection, transaction_id, streaming, added_at=later)
        await add_carrying(connection, transaction_id, horse, added_at=NOW)

    carried = await carrying_rows(database, transaction_id)
    assert [str(row["tag_id"]) for row in carried] == [horse, streaming]
    assert [row["added_at"] for row in carried] == [NOW, later]


@pytest.mark.anyio
async def test_the_keys_the_area_declares_are_the_ones_the_database_carries(
    database: TestDatabase,
) -> None:
    """`PLAN.md` section 3: an area's metadata may not name another area's table.

    Every key these two tables carry leaves this area, so the migration writes all four and
    `FOREIGN_KEYS` is the list they are read back against: a missing or a stray key fails here
    rather than in a route.
    """
    assert await foreign_keys_of(database) == set(tables.FOREIGN_KEYS)


@pytest.mark.anyio
async def test_each_table_holds_the_columns_the_area_declares(database: TestDatabase) -> None:
    """The application's view of the two tables against PostgreSQL's own, so neither drifts."""
    for table in sorted(TABLES):
        assert await columns_of(database, table) == set(TABLES[table].columns.keys()), table
