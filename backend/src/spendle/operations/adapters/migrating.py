"""The migration step against a real PostgreSQL: `OPS-R06` (`PLAN.md` slice 9.1).

Three things happen here, and each has one way of being done in this repository:

- **The role is made by PostgreSQL's own quoting.** The name and the password are never spliced into
  a statement from Python: they are handed to the server with `set_config`, and the statements are
  built there with `format('%I', ...)` and `format('%L', ...)`, which quote an identifier and a
  literal exactly as PostgreSQL documents. A password with a quote in it is therefore a password
  and not an injection, and no statement in this file is a Python f-string.
- **The migrations run through Alembic's own command**, in a worker thread: `migrations/env.py`
  starts an event loop with `asyncio.run`, which cannot be called from inside a running one. The
  test harness does the same thing for the same reason (`tests/support/database.py`).
- **`alembic.ini` is found rather than guessed.** An operator runs the command from the image's
  working directory, where the file and `migrations/` sit beside each other; a run from the source
  tree finds them the same way, from this file's own location.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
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
END
$$
"""
)


class PostgresMigrations:
    """`OPS-R06`: the migration step, run as the owner connection an operator configured."""

    def __init__(self, *, owner_url: str, ini: Path | None = None) -> None:
        self._owner_url = owner_url
        self._ini = ini or alembic_ini()

    async def make_or_update_role(self, role: ApplicationRole) -> None:
        """Create `role`, or set its password again when it already exists."""
        async with self._transaction() as connection:
            await self._park(connection, role)
            await connection.execute(_MAKE_THE_ROLE)

    async def upgrade_to_head(self) -> None:
        """Run the migrations the application expects, off this event loop."""
        await asyncio.to_thread(self._upgrade)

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
        """Alembic's own command, configured from the file beside the migrations."""
        config = Config(str(self._ini))
        config.set_main_option("script_location", str(self._ini.parent / MIGRATIONS_FOLDER))
        config.set_main_option("sqlalchemy.url", self._owner_url)
        command.upgrade(config, REVISION)
