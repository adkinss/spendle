"""The migration step itself: slice 1.2, and the rules that govern it (`OPS-R06` to `OPS-R08`).

The schema these tests read is the one the migration step built, so this file is what holds the
migration and `spendle.identity.adapters.tables` in step: the tests in `test_schema.py` write rows
through that metadata, and the migration is what made the columns they write into.
"""

from __future__ import annotations

import anyio
import pytest
import sqlalchemy as sa
from alembic.script import ScriptDirectory

from tests.support.database import TestDatabase, alembic_config, downgrade_to, upgrade

IDENTITY_TABLES = (
    "households",
    "members",
    "sessions",
    "invites",
    "resets",
    "audit_events",
    # Slice 1.4's revision: the failed attempts `IDN-R35` counts.
    "sign_in_attempts",
    # Slice 1.7's revision: the asks `IDN-R31` counts, and the requests an Owner acts on.
    "reset_asks",
    "reset_requests",
)
TRIGGER_NAME = "members_keep_an_active_owner"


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


async def trigger_of(database: TestDatabase, name: str) -> tuple[bool, bool] | None:
    """Whether a trigger exists, and whether it is deferrable and deferred by default."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.text("SELECT tgdeferrable, tginitdeferred FROM pg_trigger WHERE tgname = :name"),
            {"name": name},
        )
        row = found.one_or_none()
    return None if row is None else (bool(row[0]), bool(row[1]))


@pytest.mark.anyio
async def test_OPS_R06_the_migration_step_brings_the_identity_schema(
    database: TestDatabase,
) -> None:
    """`OPS-R06`: one step, and every table the identity schema holds is what it leaves."""
    held = await tables_in(database)
    missing = sorted(set(IDENTITY_TABLES) - held)
    assert not missing, f"the migration did not create: {missing}"
    assert await revision_of(database) != [], "the migration step recorded no revision"


@pytest.mark.anyio
async def test_OPS_R07_the_recorded_revision_is_the_newest_one(database: TestDatabase) -> None:
    """`OPS-R07`: the database says which revision it is at, and that is the head of the chain.

    Slice 1.4 adds the second revision, so "the migrations came up to date" stops being one name in
    a test and becomes the question Alembic answers: one head, and the database standing on it.
    """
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
    missing = sorted(set(IDENTITY_TABLES) - held)
    assert not missing, f"the refused downgrade still changed the schema: {missing}"


@pytest.mark.anyio
async def test_the_active_owner_check_is_a_deferred_constraint_trigger(
    database: TestDatabase,
) -> None:
    """`IDN-R07`: the check waits for the commit, which is what lets ownership move in one."""
    held = await trigger_of(database, TRIGGER_NAME)
    assert held is not None, f"the migration created no trigger named {TRIGGER_NAME}"
    deferrable, initially_deferred = held
    assert deferrable, f"{TRIGGER_NAME} must be DEFERRABLE, and it is not"
    assert initially_deferred, f"{TRIGGER_NAME} must be INITIALLY DEFERRED, and it is not"
