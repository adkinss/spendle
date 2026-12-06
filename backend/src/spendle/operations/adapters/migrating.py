"""The migration step against a real PostgreSQL: `OPS-R06` and `OPS-R07` (`PLAN.md` 9.1, 9.2).

Four things happen here, and each has one way of being done in this repository:

- **The role is made by PostgreSQL's own quoting.** The name and the password are never spliced into
  a statement from Python: they are handed to the server with `set_config`, and the statements are
  built there with `format('%I', ...)` and `format('%L', ...)`, which quote an identifier and a
  literal exactly as PostgreSQL documents. A password with a quote in it is therefore a password
  and not an injection, and no statement in this file is a Python f-string.
- **The migrations run through Alembic's own command**, in a worker thread: `migrations/env.py`
  starts an event loop with `asyncio.run`, which cannot be called from inside a running one. The
  test harness does the same thing for the same reason (`tests/support/database.py`).
- **The revision is recorded the moment it is reached** (`OPS-R07`): one row in `migration_records`
  per revision the database has been brought to, with `ON CONFLICT DO NOTHING`, so the time kept is
  the time of the run that first arrived there and a second run of the step changes nothing. The
  revision itself is Alembic's own, read back from `alembic_version` after the upgrade rather than
  assumed, so the ledger says what really happened.
- **`alembic.ini` is found rather than guessed.** An operator runs the command from the image's
  working directory, where the file and `migrations/` sit beside each other; a run from the source
  tree finds them the same way, from this file's own location. `expected_revision()` reads the head
  of that chain, which is what the application holds a database to (`OPS-R06`).
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.operations.domain.roles import ApplicationRole

#: Alembic's configuration file, which names the migration folder (`OPS-R06`).
ALEMBIC_INI = "alembic.ini"
#: The migration folder, which sits beside it (`backend/migrations`).
MIGRATIONS_FOLDER = "migrations"
#: Where the two values of one call are parked for the server to read, so no statement needs them
#: spliced in. They are set on the connection and read inside the blocks below.
ROLE_SETTING = "spendle.migration_role"
#: Where the role's own credential is parked. The name says where rather than what, deliberately: a
#: constant whose name reads as a credential — `..._PASSWORD`, `..._SECRET` — is read as one written
#: into the source by the lint's own rule (`S105`), and this constant never holds one. The value
#: exists only in the server's memory, between `set_config` and the block below.
CREDENTIAL_SETTING = "spendle.migration_credential"
#: `OPS-R06`: the revision the application expects, which is the head of the chain.
REVISION = "head"


def alembic_ini() -> Path:
    """`alembic.ini` as an operator has it: here, or beside the source this was run from."""
    here = Path.cwd() / ALEMBIC_INI
    if here.is_file():
        return here
    # `src/spendle/operations/adapters/migrating.py` -> `backend/`.
    return Path(__file__).resolve().parents[4] / ALEMBIC_INI


def configuration() -> Config:
    """Alembic's configuration: the file, and the migration folder that sits beside it."""
    ini = alembic_ini()
    config = Config(str(ini))
    config.set_main_option("script_location", str(ini.parent / MIGRATIONS_FOLDER))
    return config


def expected_revision() -> str:
    """`OPS-R06`: the revision this version expects, which is the head of the chain it ships.

    Read from the migrations in the image rather than written down as a constant: a constant would
    be a second copy of the chain's head to keep in step, and the chain is the thing that knows. A
    checkout and an image therefore expect different revisions without anybody maintaining a list,
    which is exactly what an upgrade means.
    """
    return str(ScriptDirectory.from_config(configuration()).get_current_head())


def known_revisions() -> frozenset[str]:
    """`OPS-R23`: every revision this image's chain holds, which a dump's revision has to be one of.

    A restore replays a dump and then runs the migration step (`OPS-R25`), so a dump is usable when
    the chain this image ships can take it forward to the head. A revision that is not in the chain
    is one from another version of spendle — later, in every case worth refusing, because a restore
    is how an instance goes *back* — and there is no path to the head from it here.

    Read from the migrations rather than written down, for the reason `expected_revision` is: a list
    in a module would be a second copy of the chain, and the chain is what knows. `walk_revisions`
    answers the ancestors of the head, which is every revision this image can arrive from.
    """
    script = ScriptDirectory.from_config(configuration())
    return frozenset(str(one.revision) for one in script.walk_revisions())


#: `OPS-R06`: the role `DATABASE_URL` names, created once and kept in step afterwards.
_MAKE_THE_ROLE = text(
    """
DO $$
DECLARE
  wanted text := current_setting('spendle.migration_role');
  secret text := current_setting('spendle.migration_credential');
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = wanted) THEN
    EXECUTE format('ALTER ROLE %I WITH LOGIN PASSWORD %L', wanted, secret);
  ELSE
    EXECUTE format('CREATE ROLE %I LOGIN PASSWORD %L', wanted, secret);
  END IF;
END
$$
"""
)

