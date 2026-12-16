"""The accounts schema and the rules it makes impossible to break: slice 2.2 of `PLAN.md`.
 The database is the real one: these tests are handed a database made by the real migrations,
and every row is written through `spendle.accounts.adapters.tables`, which is the metadata the
repositories will use. A migration that drifts from that metadata fails this file.
 Five rules of the spec belong to the schema rather than to a rule in Python, and these tests
hold them where no later code can write around them:
- `ACC-R03`: a name unique among the household's *active* accounts, compared without regard to
case.
  The comparison is a generated column and the uniqueness is a partial unique index over it, so
  an archived account keeps its history without keeping its name in the way of a new one
  (`ACC-R06`).
- `ACC-R14`: a linked account's balance is dated snapshots, and the one that counts is the
latest by
  *balance date* rather than the latest written. One snapshot per account per day makes "latest
  by balance date" a single row, and the rule that reads it is
  `spendle.accounts.domain.snapshots`.
- `ACC-R25`: a transaction is identified by its account and source id, or by its account and
  fingerprint. Two partial unique indexes make a second row with either pair impossible.
- `ACC-R31`, `ACC-R32`, `ACC-R33`: a split holds 2 to 20 parts, each with a non-zero amount, and the
  parts sum exactly to the transaction; and a transaction carries a category or a split, never both.
  The count, the sum and the exclusivity are deferred constraint triggers, so a transaction and its
  parts are written in one commit, a commit that leaves them disagreeing is refused, and the way
  `ACC-R33` clears one as the other is set is one commit's work as well.
- `ACC-R27`: two transactions in two accounts are linkable, and the link is one-to-one. A
deferred
  constraint trigger refuses a commit in which any transaction takes part in two links, which
  also lets a link be moved inside one transaction.
- `ACC-R72`, `ACC-R73`: a purchase and its funding are one link, and a row is an end of one link at
  most — of either kind, so the rule spans both link tables and a unique index cannot hold it. The
  type check `ACC-R02` gained with it (`WALLET`) is a check constraint, and the one-link rule is the
  same deferred constraint trigger as the transfer's, widened by `0028` to read both tables.
 The rows an account points at — the household and the member it belongs to — belong to the
identity area, so this file writes them through `spendle.identity.adapters.tables`. There is one
database and one schema behind both areas (`PLAN.md` section 3), and the foreign keys to those
two tables are the migration's: an area's own metadata cannot hold a reference to another area's
table without importing it, which the layering rule forbids (`tests/unit/test_layering.py`).
`FOREIGN_KEYS` in `spendle.accounts.adapters.tables` is that list, and a test below reads the
same keys back from PostgreSQL so a missing one fails here rather than in a route.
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

from spendle.accounts.adapters import tables
from spendle.accounts.domain.balances import current_balance
from spendle.accounts.domain.snapshots import BalanceSnapshot, current_linked_balance
from spendle.categories.adapters import tables as categories_tables
from spendle.identity.adapters import tables as identity_tables
from spendle.shared.domain.money import Money
from tests.support.database import TestDatabase

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
A_DAY = timedelta(days=1)
# `ACC-S14`'s two snapshots, and the order they are written in: the later date first, so "the latest
# balance date" and "the latest row written" cannot be the same answer by accident.
BALANCE_DATE = date(2026, 11, 20)
EARLIER_DATE = date(2026, 11, 10)
# The tables by name, so a helper can count or clear one without building SQL from a string.
TABLES: dict[str, sa.Table] = {
    "accounts": tables.accounts,
    "balance_snapshots": tables.balance_snapshots,
    "transactions": tables.transactions,
    "transaction_splits": tables.transaction_splits,
    "transfer_links": tables.transfer_links,
    "transfer_dismissals": tables.transfer_dismissals,
    # `ACC-R72`'s two, added by `0028`: the link that joins a purchase to its funding, and the pairs
    # a member has answered about. They are here for the reason every table is — a table this dict
    # does not name is a table a test leaves dirty, and the key check below would not read it.
    "paid_through_links": tables.paid_through_links,
    "paid_through_dismissals": tables.paid_through_dismissals,
    "account_grants": tables.account_grants,
}
# `TRUNCATE` and not `DELETE`: it fires no row trigger, so clearing the tables does not run the two
# constraint triggers of this file, which would refuse an empty split or a half-written link. The
# identity rows every account points at are cleared with them, because each test makes its own.
TRUNCATE_ALL = sa.text(f"TRUNCATE TABLE {', '.join(sorted(TABLES))}, households, members CASCADE")


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema.
    One database serves the whole file (`PLAN.md` section 4) and the household behind it is a
    singleton (`IDN-R04`), so a row left behind by one test would change what the next one
    proves. `TRUNCATE` fires no row trigger, so the `IDN-R07` check is untouched by clearing the
    tables.
    """
    asyncio.run(_truncate(database))


async def _truncate(database: TestDatabase) -> None:
    """Clear the accounts tables and the identity rows they point at."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(TRUNCATE_ALL)


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends.
    Both constraint triggers fire at that commit, so a refusal arrives at the end of the block
    rather than at the statement that looked wrong, which is the point of deferring them.
    """
    async with database.connect() as connection, connection.begin():
        yield connection


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


async def add_household(connection: AsyncConnection, **overrides: Any) -> str:
    """The household an account belongs to (`IDN-R02`), through the identity area's table."""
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


async def add_member(connection: AsyncConnection, household_id: str, **overrides: Any) -> str:
    """A member of that household, who owns an account and can be granted one (`ACC-R01`, `R10`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "login_name": overrides.pop("login_name", f"member{uuid.uuid4().hex[:8]}"),
        "display_name": "Sam",
        "password_hash": (
            "$argon2id$v=19$m=65536,t=3,p=4$c2FsdHNhbHRzYWx0c2FsdA$"
            "3mFpSHmZz0n1vB0SgH3zN7lYQ0dKQ2v6pLmHq4nD8yE"
        ),
        "role": "OWNER",
        "status": "ACTIVE",
        "time_zone": None,
        "created_at": NOW,
        "deactivated_at": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(identity_tables.members).values(**values))
    return str(values["id"])


async def add_account(
    connection: AsyncConnection, household_id: str, owner_member_id: str, **overrides: Any
) -> str:
    """A manual account — `ACC-S01`'s record — or one with the fields a test changes."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "name": "Everyday Checking",
        "type": "CHECKING",
        "institution_name": None,
        "owner_member_id": owner_member_id,
        "visibility": "SHARED",
        "status": "ACTIVE",
        "opening_balance_minor": 0,
        "created_at": NOW,
        "connection_id": None,
        "source_account_id": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.accounts).values(**values))
    return str(values["id"])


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
        "description": "Coffee",
        "payee": None,
        "note": None,
        "category_id": None,
        "origin": "MANUAL",
        "source_id": None,
        "fingerprint": None,
        "excluded_from_reports": False,
        "created_at": NOW,
        "deleted_at": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.transactions).values(**values))
    return str(values["id"])


