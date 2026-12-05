"""One job at a time, however many workers there are: `OPS-R13`, as PostgreSQL's own advisory lock.

**Why an advisory lock rather than a row.** A lock kept in a table needs a rule for the worker that
died holding it — a timeout, or a column of "who is holding this" that a later worker has to judge —
and no requirement gives this application one. PostgreSQL's advisory locks are held by a *session*:
the server releases them when the connection goes, whether the worker released it or the process was
killed, so a worker that crashes mid-run leaves nothing behind and the next pass takes the job as if
the crash had never happened. That is the whole reason this file is three statements long.

**The lock is held by a connection, so the connection is held with it.** `held` takes a connection
from a poolless engine, takes the lock on it, and gives it back when the block ends — with an
explicit `pg_advisory_unlock` as well as the connection's own going away, so a caller that keeps the
engine around cannot accidentally keep the lock. A worker holds one connection per job it runs and
no more, and a job that is not running holds none.

**The key is the job's name**, derived in the domain (`advisory_key_for`) rather than configured
here, because two workers have to arrive at the same number for the same job with nothing passed
between them. A second worker that finds the key held does nothing at all (`OPS-R13`), which is what
`pg_try_advisory_lock` answers with `false` for.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.operations.domain.jobs import JobName, advisory_key_for

#: `OPS-R13`: whether this session got the lock, answering at once instead of waiting for it.
TRY_THE_LOCK = text("SELECT pg_try_advisory_lock(:key)")
#: The other half of the pair, so the connection is given back without the lock still on it.
LET_IT_GO = text("SELECT pg_advisory_unlock(:key)")


class PostgresJobLock:
    """`OPS-R13`: the lock one run of one job is held under, for as long as the run takes."""

    def __init__(self, url: str) -> None:
        """An engine of its own for locks: one connection per attempt, and no pool behind it."""
        self._engine: AsyncEngine = create_async_engine(url, poolclass=NullPool)

    @asynccontextmanager
    async def held(self, job: JobName) -> AsyncIterator[bool]:
        """Whether this attempt got the job, with the lock released when the block ends.

        `False` is an ordinary answer rather than an error, because `OPS-R13` asks the second
        attempt to *do nothing*: the caller records that it was passed over and goes on to the job
        after it.
        """
        key = advisory_key_for(job)
        async with self._engine.connect() as connection:
            got = bool(await connection.scalar(TRY_THE_LOCK, {"key": key}))
            try:
                yield got
            finally:
                if got:
                    await connection.execute(LET_IT_GO, {"key": key})

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()
