"""The sync schema and the rules it makes impossible to break: slice 3.4 of `PLAN.md`.

The database is the real one: these tests are handed a database made by the real migrations, and
every row is written through `spendle.sync.adapters.tables`, which is the metadata the repositories
use. A migration that drifts from that metadata fails this file.

Three rules of the spec belong to the schema rather than to a rule in Python:

- `SYN-R12`: a connection's state and the presence of its credential are one statement, so a commit
  that marked a connection removed and left the Access URL behind is not a state the database holds.
- `SYN-R18`: one reported account is one source account id on one connection, and one Spendle
  account is one reported account, so neither side of a mapping can be double-booked.
- `SYN-R27`: at most one run per connection is in progress at once, which a partial unique index
  over the runs that have not ended makes unstoreable.

The rows a connection points at — the household, the member and the account — belong to three other
areas, so this file writes them through `spendle.identity.adapters.tables` and
`spendle.accounts.adapters.tables`. `FOREIGN_KEYS` in `spendle.sync.adapters.tables` is the list the
migration creates, and a test below reads the same keys back from PostgreSQL so a missing one fails
here rather than in a route.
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

from spendle.accounts.adapters import tables as accounts_tables
from spendle.identity.adapters import tables as identity_tables
from spendle.sync.adapters import tables
from tests.support.database import TestDatabase

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
A_MINUTE = timedelta(minutes=1)
#: A real Argon2id hash, shaped as `members.password_is_an_argon2id_hash` requires (`IDN-R17`). It
#: is a literal rather than a hash of anything, so no test's runtime is spent on a password nobody
#: signs in with.
A_PASSWORD_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$c2FsdHNhbHRzYWx0c2FsdA$"
    "3mFpSHmZz0n1vB0SgH3zN7lYQ0dKQ2v6pLmHq4nD8yE"
)
TABLES: dict[str, sa.Table] = {
    "connections": tables.connections,
    "connection_accounts": tables.connection_accounts,
    "sync_runs": tables.sync_runs,
    "plaid_keys": tables.plaid_keys,
    "plaid_items": tables.plaid_items,
}
TRUNCATE_ALL = sa.text(
    f"TRUNCATE TABLE {', '.join(sorted(TABLES))}, accounts, transactions, households, members"
    " CASCADE"
)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(_truncate(database))


async def _truncate(database: TestDatabase) -> None:
    async with database.connect() as connection, connection.begin():
        await connection.execute(TRUNCATE_ALL)


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends."""
    async with database.connect() as connection, connection.begin():
        yield connection


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


async def a_household_and_a_member(database: TestDatabase) -> tuple[str, str]:
    """A household and its active Owner, written through the identity area's tables."""
    household_id, member_id = new_id(), new_id()
    async with committed(database) as connection:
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
            sa.insert(identity_tables.members).values(
                id=member_id,
                household_id=household_id,
                login_name="sam",
                display_name="Sam",
                password_hash=A_PASSWORD_HASH,
                role="OWNER",
                status="ACTIVE",
                time_zone=None,
                created_at=NOW,
                deactivated_at=None,
            )
        )
    return household_id, member_id


async def add_connection(
    connection: AsyncConnection, household_id: str, member_id: str, **overrides: Any
) -> str:
    """A connection — `SYN-R07`'s record — or one with the fields a test changes."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "name": "Northfield Bank",
        # `SYN-R53`: the service the connection was made with, which every connection this version
        # stores is. The migration's default is the same word, and a test that wants another one
        # passes it in.
        "service": "SIMPLEFIN",
        "encrypted_access_url": "v1.bm9uY2U=.c2VhbGVk",
        "state": "ACTIVE",
        "created_by_member_id": member_id,
        "created_at": NOW,
        "last_successful_sync_at": None,
        "last_attempt_at": None,
        "last_attempt_outcome": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.connections).values(**values))
    return str(values["id"])


async def add_account(connection: AsyncConnection, household_id: str, member_id: str) -> str:
    """A linked account, written through the accounts area's table (`ACC-R01`, `003`)."""
    account_id = new_id()
    await connection.execute(
        sa.insert(accounts_tables.accounts).values(
            id=account_id,
            household_id=household_id,
            name="Everyday Checking",
            type="CHECKING",
            institution_name=None,
            owner_member_id=member_id,
            visibility="SHARED",
            status="ACTIVE",
            opening_balance_minor=0,
            created_at=NOW,
            connection_id=None,
            source_account_id=None,
        )
    )
    return account_id