#: `OPS-R06`: what the application role may do, and the one thing it may not (`IDN-R52`).
_GRANT_WHAT_THE_SPECS_ALLOW = text(
    """
DO $$
DECLARE
  wanted text := current_setting('spendle.migration_role');
  this_database text := current_database();
BEGIN
  EXECUTE format('GRANT CONNECT ON DATABASE %I TO %I', this_database, wanted);
  EXECUTE format('GRANT USAGE ON SCHEMA public TO %I', wanted);
  EXECUTE format(
    'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO %I', wanted
  );
  EXECUTE format('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO %I', wanted);
  EXECUTE format(
    'ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT'
    ' SELECT, INSERT, UPDATE, DELETE ON TABLES TO %I', wanted
  );
  EXECUTE format(
    'ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO %I', wanted
  );
  -- The trail is append-only: the grants above give every right, and these two are taken back so
  -- that the application cannot rewrite history (`IDN-R52`).
  EXECUTE format('REVOKE UPDATE, DELETE ON audit_events FROM %I', wanted);
  -- The ledger is the step's own (`OPS-R07`): the application may read which revision the schema is
  -- at and may not write the record of it, for the reason it may not rewrite the trail.
  EXECUTE format('REVOKE INSERT, UPDATE, DELETE ON migration_records FROM %I', wanted);
  -- A job's record is the instance's history as well (`OPS-R15`): the application may read what its
  -- own worker did and may not edit or delete it, for the reason the trail and the ledger are kept.
  EXECUTE format('REVOKE UPDATE, DELETE ON job_runs FROM %I', wanted);
  -- The record each narration call leaves is the same kind of thing (`LLM-R24`): the application
  -- writes one when it calls the provider and may not rewrite or remove what it came to, so what an
  -- Owner reads about a provider that invents figures (`LLM-R20`) is the record itself rather than
  -- whatever the application last said about it.
  EXECUTE format('REVOKE UPDATE, DELETE ON narration_calls FROM %I', wanted);
  -- A stored narration is the same kind of record (`LLM-R18`, `LLM-R22`): it is what a provider
  -- said at the time it was asked, a member reads it back later with that time beside it, and a
  -- reuse answers from it — so the application may add one and may not rewrite the words it was
  -- given or remove the answer a member has already read.
  EXECUTE format('REVOKE UPDATE, DELETE ON narration_answers FROM %I', wanted);
END
$$
"""
)

#: `OPS-R07`: the revision the upgrade just left the database at, which is what is recorded.
_THE_REVISION = text("SELECT version_num FROM alembic_version")
#: `OPS-R07`: the record, and no second one for a revision already in it.
_RECORD_THE_REVISION = text(
    """
INSERT INTO migration_records (revision, applied_at)
VALUES (:revision, :applied_at)
ON CONFLICT (revision) DO NOTHING
"""
)


class PostgresMigrations:
    """`OPS-R06`: the migration step, run as the owner connection an operator configured."""

    def __init__(self, *, owner_url: str) -> None:
        self._owner_url = owner_url

    async def make_or_update_role(self, role: ApplicationRole) -> None:
        """Create `role`, or set its password again when it already exists."""
        async with self._transaction() as connection:
            await self._park(connection, role)
            await connection.execute(_MAKE_THE_ROLE)

    async def upgrade_to_head(self) -> None:
        """Run the migrations the application expects, off this event loop."""
        await asyncio.to_thread(self._upgrade)

    async def record_the_revision(self, applied_at: datetime) -> str:
        """`OPS-R07`: one row for the revision just reached, and nothing when it is there already.

        The revision is read back out of `alembic_version` rather than assumed to be the head, so
        the ledger holds what the database really is. `scalar_one` and not a guard for the empty
        case: Alembic stamps that row as part of the upgrade above, so a database without one is a
        database whose migrations failed, which is not a state to paper over here.
        """
        async with self._transaction() as connection:
            revision = str((await connection.execute(_THE_REVISION)).scalar_one())
            await connection.execute(
                _RECORD_THE_REVISION, {"revision": revision, "applied_at": applied_at}
            )
        return revision

    async def grant_to(self, role: ApplicationRole) -> None:
        """Grant what the specs allow, including the tables a later revision will add."""
        async with self._transaction() as connection:
            await self._park(connection, role)
            await connection.execute(_GRANT_WHAT_THE_SPECS_ALLOW)

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[AsyncConnection]:
        """An engine and a transaction of its own, so nothing outlives one call.

        No pool stands behind the engine, for the reason the health probe's has none: this runs once
        at the start of an instance's life, and a connection left open afterwards would be one an
        operator's migration step is still holding.
        """
        engine = create_async_engine(self._owner_url, poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                yield connection
        finally:
            await engine.dispose()

    async def _park(self, connection: AsyncConnection, role: ApplicationRole) -> None:
        """Hand the two values to the server, which is the only place they are ever quoted."""
        for name, value in ((ROLE_SETTING, role.name), (CREDENTIAL_SETTING, role.password)):
            await connection.execute(
                text("SELECT set_config(:name, :value, false)"), {"name": name, "value": value}
            )

    def _upgrade(self) -> None:
        """Alembic's own command, over the same configuration `expected_revision` reads.

        One configuration for the two things this module does with Alembic — the upgrade, and the
        head the application holds a database to — so the folder and the file can never be found two
        different ways. It is the owner's address that goes in, because this is the connection that
        owns the schema (`OPS-R06`).
        """
        config = configuration()
        config.set_main_option("sqlalchemy.url", self._owner_url)
        command.upgrade(config, REVISION)
