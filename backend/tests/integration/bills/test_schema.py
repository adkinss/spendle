"""The bills schema and the rules it makes impossible to break: slice 5.2 of `PLAN.md`.

The database is the real one — these tests are handed a database the real migrations built — and
every row is written through the area's own metadata, which is what the repositories use. A
migration that drifts from `spendle.bills.adapters.tables` fails this file.

Four of `005`'s rules belong to the schema rather than to a rule in Python, and they are held here
where no later code can write around them:

- `BIL-R07`: one candidate per merchant, account and cadence, whatever a run writes — the
  uniqueness that makes a repeated run leave one row rather than many;
- `BIL-R10`, `BIL-R13`: the words of a kind, a state and a cadence, and the amount a bill expects,
  so no other value can be stored however it arrives;
- `BIL-R12`: one dismissal per merchant, account and cadence, which is what makes restoring by
  hand one act rather than a second record;
- `BIL-R29` with `BIL-R16`: a bill falls due once on a date, so an occurrence is one row per date.

**The keys that leave this area are the migration's.** `bills`, `bill_occurrences`,
`bill_candidates`, `bill_dismissals` and `bill_price_history` point at `households`, `members` and
`accounts` (the identity and accounts areas), at `categories` (`004`) and at `transactions`: a
`ForeignKey` to another area's metadata cannot be resolved without importing that area, which
`PLAN.md` section 3 forbids (`tests/unit/test_layering.py`). Those columns are declared without a
key and `FOREIGN_KEYS` is the list the migration creates; this file reads the database's own
catalogue back against it, so a missing or a stray key fails here rather than in an act.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.bills.adapters import tables
from spendle.categories.adapters import tables as category_tables
from spendle.identity.adapters import tables as identity_tables
from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_support
from tests.support import categories as categories_support
from tests.support import identity
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
# The six tables by name, so a helper can count or read one without building SQL from a string.
TABLES: dict[str, sa.Table] = {
    "bills": tables.bills,
    "bill_occurrences": tables.bill_occurrences,
    "bill_candidates": tables.bill_candidates,
    "bill_dismissals": tables.bill_dismissals,
    "bill_price_history": tables.bill_price_history,
    # Slice 5.4's revision: the pairs a member has unmatched (`BIL-R26`, `BIL-R27`).
    "bill_unmatches": tables.bill_unmatches,
}
# `TRUNCATE` and not `DELETE`, because it fires no row trigger — and the identity and accounts
# rows every bill points at are cleared with it, because each test makes its own household
# (`IDN-R01`).
TRUNCATE_ALL = sa.text(f"TRUNCATE TABLE {', '.join(sorted(TABLES))}, households, members CASCADE")


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(_truncate(database))


async def _truncate(database: TestDatabase) -> None:
    """Clear this area's tables and the rows of other areas' that they point at."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(TRUNCATE_ALL)


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends, so a key or a check can fire."""
    async with database.connect() as connection, connection.begin():
        yield connection


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


async def count_of(database: TestDatabase, table: str) -> int:
    """How many rows a table holds, counted by the database."""
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(TABLES[table]))
        return int(found.scalar_one())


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
    """Every foreign key these tables really carry, read from PostgreSQL's own catalogue."""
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


@dataclass(frozen=True)
class Arranged:
    """The rows of other areas that a bill points at, each made by its own area's support."""

    household_id: str
    member_id: str
    account_id: str
    category_id: str
    transaction_id: str


async def arranged(database: TestDatabase) -> Arranged:
    """A household, an Owner, an account, a category and one transaction to point rows at.

    Everything but the household is written through the area that owns it — the account and the
    transaction through `tests.support.accounts`, the category through `tests.support.categories`
    — because what a key here is held against is a row those areas made rather than one this file
    built to suit it.
    """
    async with committed(database) as connection:
        household_id = new_id()
        await connection.execute(
            sa.insert(identity_tables.households).values(
                id=household_id,
                name="The Smiths",
                currency="USD",
                time_zone="America/New_York",
                created_at=NOW,
            )
        )
    member_id = await identity.add_member(
        database, login_name="sam", created_at=NOW, role=Role.OWNER
    )
    account_id = await accounts_support.add_account(
        database, household_id=household_id, owner_member_id=member_id, name="Everyday Checking"
    )
    category_id = await categories_support.add_category(
        database, household_id=household_id, name="Subscriptions"
    )
    transaction_id = await accounts_support.add_transaction(
        database, account_id=account_id, amount_minor=-1599, description="NETFLIX"
    )
    return Arranged(
        household_id=household_id,
        member_id=member_id,
        account_id=account_id,
        category_id=category_id,
        transaction_id=transaction_id,
    )