async def add_snapshot(connection: AsyncConnection, account_id: str, **overrides: Any) -> str:
    """One dated balance snapshot, as a sync writes one (`ACC-R14`, `R16`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "account_id": account_id,
        "balance_minor": 400_00,
        "balance_date": BALANCE_DATE,
        "taken_at": NOW - A_DAY,
        "synced_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.balance_snapshots).values(**values))
    return str(values["id"])


async def add_category(connection: AsyncConnection, household_id: str, **overrides: Any) -> str:
    """A category of the household, which a part of a split has to name (`ACC-R31`).

    Slice 4.2's revision is what gives `transactions.category_id` and
    `transaction_splits.category_id` their keys, so this file writes a real category where an
    id nothing held used to do — the same arrangement the `households` and `members` rows
    above have, and for the same reason: one database, one schema, several areas (`PLAN.md`
    §3).
    """
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "name": f"Category {uuid.uuid4().hex[:8]}",
        "kind": "EXPENSE",
        "color": "chart-3",
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(categories_tables.categories).values(**values))
    return str(values["id"])


async def add_split(
    connection: AsyncConnection, transaction_id: str, category_id: str | None, **overrides: Any
) -> str:
    """One part of a split (`ACC-R31`), in a category the household really holds."""
    values: dict[str, Any] = {
        "id": new_id(),
        "transaction_id": transaction_id,
        "category_id": category_id,
        "amount_minor": -1000,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.transaction_splits).values(**values))
    return str(values["id"])


async def add_split_transaction(
    database: TestDatabase,
    household_id: str,
    account_id: str,
    category_id: str,
    amount: int,
    parts: list[int],
) -> None:
    """A transaction and the parts a member split it into, written in one commit.
    One commit is what `ACC-R32` is about: the parts and the whole are only ever checked
    together, at the commit, so a helper that writes both is the shape every correct split has.
    """
    async with committed(database) as connection:
        transaction_id = await add_transaction(
            connection, household_id, account_id, amount_minor=amount
        )
        for part in parts:
            await add_split(connection, transaction_id, category_id, amount_minor=part)


async def add_a_split_of_a_categorised_transaction(
    database: TestDatabase,
    household_id: str,
    account_id: str,
    category_id: str,
    amount: int,
    parts: list[int],
) -> None:
    """A categorised transaction and its parts in one commit, which `ACC-R33` refuses whole.

    The state is built rather than stored: every correct split of this file carries no category, and
    this helper exists so a test can ask what the database does with one that does.
    """
    async with committed(database) as connection:
        transaction_id = await add_transaction(
            connection, household_id, account_id, amount_minor=amount, category_id=category_id
        )
        for part in parts:
            await add_split(connection, transaction_id, category_id, amount_minor=part)


async def household_with_two_members(database: TestDatabase) -> tuple[str, str, str]:
    """A household, its active Owner `sam` and another member `alex` (`IDN-S02`, `ACC-S01`)."""
    async with committed(database) as connection:
        household_id = await add_household(connection)
        sam = await add_member(connection, household_id, login_name="sam")
        alex = await add_member(connection, household_id, login_name="alex", role="MEMBER")
    return household_id, sam, alex


async def count_of(database: TestDatabase, table: str) -> int:
    """How many rows a table holds, counted by the database."""
    counted = TABLES[table]
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(counted))
        return int(found.scalar_one())


async def read_account(database: TestDatabase, account_id: str) -> dict[str, Any]:
    """One account, read back the way the repository will read it."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(tables.accounts).where(tables.accounts.c.id == account_id)
        )
        return dict(found.mappings().one())


async def default_list(database: TestDatabase, household_id: str) -> list[str]:
    """The household's active accounts: the default list `ACC-S05` hides an archived one from."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(tables.accounts.c.id).where(
                tables.accounts.c.household_id == household_id,
                tables.accounts.c.status == "ACTIVE",
            )
        )
        return [str(row[0]) for row in found]


async def amounts_of(database: TestDatabase, account_id: str) -> list[Money]:
    """The amounts of the transactions an account still holds, read from the rows themselves."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(tables.transactions.c.amount_minor).where(
                tables.transactions.c.account_id == account_id,
                tables.transactions.c.deleted_at.is_(None),
            )
        )
        return [Money.from_minor(int(row[0])) for row in found]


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


async def trigger_of(database: TestDatabase, name: str) -> tuple[bool, bool, bool] | None:
    """Whether a trigger exists, and whether it is a constraint, deferrable and deferred by
    default."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.text(
                "SELECT tgconstraint <> 0, tgdeferrable, tginitdeferred"
                " FROM pg_trigger WHERE tgname = :name"
            ),
            {"name": name},
        )
        row = found.one_or_none()
    return None if row is None else (bool(row[0]), bool(row[1]), bool(row[2]))


async def foreign_keys_of(database: TestDatabase) -> set[tuple[str, str, str, str]]:
    """Every foreign key the accounts tables really carry, read from PostgreSQL's own catalogue.
    The metadata of an area cannot hold a reference to another area's table, so the keys to
    `households` and `members` live in the migration alone; this is what reads them back and
    makes a missing one fail here rather than in a route.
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