async def add_transaction(connection: AsyncConnection, household_id: str, account_id: str) -> str:
    """One stored transaction, so `SYN-S13` has a history to keep (`ACC-R18`)."""
    transaction_id = new_id()
    await connection.execute(
        sa.insert(accounts_tables.transactions).values(
            id=transaction_id,
            household_id=household_id,
            account_id=account_id,
            posted_date=date(2026, 11, 20),
            amount_minor=-2500,
            description="Coffee",
            payee=None,
            note=None,
            category_id=None,
            origin="SYNC",
            source_id="src-1",
            fingerprint=None,
            excluded_from_reports=False,
            created_at=NOW,
            deleted_at=None,
        )
    )
    return transaction_id


async def add_reported_account(
    connection: AsyncConnection, connection_id: str, **overrides: Any
) -> str:
    """One reported account — `SYN-R14`'s record — or one with the fields a test changes."""
    values: dict[str, Any] = {
        "id": new_id(),
        "connection_id": connection_id,
        "source_account_id": "1291-8823",
        "conn_id": "CON-NORTHFIELD",
        "name": "Everyday Checking",
        "currency": "USD",
        "spendle_account_id": None,
        "state": "UNMAPPED",
        "reported_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.connection_accounts).values(**values))
    return str(values["id"])


async def add_run(connection: AsyncConnection, connection_id: str, **overrides: Any) -> str:
    """One run — `SYN-R47`'s record — or one with the fields a test changes."""
    values: dict[str, Any] = {
        "id": new_id(),
        "connection_id": connection_id,
        "started_at": NOW,
        "ended_at": NOW + A_MINUTE,
        "outcome": "SUCCEEDED",
        "transactions_added": 3,
        "transactions_updated": 0,
        "transactions_duplicate": 3,
        "transactions_rejected": 1,
        "snapshots_written": 1,
        "error_text": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.sync_runs).values(**values))
    return str(values["id"])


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
    """Every foreign key the sync tables really carry, read from PostgreSQL's own catalogue."""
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


# `SYN-R07`, `SYN-R14`, `SYN-R47`, `SYN-R53`: every fact each rule names, so a column nothing asks
# for cannot creep in unnoticed.
CONNECTION_FACTS = {
    "id",
    "household_id",
    "name",
    "service",
    "way",
    "encrypted_access_url",
    "state",
    "created_by_member_id",
    "created_at",
    "last_successful_sync_at",
    "last_attempt_at",
    "last_attempt_outcome",
}
REPORTED_ACCOUNT_FACTS = {
    "id",
    "connection_id",
    "source_account_id",
    "conn_id",
    "name",
    "currency",
    "spendle_account_id",
    "state",
    "reported_at",
    # `PLD-R12`, added by `0034` on 2026-12-16: what Plaid tells of an account beyond the four of
    # `SYN-R14`, which the twin rule of `SYN-R19` reads.
    "institution",
    "mask",
    "kind",
    "subtype",
    # `SYN-R62`, added by `0036` on 2026-12-16: the switch-over date of a mapping made onto an
    # account that exists, and the connection that fed the account before.
    "switch_over_date",
    "switched_from_connection_id",
}
RUN_FACTS = {
    "id",
    "connection_id",
    "started_at",
    "ended_at",
    "outcome",
    "transactions_added",
    "transactions_updated",
    "transactions_duplicate",
    "transactions_rejected",
    "snapshots_written",
    # `PLD-R16`, added by `0034`: the rows the bank changed or withdrew after Spendle stored them.
    "changed_at_bank",
    "withdrawn_at_bank",
    # `SYN-R62`, added by `0036`: the rows a feed left out as dated on or before its switch-over.
    "before_the_switch",
    "error_text",
}


@pytest.mark.anyio
async def test_SYN_R07_a_connection_holds_every_fact_the_rule_names(
    database: TestDatabase,
) -> None:
    """`SYN-R07`: the columns are the rule's list, and the states it names are the ones that store.

    The credential is among the columns because it must be somewhere (`SYN-R09`), and it is one
    column rather than several: the Access URL, its password and the token are one value, encrypted,
    and nothing beside them.
    """
    household_id, member_id = await a_household_and_a_member(database)
    async with committed(database) as connection:
        await add_connection(connection, household_id, member_id, state="ACTIVE")

    assert await columns_of(database, "connections") == CONNECTION_FACTS
    assert await columns_of(database, "connection_accounts") == REPORTED_ACCOUNT_FACTS
    assert await columns_of(database, "sync_runs") == RUN_FACTS

    # Every state the rule names stores, and no sixth word does.
    async with committed(database) as connection:
        for state in ("ACTIVE", "NEEDS_ATTENTION", "PAYMENT_DUE", "NEEDS_REATTACH"):
            await add_connection(connection, household_id, member_id, name=state, state=state)
    for state in ("SYNCING", "active", ""):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_connection(
                    connection, household_id, member_id, name="Another", state=state
                )
    # `SYN-R53`: the services are a fixed list, and this version's holds three of them. A service
    # the version does not know is unstoreable, which is what makes a later specification's addition
    # a migration rather than a value somebody writes. This loop named `PAYPAL` among the refused
    # words until slice 23.3 and held two services until slice 24.2, when the amendments of
    # 2026-12-13 restated `SYN-R53` to add each of them: what it says now is that `PAYPAL` and
    # `VENMO` store and that a word neither the list nor the case of a listed one holds is refused.
    # Slice 27.3 added `PLAID` to the list (D73), the fourth service, so it stores too.
    async with committed(database) as connection:
        await add_connection(
            connection, household_id, member_id, name="Shop PayPal", service="PAYPAL"
        )
        await add_connection(
            connection, household_id, member_id, name="Alex's Venmo", service="VENMO"
        )
        await add_connection(
            connection, household_id, member_id, name="First Platypus Bank", service="PLAID"
        )
    for service in ("simplefin", "Paypal", "Venmo", "plaid", ""):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_connection(
                    connection, household_id, member_id, name="Another", service=service
                )
    assert await count_of(database, "connections") == 8