def bill_values(held: Arranged, **overrides: Any) -> dict[str, Any]:
    """What a bill row is made of (`BIL-R10`), so a test names only what it changes."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": held.household_id,
        "description": "NETFLIX",
        "kind": "BILL",
        "expected_amount_minor": -1599,
        "cadence": "MONTHLY",
        "next_due_date": date(2027, 1, 5),
        "account_id": held.account_id,
        "category_id": None,
        "match_text": "NETFLIX",
        "amount_tolerance_percent": 10,
        "state": "CONFIRMED",
        "candidate_id": None,
        "created_at": NOW,
        "created_by_member_id": held.member_id,
    }
    values.update(overrides)
    return values


def candidate_values(held: Arranged, **overrides: Any) -> dict[str, Any]:
    """What a candidate row is made of (`BIL-R07`), so a test names only what it changes."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": held.household_id,
        "merchant": "NETFLIX",
        "account_id": held.account_id,
        "cadence": "MONTHLY",
        "day": 5,
        "expected_amount_minor": -1599,
        "occurrences": 3,
        # `BIL-R16`: the group's most recent row, which its cadence steps forward from.
        "last_posted_date": date(2026, 12, 5),
        "first_seen_at": NOW,
        "last_seen_at": NOW,
    }
    values.update(overrides)
    return values


async def add_bill(database: TestDatabase, held: Arranged, **overrides: Any) -> str:
    """One bill, through this area's own metadata."""
    values = bill_values(held, **overrides)
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.bills).values(**values))
    return str(values["id"])


async def add_candidate(database: TestDatabase, held: Arranged, **overrides: Any) -> str:
    """One candidate, through this area's own metadata."""
    values = candidate_values(held, **overrides)
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.bill_candidates).values(**values))
    return str(values["id"])


@pytest.mark.anyio
async def test_each_table_holds_the_columns_the_area_declares(database: TestDatabase) -> None:
    """The application's view of the six tables against PostgreSQL's own, so neither drifts."""
    for table in sorted(TABLES):
        assert await columns_of(database, table) == set(TABLES[table].columns.keys()), table


@pytest.mark.anyio
async def test_the_keys_the_area_declares_are_the_ones_the_database_carries(
    database: TestDatabase,
) -> None:
    """`PLAN.md` section 3: an area's metadata may not name another area's table.

    The migration therefore writes the keys to `households`, `members`, `accounts`, `categories`
    and `transactions`, and `FOREIGN_KEYS` is the list they are read back against: a missing or a
    stray key fails here rather than in an act.
    """
    assert await foreign_keys_of(database) == set(tables.FOREIGN_KEYS)


@pytest.mark.anyio
async def test_BIL_R10_the_words_a_bill_may_hold_are_the_ones_the_requirement_names(
    database: TestDatabase,
) -> None:
    """`BIL-R10`, `BIL-R13`: two kinds, three states, five cadences, and nothing else.

    A sixth cadence is refused and no cadence at all is stored, which is `BIL-R13`'s one-off: the
    column is what tells a bill that repeats from one that does not.
    """
    held = await arranged(database)
    with pytest.raises(IntegrityError):
        await add_bill(database, held, kind="MEMBERSHIP")
    with pytest.raises(IntegrityError):
        await add_bill(database, held, state="CANCELLED")
    with pytest.raises(IntegrityError):
        await add_bill(database, held, cadence="DAILY")
    with pytest.raises(IntegrityError):
        await add_bill(database, held, expected_amount_minor=0)
    with pytest.raises(IntegrityError):
        await add_bill(database, held, amount_tolerance_percent=101)
    with pytest.raises(IntegrityError):
        await add_bill(database, held, description="   ")

    await add_bill(database, held, cadence=None, next_due_date=date(2027, 2, 1))
    assert await count_of(database, "bills") == 1, "only the one-off was stored"


