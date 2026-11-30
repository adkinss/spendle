"""Alembic's environment: the migration step of `PLAN.md` section 3 and `OPS-R06`.

The address is a setting and never a file. The caller may set `sqlalchemy.url` — the test harness
does, to migrate a database of its own — and otherwise it comes from `DATABASE_OWNER_URL`, the
connection the migration step of `docker-compose.yml` runs as. It is checked with the application's
own rule for a PostgreSQL address, so a malformed one is refused in the same words the application
uses (`OPS-R02`).

The migrations run through asyncpg, as the application does, so this starts an engine of its own.
Alembic's `command.upgrade` therefore cannot be called from inside a running event loop; the test
harness runs it in a worker thread, and `migrations/` is never imported by the application.

`target_metadata` is every area's own metadata, one per bounded context: each area writes the tables
of its own schema (`PLAN.md` section 3), and a list is how Alembic is told the whole of it. Slice
2.2 recorded what that cannot cover: the keys an area's tables point at *another* area's tables —
accounts to `households` and `members` — are the migration's, because one area's metadata may not
import another's (the layering rule of section 3), so the accounts metadata holds no `ForeignKey`
for them and `alembic revision --autogenerate` is not a command this project can run against this
chain. Revisions are written by hand, from the spec, as every one of them has been.
"""

from __future__ import annotations

import asyncio
import os

from alembic import context
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from spendle.accounts.adapters.tables import metadata as accounts_metadata
from spendle.identity.adapters.tables import metadata as identity_metadata
from spendle.operations.domain.settings import check_database_url
from spendle.shared.domain.errors import InvalidSetting

config = context.config
target_metadata = [identity_metadata, accounts_metadata]
SETTING = "DATABASE_OWNER_URL"


def database_url() -> str:
    """Where to migrate: what the caller set, or the migration step's own setting."""
    given = config.get_main_option("sqlalchemy.url") or os.environ.get(SETTING, "")
    if not given:
        raise RuntimeError(
            f"no database to migrate: set `sqlalchemy.url`, or {SETTING} in the environment"
        )
    try:
        return check_database_url(given, setting=SETTING)
    except InvalidSetting as refusal:
        raise RuntimeError(str(refusal)) from refusal


def run_migrations_offline() -> None:
    """Write the statements out instead of running them, which `alembic --sql` asks for."""
    context.configure(
        url=database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def _run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Run the migrations on the asyncpg engine, which is the driver the application uses."""
    engine = create_async_engine(database_url())
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_run)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