@pytest.mark.anyio
async def test_SYN_R12_a_removed_connection_cannot_hold_a_credential(
    database: TestDatabase,
) -> None:
    """`SYN-R12`: the state and the credential are one statement, so neither half can stand alone.

    A commit that marked a connection removed and left the Access URL behind is refused, and so is
    one that kept the state and wrote nothing: that is what makes "disconnecting deletes the stored
    credential in the same transaction" a fact of the row rather than of the code that remembered.
    """
    household_id, member_id = await a_household_and_a_member(database)
    async with committed(database) as connection:
        await add_connection(
            connection,
            household_id,
            member_id,
            name="Gone",
            state="DISCONNECTED",
            encrypted_access_url=None,
        )
        await add_connection(connection, household_id, member_id, name="Live")

    for half in (
        {"state": "DISCONNECTED", "encrypted_access_url": "v1.bm9uY2U=.c2VhbGVk"},
        {"state": "ACTIVE", "encrypted_access_url": None},
    ):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_connection(connection, household_id, member_id, name="Half", **half)
    assert await count_of(database, "connections") == 2


@pytest.mark.anyio
async def test_SYN_R18_one_reported_account_is_one_source_account_and_one_linked_account(
    database: TestDatabase,
) -> None:
    """`SYN-R18`: neither side of a mapping can be double-booked, and `MAPPED` names an account.

    "A reported account that is mapped twice" is one source account on one connection, which the
    pair's unique constraint refuses; the same Spendle account fed by two reported accounts is the
    other half, and it is a partial unique index; and the check beside them makes `MAPPED` and a
    named account one fact rather than two that could disagree.
    """
    household_id, member_id = await a_household_and_a_member(database)
    async with committed(database) as connection:
        connection_id = await add_connection(connection, household_id, member_id)
        account_id = await add_account(connection, household_id, member_id)
        await add_reported_account(
            connection, connection_id, spendle_account_id=account_id, state="MAPPED"
        )
        await add_reported_account(
            connection, connection_id, source_account_id="5510-2210", state="IGNORED"
        )

    # The same reported account, written twice.
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_reported_account(connection, connection_id)
    # A second reported account mapped to the same Spendle account.
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_reported_account(
                connection,
                connection_id,
                source_account_id="9999-0000",
                spendle_account_id=account_id,
                state="MAPPED",
            )
    # And the two halves of `MAPPED` cannot disagree.
    for half in (
        {"spendle_account_id": None, "state": "MAPPED"},
        {"spendle_account_id": account_id, "state": "UNMAPPED"},
    ):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_reported_account(
                    connection, connection_id, source_account_id="7777-0000", **half
                )
    assert await count_of(database, "connection_accounts") == 2


@pytest.mark.anyio
async def test_SYN_R27_one_run_in_progress_per_connection(database: TestDatabase) -> None:
    """`SYN-R27`: a second sync for a connection while one is running is unstoreable.

    A finished run is not in the way, so a connection accumulates as many as it has had, and only
    one may be unfinished at a time — which is the state a second request would otherwise be queued
    as rather than refused.
    """
    household_id, member_id = await a_household_and_a_member(database)
    async with committed(database) as connection:
        connection_id = await add_connection(connection, household_id, member_id)
        await add_run(connection, connection_id, started_at=NOW, ended_at=NOW + A_MINUTE)
        await add_run(
            connection, connection_id, started_at=NOW + A_MINUTE, ended_at=None, outcome=None
        )
        await add_run(
            connection,
            connection_id,
            started_at=NOW + 2 * A_MINUTE,
            ended_at=NOW + 3 * A_MINUTE,
        )

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_run(
                connection, connection_id, started_at=NOW + A_MINUTE, ended_at=None, outcome=None
            )
    assert await count_of(database, "sync_runs") == 3


