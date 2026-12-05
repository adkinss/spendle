"""The record of the worker's jobs, as the schema holds it (`OPS-R14`, `OPS-R15`).

Two halves of one fact, in the shape `spendle.insights.adapters.runs` and
`spendle.sync.adapters.runs` have: `record` is what a run leaves behind, and `the_last_run_at` is
what a pass reads to know whether today's run of that job has happened. The instant kept is the one
the run *began* at, so a job running right now is a job with no row — which is the truth:
`OPS-R13`'s lock is what says a run is in flight, and this table is what says one happened.

**One row per run, and both of its instants come from the clock.** Every id in this application is
minted from the clock (`SPD-R05`) and so are these two, because the worker reads them either side
of the job's own work; a test that pins the clock therefore reads back exactly what it pinned. A
run that straddles midnight in the household's zone is two instants on the row rather than a
duration somebody has to guess at.

The engine is poolless, for the reason every area's is: an asyncpg connection belongs to the event
loop that made it, and a pool would hand one loop's connection to another.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.operations.adapters import tables
from spendle.operations.application.ports import JobRuns, Repositories
from spendle.operations.domain.jobs import JobName, JobRun
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id


class SqlJobRuns:
    """`OPS-R14`, `OPS-R15`: the record of each run, as this area's own table holds it."""

    def __init__(self, connection: AsyncConnection, *, clock: Clock) -> None:
        self._connection = connection
        self._clock = clock

    async def record(self, run: JobRun) -> None:
        """`OPS-R15`: one row for one run, written once the run has ended."""
        await self._connection.execute(
            sa.insert(tables.job_runs).values(
                id=new_id(self._clock),
                job=run.job.value,
                started_at=run.started_at,
                finished_at=run.finished_at,
                failure=run.failure,
            )
        )

    async def the_last_run_at(self, job: JobName) -> datetime | None:
        """`OPS-R14`: this job's newest run's start, or nothing when it has never run."""
        found = await self._connection.execute(
            sa.select(sa.func.max(tables.job_runs.c.started_at)).where(
                tables.job_runs.c.job == job.value
            )
        )
        last: datetime | None = found.scalar_one()
        return last


class SqlRepositories:
    """Every repository of one transaction of this area's database."""

    def __init__(self, connection: AsyncConnection, *, clock: Clock) -> None:
        self.job_runs: JobRuns = SqlJobRuns(connection, clock=clock)


class SqlJobsDatabase:
    """The record's database: an engine, and a transaction per call (`SPD-R26`)."""

    def __init__(self, engine: AsyncEngine, *, clock: Clock) -> None:
        self._engine = engine
        self._clock = clock

    @asynccontextmanager
    async def repositories(self) -> AsyncIterator[Repositories]:
        """The repositories of one transaction, committed when the block ends well."""
        async with self._engine.connect() as connection, connection.begin():
            yield SqlRepositories(connection, clock=self._clock)

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_jobs_database(url: str, *, clock: Clock) -> SqlJobsDatabase:
    """A database on `url`, with no pool behind it (see this module's docstring)."""
    return SqlJobsDatabase(create_async_engine(url, poolclass=NullPool), clock=clock)
