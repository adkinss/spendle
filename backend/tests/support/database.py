"""A database of its own for each test file, made by running the real migrations (`PLAN.md` §4).

`PLAN.md` section 4 asks for real dependencies inside the process: the tests use the real PostgreSQL
16 of `docker-compose.yml`, the real migrations and the real tables, and nothing of ours is doubled.
Each test file takes a database of its own, so files never meet; it is dropped when the file is
done, so a run leaves nothing behind.

`pytest-xdist` distributes *tests* rather than files by default, so two workers can be inside one
file at the same time. Each worker therefore takes a database of its own, named after the file and
the worker: without that, two workers run `CREATE DATABASE` for the same name at the same moment and
one of them dies on the unique violation of `pg_database_datname_index`. That was found by running
the whole suite with `-n auto`, which is how the phase gate runs it.

The migrations are run through Alembic's own command, in a worker thread: `migrations/env.py` starts
an engine with `asyncio.run`, which cannot run inside the event loop a test is already in.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

import anyio
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine
from sqlalchemy.pool import NullPool

REPO_ROOT = Path(__file__).resolve().parents[3]
ALEMBIC_INI = REPO_ROOT / "backend" / "alembic.ini"
MIGRATIONS_DIR = REPO_ROOT / "backend" / "migrations"
NAME_PREFIX = "spendle_test_"
# What `pytest-xdist` names the worker it is in, and "solo" when the run is not distributed.
PYTEST_WORKER_SETTING = "PYTEST_XDIST_WORKER"


def async_url(url: str) -> str:
    """A PostgreSQL address as SQLAlchemy hands it to asyncpg."""
    if url.startswith("postgresql+asyncpg://"):
        return url
    return url.replace("postgresql://", "postgresql+asyncpg://", 1)


def test_service_url() -> str:
    """The throwaway service of `docker-compose.yml`, which the toolchain is told about."""
    return async_url(os.environ["TEST_DATABASE_URL"])


def database_name(path: Path, *, suffix: str = "") -> str:
    """The database of one test file on one worker: stable, short, and unlike every other's.

    `suffix` is how one file asks for a second database of its own: a test that needs a database the
    file's own is not — one stopped at an older revision, for instance (`OPS-S06`) — names it here
    rather than sharing a name with the file's.
    """
    worker = os.environ.get(PYTEST_WORKER_SETTING, "solo")
    digest = hashlib.sha256(f"{path}\0{worker}\0{suffix}".encode()).hexdigest()[:16]
    name = f"{NAME_PREFIX}{digest}"
    if len(name) > 63:
        raise ValueError(f"the database name would be too long for PostgreSQL: {name}")
    return name


def database_url_for(name: str) -> str:
    """The service's address pointed at the database `name`."""
    base, _, _database = test_service_url().rpartition("/")
    return f"{base}/{name}"


def alembic_config(url: str) -> Config:
    """Alembic's configuration: the migration folder, and the database to migrate."""
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", url)
    return config


def upgrade(url: str, revision: str = "head") -> None:
    """Run the real migrations against `url`, in the calling thread."""
    command.upgrade(alembic_config(url), revision)


def downgrade(url: str, revision: str) -> None:
    """Step the schema back, which this project refuses (`OPS-R08`)."""
    command.downgrade(alembic_config(url), revision)


async def upgrade_to_head(url: str) -> None:
    """The migration step, off the event loop, because `env.py` starts one of its own."""
    await anyio.to_thread.run_sync(upgrade, url)


async def downgrade_to(url: str, revision: str) -> None:
    """A downgrade, off the event loop, which this project refuses (`OPS-R08`)."""
    await anyio.to_thread.run_sync(downgrade, url, revision)


@dataclass(frozen=True)
class TestDatabase:
    """One test file's database: its name, its address, and a way to open a connection."""

    # Pytest collects any imported class whose name starts with `Test`; this is not a test case.
    __test__ = False

    name: str
    url: str

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[AsyncConnection]:
        """A connection with no pool behind it, so nothing outlives the test that opened it.

        Each test runs in an event loop of its own, and a pooled asyncpg connection belongs to the
        loop that made it; `NullPool` is what keeps a connection from crossing between two tests.
        """
        engine = create_async_engine(self.url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                yield connection
        finally:
            await engine.dispose()


def create_test_database(path: Path, *, revision: str = "head", suffix: str = "") -> TestDatabase:
    """Drop, make and migrate the database of the test file at `path`.

    `revision` is where the migrations stop, which is the head of the chain unless a test needs a
    database that is genuinely out of date: `OPS-S06` is about the application meeting one, and the
    only honest way to build it is to run the same migrations and stop one revision short.
    """
    name = database_name(path, suffix=suffix)
    asyncio.run(_recreate(name))
    url = database_url_for(name)
    upgrade(url, revision)
    return TestDatabase(name=name, url=url)


def drop_test_database(database: TestDatabase) -> None:
    """Leave nothing behind: the test file's database goes away with it."""
    asyncio.run(_drop(database.name))


async def _recreate(name: str) -> None:
    """A fresh empty database, on the service's own connection, as `CREATE DATABASE` requires."""
    engine = create_async_engine(
        test_service_url(), poolclass=NullPool, isolation_level="AUTOCOMMIT"
    )
    try:
        async with engine.connect() as connection:
            # The name is minted by `database_name`, so it is hex, a prefix and an underscore:
            # no caller passes text here, and there is nothing in it to quote or to escape.
            await connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            await connection.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        await engine.dispose()


async def _drop(name: str) -> None:
    """Remove the database, closing whatever still holds it open."""
    engine = create_async_engine(
        test_service_url(), poolclass=NullPool, isolation_level="AUTOCOMMIT"
    )
    try:
        async with engine.connect() as connection:
            await connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    finally:
        await engine.dispose()