async def read_snapshot_balance(database: TestDatabase, account_id: str, day: date) -> int:
    """The balance one account's snapshot for `day` holds, read from the row."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(tables.balance_snapshots.c.balance_minor).where(
                tables.balance_snapshots.c.account_id == account_id,
                tables.balance_snapshots.c.balance_date == day,
            )
        )
        return int(found.scalar_one())


async def snapshots_of(database: TestDatabase, account_id: str) -> list[BalanceSnapshot]:
    """An account's snapshots, read back as the records the balance rule takes."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(tables.balance_snapshots).where(
                tables.balance_snapshots.c.account_id == account_id
            )
        )
        return [
            BalanceSnapshot(
                id=str(row["id"]),
                account_id=str(row["account_id"]),
                balance=Money.from_minor(int(row["balance_minor"])),
                balance_date=row["balance_date"],
                taken_at=row["taken_at"],
                synced_at=row["synced_at"],
            )
            for row in found.mappings()
        ]


# `ACC-R01`: the facts an account has, and the one column the schema adds to hold `ACC-R03`'s
# comparison. Both are named here so a column nothing asks for cannot creep in unnoticed.
ACCOUNT_FACTS = {
    "id",
    "household_id",
    "name",
    "type",
    "institution_name",
    "owner_member_id",
    "visibility",
    "status",
    "opening_balance_minor",
    "created_at",
    "connection_id",
    "source_account_id",
}
ACCOUNT_COLUMNS_BEYOND_THE_RULE = {"name_key"}