@pytest.mark.anyio
async def test_SYN_R47_a_run_carries_an_outcome_exactly_when_it_has_ended(
    database: TestDatabase,
) -> None:
    """`SYN-R47`: `SUCCEEDED` or `FAILED` for a finished run, and nothing for one still going."""
    household_id, member_id = await a_household_and_a_member(database)
    async with committed(database) as connection:
        connection_id = await add_connection(connection, household_id, member_id)
        await add_run(
            connection,
            connection_id,
            started_at=NOW,
            ended_at=NOW + A_MINUTE,
            outcome="FAILED",
            error_text="the bridge did not answer after 3 tries",
        )
        await add_run(
            connection, connection_id, started_at=NOW + A_MINUTE, ended_at=None, outcome=None
        )

    for broken in (
        {"outcome": "PARTLY", "ended_at": NOW + A_MINUTE},
        {"outcome": "SUCCEEDED", "ended_at": None},
        {"outcome": None, "ended_at": NOW + A_MINUTE},
    ):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_run(connection, connection_id, started_at=NOW + 5 * A_MINUTE, **broken)
    # A count is never negative, and a failure's own sentence is never blank.
    broken_counts: tuple[dict[str, Any], ...] = (
        {"transactions_added": -1},
        {"error_text": "   "},
    )
    for broken in broken_counts:
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_run(connection, connection_id, started_at=NOW + 5 * A_MINUTE, **broken)


@pytest.mark.anyio
async def test_the_sync_tables_carry_the_keys_the_migration_wrote(database: TestDatabase) -> None:
    """`PLAN.md` §3: the keys across the three tables, read back from PostgreSQL's own catalogue.

    An area's metadata cannot hold a reference to another area's table, so the keys to `households`,
    `members` and `accounts` live in the migration alone. This is what reads them back, so a missing
    or a stray one fails here rather than in a route that trusted it.
    """
    assert await foreign_keys_of(database) == set(tables.FOREIGN_KEYS)


@pytest.mark.anyio
async def test_PLD_R01_a_household_holds_one_set_of_keys_and_never_a_blank_one(
    database: TestDatabase,
) -> None:
    """`PLD-R01`, `PLD-R02`: the household is the row, so a second set is unstoreable.

    The check on the encrypted column refuses a blank value, as the credential column's does
    (`SYN-R09`), and the table holds exactly the four facts the rules name and no fifth.
    """
    household_id, member_id = await a_household_and_a_member(database)
    values = {
        "household_id": household_id,
        "encrypted_keys": "v1.bm9uY2U=.c2VhbGVk",
        "checked_at": NOW,
        "checked_by_member_id": member_id,
    }
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.plaid_keys).values(**values))
    for broken in ({}, {"encrypted_keys": "v1.b3RoZXI=.c2VhbGVk"}, {"encrypted_keys": "  "}):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await connection.execute(
                    sa.insert(tables.plaid_keys).values(**{**values, **broken})
                )
    assert await count_of(database, "plaid_keys") == 1
    assert await columns_of(database, "plaid_keys") == {
        "household_id",
        "encrypted_keys",
        "checked_at",
        "checked_by_member_id",
    }


@pytest.mark.anyio
async def test_PLD_R07_an_item_belongs_to_one_connection_and_never_holds_a_blank(
    database: TestDatabase,
) -> None:
    """`PLD-R07`, `PLD-R09`: the connection is the row, a cursor may be empty, and none is blank.

    The Item's id and the cursor are the two facts a Plaid connection holds besides its token, and
    no fact else: the access token has the connection's one sealed column (`SYN-R09`).
    """
    household_id, member_id = await a_household_and_a_member(database)
    async with committed(database) as connection:
        connection_id = await add_connection(
            connection, household_id, member_id, name="First Platypus Bank", service="PLAID"
        )
        await connection.execute(
            sa.insert(tables.plaid_items).values(connection_id=connection_id, item_id="item-1")
        )
    for broken in (
        {"item_id": "item-2"},
        {"connection_id": str(uuid.uuid4())},
        {"item_id": "  "},
        {"cursor": "  "},
    ):
        values = {"connection_id": connection_id, "item_id": "item-3", **broken}
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await connection.execute(sa.insert(tables.plaid_items).values(**values))
    assert await count_of(database, "plaid_items") == 1
    assert await columns_of(database, "plaid_items") == {"connection_id", "item_id", "cursor"}
    async with committed(database) as connection:
        await connection.execute(sa.delete(tables.connections))
    assert await count_of(database, "plaid_items") == 0, "an abandoned connection kept its Item"