@pytest.mark.anyio
async def test_BIL_R07_one_candidate_per_merchant_account_and_cadence(
    database: TestDatabase,
) -> None:
    """`BIL-R07`: the key a repeated run leans on, so one row is all a run can leave.

    A second run of the same group writes the row it already found — which is the store's own act
    — and a candidate of another cadence beside it is a row of its own, which is what makes the
    key those three facts rather than the merchant alone.
    """
    held = await arranged(database)
    await add_candidate(database, held)
    with pytest.raises(IntegrityError):
        await add_candidate(database, held)
    with pytest.raises(IntegrityError):
        await add_candidate(database, held, occurrences=1)

    await add_candidate(database, held, cadence="ANNUAL", day=None)
    await add_candidate(database, held, merchant="SPOTIFY")
    assert await count_of(database, "bill_candidates") == 3


@pytest.mark.anyio
async def test_BIL_R12_one_dismissal_per_merchant_and_account(
    database: TestDatabase,
) -> None:
    """`BIL-R12`: one dismissal per merchant, account and cadence, so a second moves the row.

    A restore is a fact about that row — who ended it and when, both or neither — which is what
    makes "restore it by hand at any time" one act over one row.
    """
    held = await arranged(database)
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": held.household_id,
        "merchant": "NETFLIX",
        "account_id": held.account_id,
        "cadence": "MONTHLY",
        "dismissed_by_member_id": held.member_id,
        "dismissed_at": NOW,
        "restored_by_member_id": None,
        "restored_at": None,
    }
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.bill_dismissals).values(**values))

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.insert(tables.bill_dismissals).values({**values, "id": new_id()})
            )
    with pytest.raises(IntegrityError):
        # A restore is one act of one member at one instant, and neither half stands alone.
        async with committed(database) as connection:
            await connection.execute(
                sa.insert(tables.bill_dismissals).values(
                    {**values, "id": new_id(), "cadence": "ANNUAL", "restored_at": NOW}
                )
            )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.insert(tables.bill_dismissals).values(
                    {
                        **values,
                        "id": new_id(),
                        "cadence": "WEEKLY",
                        "restored_at": datetime(2026, 11, 30, 12, 0, tzinfo=UTC),
                        "restored_by_member_id": held.member_id,
                    }
                )
            )
    assert await count_of(database, "bill_dismissals") == 1


@pytest.mark.anyio
async def test_BIL_R27_one_refusal_per_bill_and_transaction(database: TestDatabase) -> None:
    """`BIL-R27`: one refusal per pair, so unlinking the same pair again moves that row.

    A member who unlinks a pair, links it again by hand (`BIL-R26`) and unlinks it once more has
    refused it twice, and what the pair's own row holds is the later act. The same transaction
    refused by another bill is a second pair rather than a second refusal of the same one, which is
    what makes `BIL-R27` a fact about one bill and one transaction.
    """
    held = await arranged(database)
    bill_id = await add_bill(database, held)
    another_bill_id = await add_bill(database, held, description="SPOTIFY", match_text="SPOTIFY")
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": held.household_id,
        "bill_id": bill_id,
        "transaction_id": held.transaction_id,
        "unmatched_by_member_id": held.member_id,
        "unmatched_at": NOW,
    }
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.bill_unmatches).values(**values))

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.insert(tables.bill_unmatches).values({**values, "id": new_id()})
            )
    async with committed(database) as connection:
        await connection.execute(
            sa.insert(tables.bill_unmatches).values(
                {**values, "id": new_id(), "bill_id": another_bill_id}
            )
        )
    assert await count_of(database, "bill_unmatches") == 2


@pytest.mark.anyio
async def test_BIL_R16_a_bill_falls_due_once_on_a_date(database: TestDatabase) -> None:
    """`BIL-R16` with `BIL-R29`: one occurrence per date per bill, and the bill cannot lose one.

    A bill that fell due twice on one day would be one date counted twice in the forecast and in
    the upcoming list (slice 5.5), so the key makes that impossible rather than unlikely. The
    bill's own key is `RESTRICT`: nothing in `005` deletes a bill, and a delete that forgot an
    occurrence would then fail loudly rather than leave one behind.
    """
    held = await arranged(database)
    bill_id = await add_bill(database, held)
    occurrence: dict[str, Any] = {
        "id": new_id(),
        "bill_id": bill_id,
        "due_date": date(2027, 1, 5),
        "expected_amount_minor": -1599,
        "paid_transaction_id": None,
        "skipped_at": None,
        "skipped_by_member_id": None,
        "created_at": NOW,
    }
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.bill_occurrences).values(**occurrence))

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.insert(tables.bill_occurrences).values({**occurrence, "id": new_id()})
            )
    with pytest.raises(IntegrityError):
        # A skipped occurrence is a member's act, so the two halves travel together (`BIL-R30`).
        async with committed(database) as connection:
            await connection.execute(
                sa.insert(tables.bill_occurrences).values(
                    {**occurrence, "id": new_id(), "due_date": date(2027, 2, 5), "skipped_at": NOW}
                )
            )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(sa.delete(tables.bills).where(tables.bills.c.id == bill_id))
    assert await count_of(database, "bill_occurrences") == 1