@pytest.mark.anyio
async def test_ACC_S05_archiving_an_account_hides_it_from_the_default_list_and_keeps_its_history(
    database: TestDatabase,
) -> None:
    """`ACC-S05`, `ACC-R06`: three transactions keep reading back and keep counting after archiving.
    "Hidden from new entries and from the default list" is read here as the rules read it: the
    default list is the household's active accounts, and an entry route reads the same active
    set. Those two routes arrive in 2.3 and 2.4; what this slice holds is that the rows behind
    them still say what `ACC-R06` promises.
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(connection, household_id, sam, opening_balance_minor=10_000)
        await add_account(connection, household_id, sam, name="Holiday Savings")
        for amount in (-2500, -1500, 3000):
            await add_transaction(connection, household_id, account_id, amount_minor=amount)

    opening = Money.from_minor(
        int((await read_account(database, account_id))["opening_balance_minor"])
    )
    before = current_balance(opening, await amounts_of(database, account_id))
    assert before == Money.from_minor(9_000)

    async with committed(database) as connection:
        await connection.execute(
            sa.update(tables.accounts)
            .where(tables.accounts.c.id == account_id)
            .values(status="ARCHIVED")
        )

    held = await read_account(database, account_id)
    assert held["status"] == "ARCHIVED"
    # All three transactions still read back, with their own values: archiving hides nothing.
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(tables.transactions.c.amount_minor).where(
                tables.transactions.c.account_id == account_id
            )
        )
        assert sorted(int(row[0]) for row in found) == [-2500, -1500, 3000]
    # And they still count toward the balance, which is recomputed from those rows and not kept.
    assert current_balance(opening, await amounts_of(database, account_id)) == before
    # The default list no longer holds it, and still holds the other account.
    listed = await default_list(database, household_id)
    assert account_id not in listed
    assert len(listed) == 1


@pytest.mark.anyio
async def test_ACC_S07_deleting_an_account_that_holds_a_transaction_is_refused(
    database: TestDatabase,
) -> None:
    """`ACC-S07`, `ACC-R06`, `ACC-R07`: an account with a row is archived rather than deleted.
    The refusal here is the schema's: the transaction points at the account and the key is `ON
    DELETE RESTRICT`, so a delete cannot leave a transaction behind with no account, and the
    account is unchanged. What 2.3 adds is the refusal a member reads before the database is
    asked at all. An account with no transactions is deletable, which is the other half of the
    pair (`ACC-R07`).
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(connection, household_id, sam)
        await add_transaction(connection, household_id, account_id)
    before = await read_account(database, account_id)

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.delete(tables.accounts).where(tables.accounts.c.id == account_id)
            )

    assert await read_account(database, account_id) == before
    assert await count_of(database, "transactions") == 1

    async with committed(database) as connection:
        empty_id = await add_account(connection, household_id, sam, name="Holiday Savings")
    async with committed(database) as connection:
        await connection.execute(sa.delete(tables.accounts).where(tables.accounts.c.id == empty_id))
    assert await count_of(database, "accounts") == 1
    assert await count_of(database, "transactions") == 1


@pytest.mark.anyio
async def test_ACC_S14_the_current_balance_is_the_latest_snapshot_by_balance_date(
    database: TestDatabase,
) -> None:
    """`ACC-S14`, `ACC-R14`, `R16`: the later date wins over the later row, and both times are
    named.
    The two snapshots are written newest-date-first, so a rule that took the last row written
    would answer the older balance. The two times are deliberately different rows' facts: the
    balance comes with the time it was taken, and the answer also names when the account last
    synced. The account is a linked one, because `ACC-R14` stores a balance as snapshots for
    those (`ACC-R01`: it carries its connection and its source account id).
    """
    household_id, sam, _alex = await household_with_two_members(database)
    later_taken = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
    earlier_taken = datetime(2026, 11, 10, 9, 0, tzinfo=UTC)
    async with committed(database) as connection:
        account_id = await add_account(
            connection, household_id, sam, connection_id=new_id(), source_account_id="src-42"
        )
        await add_snapshot(
            connection,
            account_id,
            balance_minor=400_00,
            balance_date=BALANCE_DATE,
            taken_at=later_taken,
            synced_at=later_taken + timedelta(hours=3),
        )
        await add_snapshot(
            connection,
            account_id,
            balance_minor=250_00,
            balance_date=EARLIER_DATE,
            taken_at=earlier_taken,
            synced_at=NOW,
        )

    answer = current_linked_balance(await snapshots_of(database, account_id))

    assert answer is not None
    assert answer.balance == Money.from_minor(400_00)
    assert answer.as_of == BALANCE_DATE
    assert answer.taken_at == later_taken
    assert answer.last_synced_at == NOW


@pytest.mark.anyio
async def test_ACC_R01_an_account_holds_every_fact_the_rule_names(database: TestDatabase) -> None:
    """`ACC-R01`: the facts of an account, and the defaults a create leaves to the schema."""
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(connection, household_id, sam)

    held = await read_account(database, account_id)
    assert held["id"] == account_id
    assert held["household_id"] == household_id
    assert held["name"] == "Everyday Checking"
    assert held["type"] == "CHECKING"
    assert held["institution_name"] is None
    assert held["owner_member_id"] == sam
    assert held["visibility"] == "SHARED"
    assert held["status"] == "ACTIVE"
    assert held["opening_balance_minor"] == 0
    assert held["created_at"] == NOW
    assert held["connection_id"] is None
    assert held["source_account_id"] is None
    # Nothing beyond the rule's facts is stored, save the one column the name comparison needs.
    held_columns = await columns_of(database, "accounts")
    assert held_columns == ACCOUNT_FACTS | ACCOUNT_COLUMNS_BEYOND_THE_RULE


@pytest.mark.anyio
async def test_ACC_R01_a_linked_account_carries_its_connection_and_its_source_account(
    database: TestDatabase,
) -> None:
    """`ACC-R01` with `003`: a linked account carries both, so half of one cannot be stored."""
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        linked_id = await add_account(
            connection, household_id, sam, connection_id=new_id(), source_account_id="src-42"
        )
    held = await read_account(database, linked_id)
    assert held["connection_id"] is not None
    assert held["source_account_id"] == "src-42"

    for half in ({"connection_id": new_id()}, {"source_account_id": "src-43"}):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_account(connection, household_id, sam, name="Half Linked", **half)


@pytest.mark.anyio
async def test_ACC_R02_only_the_seven_types_the_rule_names_can_be_stored(
    database: TestDatabase,
) -> None:
    """`ACC-R02`: the seven types are stored, and no eighth word is.

    The seventh is `WALLET`, added on 2026-12-12 by
    `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` (D67), which is why the
    refused words are `BROKERAGE` beside a lowercase spelling and the empty one, not `WALLET`.
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        for kind in ("CHECKING", "SAVINGS", "CREDIT_CARD", "CASH", "LOAN", "WALLET", "OTHER"):
            await add_account(connection, household_id, sam, name=kind.title(), type=kind)
    for kind in ("BROKERAGE", "checking", ""):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_account(connection, household_id, sam, name="Another", type=kind)
    assert await count_of(database, "accounts") == 7


@pytest.mark.anyio
async def test_ACC_R03_a_name_is_unique_among_the_active_accounts_and_only_there(
    database: TestDatabase,
) -> None:
    """`ACC-R03`, `ACC-R06`: the name, compared without regard to case, and freed by archiving."""
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        holiday_id = await add_account(connection, household_id, sam, name="Holiday")

    for taken in ("holiday", "HOLIDAY", "HoLiDaY"):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_account(connection, household_id, sam, name=taken)
    # The stored name is the one it was given, trimmed: an untrimmed or blank one is not a name.
    for shape in ("  Holiday  ", "\tHoliday\t", "", "a" * 65):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_account(connection, household_id, sam, name=shape)
    async with committed(database) as connection:
        await add_account(connection, household_id, sam, name="a" * 64)

    # An archived account keeps its history without keeping its name in the way of a new one.
    async with committed(database) as connection:
        await connection.execute(
            sa.update(tables.accounts)
            .where(tables.accounts.c.id == holiday_id)
            .values(status="ARCHIVED")
        )
    async with committed(database) as connection:
        second_id = await add_account(connection, household_id, sam, name="holiday")

    assert second_id != holiday_id
    assert await count_of(database, "accounts") == 3
    assert (await read_account(database, holiday_id))["status"] == "ARCHIVED"


@pytest.mark.anyio
async def test_ACC_R04_the_visibility_column_holds_only_what_the_rule_names(
    database: TestDatabase,
) -> None:
    """`ACC-R04`: `SHARED` or `PRIVATE`, and no third word, with `SHARED` the default."""
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        shared_id = await add_account(connection, household_id, sam)
        private_id = await add_account(
            connection, household_id, sam, name="Sam's Own", visibility="PRIVATE"
        )
    assert (await read_account(database, shared_id))["visibility"] == "SHARED"
    assert (await read_account(database, private_id))["visibility"] == "PRIVATE"
    for visibility in ("SECRET", "shared", ""):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_account(
                    connection, household_id, sam, name="Another", visibility=visibility
                )


@pytest.mark.anyio
async def test_ACC_R10_a_grant_names_one_member_and_one_account_once(
    database: TestDatabase,
) -> None:
    """`ACC-R10`, `ACC-R09`: access is one member and one account, and the same pair cannot
    repeat."""
    household_id, sam, alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(
            connection, household_id, sam, name="Sam's Own", visibility="PRIVATE"
        )
        await connection.execute(
            sa.insert(tables.account_grants).values(
                account_id=account_id, member_id=alex, created_at=NOW
            )
        )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.insert(tables.account_grants).values(
                    account_id=account_id, member_id=alex, created_at=NOW + A_DAY
                )
            )
    assert await count_of(database, "account_grants") == 1

    # A grant to a member the household does not hold, and to an account that does not exist.
    for bad in (
        {"account_id": new_id(), "member_id": alex, "created_at": NOW},
        {"account_id": account_id, "member_id": new_id(), "created_at": NOW},
    ):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await connection.execute(sa.insert(tables.account_grants).values(**bad))
    assert await count_of(database, "account_grants") == 1


@pytest.mark.anyio
async def test_ACC_R14_one_snapshot_per_account_per_day_and_the_latest_date_is_read(
    database: TestDatabase,
) -> None:
    """`ACC-R14`: a date is stored once per account, and the rows come back in date order.
    The uniqueness is what makes "the snapshot with the latest balance date" one row rather than
    a tie between two writes, and it is also what makes a re-synced day an update instead of a
    second row. The reading itself is `current_linked_balance`, held by `ACC-S14`.
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(
            connection, household_id, sam, connection_id=new_id(), source_account_id="src-42"
        )
        await add_snapshot(connection, account_id, balance_date=BALANCE_DATE, balance_minor=400_00)

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_snapshot(
                connection, account_id, balance_date=BALANCE_DATE, balance_minor=999_00
            )
    assert await count_of(database, "balance_snapshots") == 1

    # The same day reported again is the same row, so the balance is the one a sync last reported.
    async with committed(database) as connection:
        await connection.execute(
            sa.update(tables.balance_snapshots)
            .where(tables.balance_snapshots.c.account_id == account_id)
            .values(balance_minor=500_00, synced_at=NOW)
        )
        await add_snapshot(connection, account_id, balance_date=EARLIER_DATE, balance_minor=250_00)

    held = await snapshots_of(database, account_id)
    assert sorted(snapshot.balance_date for snapshot in held) == [EARLIER_DATE, BALANCE_DATE]
    assert (await read_snapshot_balance(database, account_id, BALANCE_DATE)) == 500_00
    # And the rule reads the later date, whatever order the rows were written in (`ACC-R14`).
    answer = current_linked_balance(held)
    assert answer is not None
    assert answer.as_of == BALANCE_DATE
    assert answer.balance == Money.from_minor(500_00)


@pytest.mark.anyio
async def test_ACC_R16_a_snapshot_carries_both_times_and_nothing_else(
    database: TestDatabase,
) -> None:
    """`ACC-R16`: when the balance was taken, and when the sync that reported it ran."""
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(
            connection, household_id, sam, connection_id=new_id(), source_account_id="src-42"
        )
        await add_snapshot(connection, account_id, taken_at=NOW - A_DAY, synced_at=NOW)

    held = (await snapshots_of(database, account_id))[0]
    assert held.taken_at == NOW - A_DAY
    assert held.synced_at == NOW
    assert await columns_of(database, "balance_snapshots") == {
        "id",
        "account_id",
        "balance_minor",
        "balance_date",
        "taken_at",
        "synced_at",
    }


# `ACC-R18`: every fact a transaction has, and nothing else.
TRANSACTION_FACTS = {
    "id",
    "household_id",
    "account_id",
    "posted_date",
    "amount_minor",
    "description",
    "payee",
    "note",
    "category_id",
    # `CAT-R36`, added by slice 4.4's `0012`: how the category above came to be set. It is a fact
    # about the row rather than about the categories area's set, and it is here because
    # `transactions` is — a rule's application reads it to know which categories are a member's own
    # (`CAT-R17`).
    "category_source",
    "origin",
    "source_id",
    "fingerprint",
    "excluded_from_reports",
    "created_at",
    "deleted_at",
    # `ACC-R48`, added by slice 2.8: the file an imported row came in through, and the member who
    # imported it. The test named after `ACC-R18` reads the columns back, so the two facts that rule
    # does not name have to be named here or the table would look like it had more than the spec's.
    "import_file_name",
    "imported_by_member_id",
    # `ACC-R18`, `ACC-R80`, added by `0034` on 2026-12-16 (the amendment of that day): the bank's
    # later word about a synced row, and when a sync saw it.
    "bank_mark",
    "bank_marked_at",
}


@pytest.mark.anyio
async def test_ACC_R18_a_transaction_holds_every_fact_the_rule_names(
    database: TestDatabase,
) -> None:
    """`ACC-R18` with `ACC-R48`: the columns are the rules' list, the optional ones may be absent,
    and the two defaults the schema sets are a transaction that counts and one that is not deleted.

    The list is two longer than `ACC-R18` alone since slice 2.8: the file an imported row came in
    through and the member who imported it are facts `ACC-S46` reads back off a stored row, and a
    schema that did not hold them could not answer it.
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(connection, household_id, sam)
        transaction_id = await add_transaction(connection, household_id, account_id)

    async with database.connect() as connection:
        found = (
            await connection.execute(
                sa.select(tables.transactions).where(tables.transactions.c.id == transaction_id)
            )
        ).mappings()
        held = dict(found.one())
    assert held["household_id"] == household_id
    assert held["account_id"] == account_id
    assert held["posted_date"] == date(2026, 11, 20)
    assert held["amount_minor"] == -2500
    assert held["description"] == "Coffee"
    assert held["payee"] is None
    assert held["note"] is None
    assert held["category_id"] is None
    # `CAT-R36`: a row with no category has no source either, and `0012`'s check refuses the pair.
    assert held["category_source"] is None
    assert held["origin"] == "MANUAL"
    assert held["source_id"] is None
    assert held["fingerprint"] is None
    assert held["excluded_from_reports"] is False
    assert held["created_at"] == NOW
    assert held["deleted_at"] is None
    assert await columns_of(database, "transactions") == TRANSACTION_FACTS

    # `ACC-R20`: the deletion is a marker, so the row stays and comes back by clearing it.
    async with committed(database) as connection:
        await connection.execute(
            sa.update(tables.transactions)
            .where(tables.transactions.c.id == transaction_id)
            .values(deleted_at=NOW)
        )
        await connection.execute(
            sa.update(tables.transactions)
            .where(tables.transactions.c.id == transaction_id)
            .values(deleted_at=None)
        )
    assert await count_of(database, "transactions") == 1


@pytest.mark.anyio
async def test_ACC_R18_the_origin_column_holds_only_what_the_rule_names(
    database: TestDatabase,
) -> None:
    """`ACC-R18`, `SPD-R16`: three origins — manual, imported and synced — and no fourth."""
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(connection, household_id, sam)
        for origin in ("MANUAL", "IMPORT", "SYNC"):
            await add_transaction(
                connection, household_id, account_id, origin=origin, source_id=origin.lower()
            )
    for origin in ("BANK", "manual", ""):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_transaction(connection, household_id, account_id, origin=origin)
    assert await count_of(database, "transactions") == 3


@pytest.mark.anyio
async def test_ACC_R19_a_stored_description_is_never_blank(database: TestDatabase) -> None:
    """`ACC-R18`, `ACC-R19`, `ACC-R43`: whatever its origin, a stored row has a description.
    The 1-to-200-character rule `ACC-R19` puts on *manual* entry is the domain's, and it arrives
    with slice 2.4; what the schema holds is the part every origin shares, which is also what
    makes `ACC-R43`'s rejected row unstoreable. A description of a tab is one of the three this
    test writes, and it is the case the first green run of this slice caught the schema failing:
    `btrim` on its own trims spaces, so the check had to name the whitespace it means.
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(connection, household_id, sam)
    for description in ("", "   ", "\t"):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_transaction(
                    connection,
                    household_id,
                    account_id,
                    description=description,
                    origin="IMPORT",
                    source_id=new_id(),
                )
    assert await count_of(database, "transactions") == 0


@pytest.mark.anyio
async def test_ACC_R25_a_transaction_is_identified_by_its_source_id_or_its_fingerprint(
    database: TestDatabase,
) -> None:
    """`ACC-R25`, `SPD-R17`: each pair is stored once, in the account it belongs to.
    A row with neither key is allowed and may be stored many times over: a manual transaction
    has no source to name it (`ACC-R18`), and the duplicate check has nothing to check.
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(connection, household_id, sam)
        other_id = await add_account(connection, household_id, sam, name="Holiday Savings")
        await add_transaction(
            connection, household_id, account_id, origin="IMPORT", source_id="fit-1"
        )
        await add_transaction(
            connection, household_id, account_id, origin="IMPORT", fingerprint="fp-1"
        )

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_transaction(
                connection, household_id, account_id, origin="IMPORT", source_id="fit-1"
            )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_transaction(
                connection, household_id, account_id, origin="IMPORT", fingerprint="fp-1"
            )
    for blank in ("", "   "):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_transaction(
                    connection, household_id, account_id, origin="IMPORT", source_id=blank
                )

    # The same key in another account is a different transaction, and two manual rows may share
    # nothing at all, which is what `ACC-R46`'s duplicate count is asked about.
    async with committed(database) as connection:
        await add_transaction(
            connection, household_id, other_id, origin="IMPORT", source_id="fit-1"
        )
        await add_transaction(connection, household_id, account_id)
        await add_transaction(connection, household_id, account_id)
    assert await count_of(database, "transactions") == 5


@pytest.mark.anyio
async def test_ACC_R31_a_split_part_has_a_category_and_an_amount_that_is_not_zero(
    database: TestDatabase,
) -> None:
    """`ACC-R31`: two parts of -10000 are stored, and a part that is zero or has no category is
    not."""
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(connection, household_id, sam)
        groceries = await add_category(connection, household_id)
        transaction_id = await add_transaction(
            connection, household_id, account_id, amount_minor=-10_000
        )
        await add_split(connection, transaction_id, groceries, amount_minor=-6000)
        await add_split(connection, transaction_id, groceries, amount_minor=-4000)
    assert await count_of(database, "transaction_splits") == 2

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_split(connection, transaction_id, groceries, amount_minor=0)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_split(connection, transaction_id, None, amount_minor=-1000)
    assert await count_of(database, "transaction_splits") == 2


@pytest.mark.anyio
async def test_ACC_R31_a_split_holds_between_two_and_twenty_parts(database: TestDatabase) -> None:
    """`ACC-R31`: the count is checked at the commit, and one part is as wrong as twenty-one.
    Each split below sums exactly to its transaction, so the count is the only rule that can
    refuse it, and removing one part of a pair leaves a single part, which is refused as well.
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(connection, household_id, sam)
        groceries = await add_category(connection, household_id)
        two = await add_transaction(connection, household_id, account_id, amount_minor=-10_000)
        twenty = await add_transaction(connection, household_id, account_id, amount_minor=-21_000)
        for amount in (-6000, -4000):
            await add_split(connection, two, groceries, amount_minor=amount)
        for _ in range(20):
            await add_split(connection, twenty, groceries, amount_minor=-1050)
    assert await count_of(database, "transaction_splits") == 22

    with pytest.raises(IntegrityError):
        await add_split_transaction(
            database, household_id, account_id, groceries, -10_000, [-10_000]
        )
    with pytest.raises(IntegrityError):
        await add_split_transaction(
            database, household_id, account_id, groceries, -21_000, [-1000] * 21
        )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.delete(tables.transaction_splits).where(
                    tables.transaction_splits.c.transaction_id == two,
                    tables.transaction_splits.c.amount_minor == -4000,
                )
            )
    assert await count_of(database, "transactions") == 2
    assert await count_of(database, "transaction_splits") == 22


@pytest.mark.anyio
async def test_ACC_R32_the_parts_of_a_split_sum_to_the_transaction(database: TestDatabase) -> None:
    """`ACC-R32`, `ACC-S29`: a commit that leaves the parts disagreeing with the whole is refused.
    Two halves of the pair are held here: a split written wrong stores nothing at all, and the
    same transaction and its parts can be corrected together in one commit, which is why the
    check waits for the commit rather than firing on the row that looked wrong.
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(connection, household_id, sam)
        groceries = await add_category(connection, household_id)
        transaction_id = await add_transaction(
            connection, household_id, account_id, amount_minor=-10_000
        )
        await add_split(connection, transaction_id, groceries, amount_minor=-6000)
        await add_split(connection, transaction_id, groceries, amount_minor=-4000)

    with pytest.raises(IntegrityError):
        await add_split_transaction(
            database, household_id, account_id, groceries, -10_000, [-6000, -3999]
        )

    async with committed(database) as connection:
        await connection.execute(
            sa.update(tables.transactions)
            .where(tables.transactions.c.id == transaction_id)
            .values(amount_minor=-11_000)
        )
        await connection.execute(
            sa.update(tables.transaction_splits)
            .where(
                tables.transaction_splits.c.transaction_id == transaction_id,
                tables.transaction_splits.c.amount_minor == -4000,
            )
            .values(amount_minor=-5000)
        )

    assert await count_of(database, "transactions") == 1
    assert (await amounts_of(database, account_id)) == [Money.from_minor(-11_000)]


@pytest.mark.anyio
async def test_ACC_R33_a_transaction_is_never_both_categorised_and_split(
    database: TestDatabase,
) -> None:
    """`ACC-R33`: a category and a set of parts never stand together at one commit.

    Both directions are refused: parts written for a transaction that carries a category, and a
    category set on one that carries parts. The two ways the rule *clears* are what has to keep
    working, and both are here as well — taking one away as the other arrives is exactly the change
    `ACC-R33` asks for, and because the check waits for the commit it is one commit's work rather
    than two, which is what lets the application's own acts do it (`ACC-S30`).
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        account_id = await add_account(connection, household_id, sam)
        groceries = await add_category(connection, household_id)
        split_id = await add_transaction(connection, household_id, account_id, amount_minor=-10_000)
        await add_split(connection, split_id, groceries, amount_minor=-6000)
        await add_split(connection, split_id, groceries, amount_minor=-4000)

    # A category set on a split transaction, on its own, is refused at the commit.
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.update(tables.transactions)
                .where(tables.transactions.c.id == split_id)
                .values(category_id=groceries)
            )
    async with database.connect() as connection:
        held = await connection.execute(
            sa.select(tables.transactions.c.category_id).where(tables.transactions.c.id == split_id)
        )
    assert held.scalar_one() is None, "the refused category was stored all the same"

    # The clearing `ACC-R33` asks for, in the one commit setting a category does it in.
    async with committed(database) as connection:
        await connection.execute(
            sa.delete(tables.transaction_splits).where(
                tables.transaction_splits.c.transaction_id == split_id
            )
        )
        await connection.execute(
            sa.update(tables.transactions)
            .where(tables.transactions.c.id == split_id)
            .values(category_id=groceries)
        )
    assert await count_of(database, "transaction_splits") == 0

    # Parts written for a categorised transaction, in one commit, are refused whole.
    with pytest.raises(IntegrityError):
        await add_a_split_of_a_categorised_transaction(
            database, household_id, account_id, groceries, -10_000, [-6000, -4000]
        )

    assert await count_of(database, "transactions") == 1, "the refused commit stored a row"
    assert await count_of(database, "transaction_splits") == 0

    # And the clearing the other way: the category goes as the parts arrive, in one commit.
    async with committed(database) as connection:
        categorised = await add_transaction(
            connection, household_id, account_id, amount_minor=-10_000, category_id=groceries
        )
    async with committed(database) as connection:
        await connection.execute(
            sa.update(tables.transactions)
            .where(tables.transactions.c.id == categorised)
            .values(category_id=None)
        )
        await add_split(connection, categorised, groceries, amount_minor=-6000)
        await add_split(connection, categorised, groceries, amount_minor=-4000)
    assert await count_of(database, "transaction_splits") == 2


async def add_link(connection: AsyncConnection, a: str, b: str, **overrides: Any) -> str:
    """One transfer link between two transactions (`ACC-R27`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "transaction_a_id": a,
        "transaction_b_id": b,
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.transfer_links).values(**values))
    return str(values["id"])


async def add_paid_through_link(
    connection: AsyncConnection, purchase: str, funding: str, **overrides: Any
) -> str:
    """One paid-through link between a purchase and its funding (`ACC-R72`).

    The two ends are not equal halves as a transfer's are: the wallet's row is the purchase and the
    other is the funding, so the columns say which is which.
    """
    values: dict[str, Any] = {
        "id": new_id(),
        "purchase_transaction_id": purchase,
        "funding_transaction_id": funding,
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.paid_through_links).values(**values))
    return str(values["id"])


async def add_paid_through_dismissal(
    connection: AsyncConnection, a: str, b: str, member_id: str, **overrides: Any
) -> str:
    """One member's answer about a suggested pair (`ACC-R76`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "transaction_a_id": a,
        "transaction_b_id": b,
        "dismissed_by_member_id": member_id,
        "dismissed_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.paid_through_dismissals).values(**values))
    return str(values["id"])


@pytest.mark.anyio
async def test_ACC_R27_a_transfer_link_is_one_to_one(database: TestDatabase) -> None:
    """`ACC-R27`, `ACC-S26`: neither transaction may take part in a second link.
    Four ways of breaking the rule are tried: a second link for each end of the pair, the same
    pair the other way round, and a transaction offered as both ends of one link.
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        checking = await add_account(connection, household_id, sam)
        card = await add_account(connection, household_id, sam, name="Card", type="CREDIT_CARD")
        paid = await add_transaction(
            connection, household_id, checking, amount_minor=-5000, description="Card payment"
        )
        received = await add_transaction(
            connection, household_id, card, amount_minor=5000, description="Payment received"
        )
        third = await add_transaction(
            connection, household_id, card, amount_minor=5000, description="Another payment"
        )
        await add_link(connection, paid, received)
    assert await count_of(database, "transfer_links") == 1

    for left, right in ((paid, third), (third, received), (received, paid), (third, third)):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_link(connection, left, right)

    # The existing link is unchanged: one row, still the pair it was (`ACC-S26`).
    async with database.connect() as connection:
        found = (
            await connection.execute(
                sa.select(
                    tables.transfer_links.c.transaction_a_id,
                    tables.transfer_links.c.transaction_b_id,
                )
            )
        ).all()
    assert [tuple(row) for row in found] == [(paid, received)]


@pytest.mark.anyio
async def test_ACC_R27_a_link_is_moved_and_removed_inside_one_transaction(
    database: TestDatabase,
) -> None:
    """`ACC-R27`, `ACC-R29`: the check waits for the commit, so a link can be moved in one.
    Removing a link (`ACC-R29`) and linking either transaction again is one commit's work; a
    rule that fired per row would refuse the new link before the old one had gone.
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        checking = await add_account(connection, household_id, sam)
        card = await add_account(connection, household_id, sam, name="Card", type="CREDIT_CARD")
        paid = await add_transaction(connection, household_id, checking, amount_minor=-5000)
        first = await add_transaction(connection, household_id, card, amount_minor=5000)
        second = await add_transaction(connection, household_id, card, amount_minor=5000)
        await add_link(connection, paid, first)

    async with committed(database) as connection:
        await connection.execute(
            sa.delete(tables.transfer_links).where(tables.transfer_links.c.transaction_a_id == paid)
        )
        await add_link(connection, paid, second)

    async with database.connect() as connection:
        found = (
            await connection.execute(
                sa.select(
                    tables.transfer_links.c.transaction_a_id,
                    tables.transfer_links.c.transaction_b_id,
                )
            )
        ).all()
    assert [tuple(row) for row in found] == [(paid, second)]


@pytest.mark.anyio
async def test_ACC_R72_the_two_tables_hold_the_purchase_the_funding_and_the_answer(
    database: TestDatabase,
) -> None:
    """`ACC-R72`, `ACC-R76`: the link's two ends are named for what they are, one pair is one row.

    The pair's identity is *ordered* here, unlike a transfer's: the two ends have roles — the row in
    the `WALLET` account is the purchase and the other the funding — so the same two ids the other
    way round are a different row. What the schema cannot see is which of the two accounts is a
    wallet: that is `ACC-R72`'s rule and the domain's, refused with the condition it fails
    (`tests/unit/accounts/test_paid_through.py`).
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        wallet = await add_account(connection, household_id, sam, name="PayPal", type="WALLET")
        card = await add_account(
            connection, household_id, sam, name="Rewards Card", type="CREDIT_CARD"
        )
        purchase = await add_transaction(
            connection, household_id, wallet, amount_minor=-4299, description="Coffee Co"
        )
        funding = await add_transaction(
            connection,
            household_id,
            card,
            amount_minor=-4299,
            description="PAYPAL *INST XFER",
            posted_date=date(2026, 11, 2),
        )
        await add_paid_through_link(connection, purchase, funding)
    assert await count_of(database, "paid_through_links") == 1

    async with database.connect() as connection:
        held = (
            await connection.execute(
                sa.select(
                    tables.paid_through_links.c.purchase_transaction_id,
                    tables.paid_through_links.c.funding_transaction_id,
                )
            )
        ).one()
    assert (str(held[0]), str(held[1])) == (purchase, funding)

    # The same pair again is one link, and a row offered as both ends of one link is not a link.
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_paid_through_link(connection, purchase, funding)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_paid_through_link(connection, purchase, purchase)
    assert await count_of(database, "paid_through_links") == 1

    # A dismissal is about a pair with no roles, so the pair either way round is one answer.
    async with committed(database) as connection:
        await add_paid_through_dismissal(connection, purchase, funding, sam)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_paid_through_dismissal(connection, funding, purchase, sam)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_paid_through_dismissal(connection, purchase, purchase, sam)
    assert await count_of(database, "paid_through_dismissals") == 1


@pytest.mark.anyio
async def test_ACC_R73_a_row_is_an_end_of_one_link_of_either_kind(database: TestDatabase) -> None:
    """`ACC-R73`, `ACC-S78`: a row that is an end of a link takes no second one, of either kind.

    Both directions are tried, because the rule spans two tables and neither holds it alone: a
    row already in a transfer is refused as the funding of a pair, and a row already the funding
    of a pair is refused as an end of a transfer. The existing link is unchanged either way, and
    the rule waits for the commit, so a link may be removed and another made in one commit's work.
    """
    household_id, sam, _alex = await household_with_two_members(database)
    async with committed(database) as connection:
        wallet = await add_account(connection, household_id, sam, name="PayPal", type="WALLET")
        checking = await add_account(connection, household_id, sam)
        card = await add_account(
            connection, household_id, sam, name="Rewards Card", type="CREDIT_CARD"
        )
        purchase = await add_transaction(connection, household_id, wallet, amount_minor=-4299)
        funding = await add_transaction(
            connection, household_id, card, amount_minor=-4299, posted_date=date(2026, 11, 2)
        )
        another_funding = await add_transaction(
            connection,
            household_id,
            card,
            amount_minor=-4299,
            description="PAYPAL *INST XFER 2",
            posted_date=date(2026, 11, 3),
        )
        paid = await add_transaction(
            connection, household_id, checking, amount_minor=-5000, description="Card payment"
        )
        received = await add_transaction(
            connection,
            household_id,
            card,
            amount_minor=5000,
            description="Payment received",
            posted_date=date(2026, 11, 2),
        )
        await add_link(connection, paid, received)
    assert await count_of(database, "transfer_links") == 1

    # A row that is an end of a transfer is refused as the funding of a pair.
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_paid_through_link(connection, purchase, received)
    assert await count_of(database, "paid_through_links") == 0, "the refused commit stored a link"

    async with committed(database) as connection:
        await add_paid_through_link(connection, purchase, funding)

    # And a row that is the funding of a pair is refused as an end of a transfer.
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_link(connection, funding, paid)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_link(connection, paid, funding)

    async with database.connect() as connection:
        transfer = (
            await connection.execute(
                sa.select(
                    tables.transfer_links.c.transaction_a_id,
                    tables.transfer_links.c.transaction_b_id,
                )
            )
        ).all()
        pair = (
            await connection.execute(
                sa.select(
                    tables.paid_through_links.c.purchase_transaction_id,
                    tables.paid_through_links.c.funding_transaction_id,
                )
            )
        ).all()
    assert [tuple(row) for row in transfer] == [(paid, received)], "the existing link changed"
    assert [tuple(row) for row in pair] == [(purchase, funding)]

    # The rule waits for the commit: the pair moves to another funding row in one commit's work.
    async with committed(database) as connection:
        await connection.execute(sa.delete(tables.paid_through_links))
        await add_paid_through_link(connection, purchase, another_funding)
    assert await count_of(database, "transfer_links") == 1
    assert await count_of(database, "paid_through_links") == 1
    async with database.connect() as connection:
        moved = (
            await connection.execute(
                sa.select(
                    tables.paid_through_links.c.purchase_transaction_id,
                    tables.paid_through_links.c.funding_transaction_id,
                )
            )
        ).all()
    assert [tuple(row) for row in moved] == [(purchase, another_funding)]


@pytest.mark.anyio
async def test_the_constraint_triggers_wait_for_the_commit(database: TestDatabase) -> None:
    """`ACC-R27`, `ACC-R31`, `ACC-R32`, `ACC-R73`: all four are deferred constraint triggers.
    A check that fired per row could not see the whole split or the whole set of links, and a
    transaction with its parts — or a link moved from one pairing to another — is one commit's
    work.
    """
    for name in (
        "transaction_splits_match_their_transaction",
        "transactions_keep_their_splits_whole",
        "transfer_links_are_one_to_one",
        "paid_through_links_are_one_to_one",
    ):
        held = await trigger_of(database, name)
        assert held is not None, f"the migration created no trigger named {name}"
        is_constraint, deferrable, initially_deferred = held
        assert is_constraint, f"{name} is a trigger rather than a constraint trigger"
        assert deferrable, f"{name} must be DEFERRABLE, and it is not"
        assert initially_deferred, f"{name} must be INITIALLY DEFERRED, and it is not"


@pytest.mark.anyio
async def test_the_keys_the_tables_carry_are_the_ones_this_area_names(
    database: TestDatabase,
) -> None:
    """`ACC-R01`, `R10`, `R18`, `R27`, `R31`: every key the schema really holds, and no other.
    The keys to `households` and `members` are the migration's, because an area's metadata
    cannot hold a reference to another area's table; this is the read that makes a missing or a
    stray one fail here rather than in a route that trusted it.
    """
    assert await foreign_keys_of(database) == set(tables.FOREIGN_KEYS)
