"""The migration step's accounts half: the tables of slices 2.2 and 2.5, and `OPS-R06` to `OPS-R08`.

The schema these tests read is the one the migration step built, so this file is what holds the
migration and `spendle.accounts.adapters.tables` in step: `test_schema.py` writes rows through that
metadata, and the migration is what made the columns they write into.
"""

from __future__ import annotations

import anyio
import pytest
import sqlalchemy as sa
from alembic.script import ScriptDirectory

from tests.support.database import TestDatabase, alembic_config, downgrade_to, upgrade

ACCOUNTS_TABLES = (
    "accounts",
    "balance_snapshots",
    "transactions",
    "transaction_splits",
    "transfer_links",
    "transfer_dismissals",
    # Slice 22.2's revision: the paid-through link and the pairs a member has answered about.
    "paid_through_links",
    "paid_through_dismissals",
    "account_grants",
)


async def revision_of(database: TestDatabase) -> list[str]:
    """Every revision the migration step recorded (`OPS-R07`)."""
    async with database.connect() as connection:
        found = await connection.execute(sa.text("SELECT version_num FROM alembic_version"))
        return [str(row[0]) for row in found]


async def tables_in(database: TestDatabase) -> set[str]:
    """The tables the schema really holds, read from PostgreSQL."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.text(
                "SELECT table_name FROM information_schema.tables"
                " WHERE table_schema = current_schema()"
            )
        )
        return {str(row[0]) for row in found}


@pytest.mark.anyio
async def test_OPS_R06_the_migration_step_brings_the_accounts_schema(
    database: TestDatabase,
) -> None:
    """`OPS-R06`: the accounts tables are what the step leaves, over the schema it keeps."""
    held = await tables_in(database)
    missing = sorted(set(ACCOUNTS_TABLES) - held)
    assert not missing, f"the migration did not create: {missing}"
    assert "households" in held, "the accounts migration lost the identity schema it builds on"
    assert await revision_of(database) != [], "the migration step recorded no revision"


@pytest.mark.anyio
async def test_OPS_R07_the_recorded_revision_is_the_newest_one(database: TestDatabase) -> None:
    """`OPS-R07`: the database says which revision it is at, and that is the head of the chain."""
    script = ScriptDirectory.from_config(alembic_config(database.url))
    assert await revision_of(database) == [script.get_current_head()]


@pytest.mark.anyio
async def test_OPS_R07_applying_the_same_migration_twice_changes_nothing(
    database: TestDatabase,
) -> None:
    """`OPS-R07`: the revision is recorded, and running the step again is a no-op."""
    before = (await revision_of(database), await tables_in(database))
    await anyio.to_thread.run_sync(upgrade, database.url)
    after = (await revision_of(database), await tables_in(database))
    assert before == after, f"the second run changed the schema: {before} then {after}"


@pytest.mark.anyio
async def test_OPS_R08_a_downgrade_is_refused_rather_than_half_reversed(
    database: TestDatabase,
) -> None:
    """`OPS-R08`: a downgrade is not supported, so the migration refuses instead of undoing."""
    with pytest.raises(RuntimeError):
        await downgrade_to(database.url, "base")
    held = await tables_in(database)
    missing = sorted(set(ACCOUNTS_TABLES) - held)
    assert not missing, f"the refused downgrade still changed the schema: {missing}"