@pytest.mark.anyio
async def test_BIL_R34_a_price_entry_names_the_transaction_it_came_from(
    database: TestDatabase,
) -> None:
    """`BIL-R34`: the old amount, the new amount, the date and the transaction.

    `BIL-R35`'s acceptance is the two columns that may be filled later together or not at all —
    the same pair rule `BIL-R12`'s restore has, and for the same reason: a half of it is not a
    state either requirement names.
    """
    held = await arranged(database)
    bill_id = await add_bill(database, held)
    entry: dict[str, Any] = {
        "id": new_id(),
        "household_id": held.household_id,
        "bill_id": bill_id,
        "previous_amount_minor": -1599,
        "new_amount_minor": -1800,
        "changed_on": date(2026, 12, 6),
        "transaction_id": held.transaction_id,
        "recorded_at": NOW,
        "accepted_at": None,
        "accepted_by_member_id": None,
    }
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.bill_price_history).values(**entry))

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.insert(tables.bill_price_history).values(
                    {**entry, "id": new_id(), "previous_amount_minor": 0}
                )
            )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.insert(tables.bill_price_history).values(
                    {**entry, "id": new_id(), "accepted_at": NOW}
                )
            )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.insert(tables.bill_price_history).values(
                    {**entry, "id": new_id(), "accepted_by_member_id": held.member_id}
                )
            )
    assert await count_of(database, "bill_price_history") == 1


@pytest.mark.anyio
async def test_BIL_R10_a_bill_that_came_from_a_candidate_cannot_lose_it(
    database: TestDatabase,
) -> None:
    """`BIL-R10`: "the candidate it came from when it came from one" — held, not merely intended.

    The candidate is a row this area keeps, and the key refuses its delete while a bill names it.
    The act that dismisses a candidate refuses one a bill already came from, so the key is the
    second half of that refusal rather than a failure a route would have to explain (`SPD-R27`).
    """
    held = await arranged(database)
    candidate_id = await add_candidate(database, held)
    await add_bill(database, held, candidate_id=candidate_id)

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.delete(tables.bill_candidates).where(tables.bill_candidates.c.id == candidate_id)
            )
    assert await count_of(database, "bill_candidates") == 1


@pytest.mark.anyio
async def test_BIL_R10_the_category_key_refuses_a_delete_a_move_did_not_take_with_it(
    database: TestDatabase,
) -> None:
    """`BIL-R10`, `CAT-R08`: a bill's category is optional, and the key is what makes a move happen.

    This is Reading A of `docs/amendments/005-bills-and-a-category-delete.md`, chosen by the user on
    2026-12-08, and it **replaces this test's earlier reading**: the key was `ON DELETE SET NULL`,
    which cleared the column, and it is `RESTRICT` now, like every other key in this area. So the
    statement a forgotten move would make fails rather than quietly uncategorizing a bill. The act
    itself is tested where it lives — `test_CAT_S37_…` in the categories area's own file drives a
    real delete and reads the bill back — and `BIL-R28` is why the bill stays either way: nothing
    but a member's own act takes a bill away.
    """
    held = await arranged(database)
    bill_id = await add_bill(database, held, category_id=held.category_id)

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.delete(category_tables.categories).where(
                    category_tables.categories.c.id == held.category_id
                )
            )

    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(tables.bills).where(tables.bills.c.id == bill_id)
        )
        row = found.mappings().one()
        held_categories = await connection.execute(
            sa.select(sa.func.count())
            .select_from(category_tables.categories)
            .where(category_tables.categories.c.id == held.category_id)
        )
    assert int(held_categories.scalar_one()) == 1, "the category is still there"
    assert str(row["category_id"]) == held.category_id, "and the bill still names it"
