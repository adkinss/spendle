"""The operations area's tables and the rules they make impossible to break (slices 9.2 and 9.3).

The database is the real one — these tests are handed a database the migrations built — and every
row is written through the area's own metadata, which is what the adapters use. A migration that
drifts from `spendle.operations.adapters.tables` fails this file.

Two rules belong to the schema rather than to a function in Python, and neither had a test until
this file: `OPS-R15`'s record of a job, which this slice built, and `OPS-R07`'s ledger of the
revisions a database has been brought to, which slice 9.2 built with nothing holding its checks.

- **`job_runs`** names one of the four jobs `OPS-R12` asks for and nothing else, a failure is words
  rather than a blank, and a run does not end before it began — because a record of a failure that
  cannot be told apart from a record of a run is not `OPS-R15`'s record at all.
- **`migration_records`** holds a revision of the shape Alembic's own `version_num` allows, which is
  the `varchar` of 32 that `0018` wrote and that this repository has hit twice; and one row per
  revision, so applying the same migration twice changes nothing (`OPS-S07`).
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

import spendle.operations.adapters.tables as tables
from spendle.operations.domain.jobs import JobName
from tests.support.database import TestDatabase

#: The two instants a record of these tests spans, and the household zone none of them is about.
STARTED_AT = datetime(2026, 11, 28, 11, 0, tzinfo=UTC)
FINISHED_AT = STARTED_AT + timedelta(seconds=30)
#: `OPS-R12`: the four jobs a record may name, taken from the domain's own list rather than written
#: here again, so the words live in one place.
THE_FOUR_JOBS = tuple(job.value for job in JobName)
#: The longest revision Alembic's own `version_num` holds (`0018`'s bound).
LONGEST_REVISION = 32
TABLES: dict[str, sa.Table] = {
    "job_runs": tables.job_runs,
    "migration_records": tables.migration_records,
}
# Neither table is pointed at by another and neither points anywhere, so no other table has to be
# cleared with them; each test starts from nothing.
TRUNCATE_ALL = sa.text(f"TRUNCATE TABLE {', '.join(sorted(TABLES))}")


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, so a count is about the rows the test wrote."""
    asyncio.run(_truncate(database))


async def _truncate(database: TestDatabase) -> None:
    """Clear this area's tables."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(TRUNCATE_ALL)


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends, so a check can fire."""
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


async def add_job_record(
    database: TestDatabase,
    *,
    job: str = JobName.SYNC.value,
    started_at: datetime = STARTED_AT,
    finished_at: datetime = FINISHED_AT,
    failure: str | None = None,
) -> None:
    """One job record, as a pass writes one, in a transaction of its own (`OPS-R15`)."""
    async with committed(database) as connection:
        await connection.execute(
            sa.insert(tables.job_runs).values(
                id=new_id(),
                job=job,
                started_at=started_at,
                finished_at=finished_at,
                failure=failure,
            )
        )


async def add_migration_record(database: TestDatabase, *, revision: str) -> None:
    """One line of the ledger, written the way the migration step writes one (`OPS-R07`)."""
    async with committed(database) as connection:
        await connection.execute(
            sa.insert(tables.migration_records).values(revision=revision, applied_at=STARTED_AT)
        )


@pytest.mark.anyio
async def test_OPS_R12_a_job_record_names_one_of_the_four_jobs(database: TestDatabase) -> None:
    """`OPS-R12`, `OPS-R15`: the record holds the four names a worker's jobs have, and no others.

    The four are written first, and then a fifth name that a record of this application could not
    honestly carry: a worker runs `OPS-R12`'s list, so a row naming anything else would be a record
    of a job nobody could read back to a requirement.
    """
    for job in THE_FOUR_JOBS:
        await add_job_record(database, job=job)

    assert await count_of(database, "job_runs") == 4

    with pytest.raises(IntegrityError):
        await add_job_record(database, job="EXPORT")

    assert await count_of(database, "job_runs") == 4


@pytest.mark.anyio
async def test_OPS_R15_a_failure_is_words_and_a_run_ends_after_it_began(
    database: TestDatabase,
) -> None:
    """`OPS-R15`: an error's own words, and two instants in the order they happened.

    A failure that is a blank is refused, because the record has to tell a job that failed from one
    that ran; a run that finished before it began is refused, because those two instants are the
    record's own content and an impossible pair would give a duration nobody could read.
    """
    with pytest.raises(IntegrityError):
        await add_job_record(database, failure="   ")

    with pytest.raises(IntegrityError):
        await add_job_record(database, finished_at=STARTED_AT - timedelta(seconds=1))

    await add_job_record(database)
    await add_job_record(
        database, job=JobName.INSIGHTS.value, failure="CredentialUnreadable: could not be opened"
    )

    assert await count_of(database, "job_runs") == 2


@pytest.mark.anyio
async def test_OPS_R07_a_revision_is_one_alembic_could_have_written_and_is_recorded_once(
    database: TestDatabase,
) -> None:
    """`OPS-R07`: the ledger's revision is Alembic's own shape, and one arrival is one row.

    `alembic_version.version_num` is a `varchar` of 32, so a longer name is one Alembic could never
    have written down — `0018`'s bound, which this repository has hit twice. A blank is refused for
    the reason every blank here is, and the same revision twice is refused because applying the same
    migration twice changes nothing (`OPS-S07`).
    """
    await add_migration_record(database, revision="0019_job_runs")

    with pytest.raises(IntegrityError):
        await add_migration_record(database, revision="0019_job_runs")
    with pytest.raises(IntegrityError):
        await add_migration_record(database, revision="   ")
    with pytest.raises(IntegrityError):
        await add_migration_record(database, revision="0" * (LONGEST_REVISION + 1))

    await add_migration_record(database, revision="0" * LONGEST_REVISION)

    assert await count_of(database, "migration_records") == 2
