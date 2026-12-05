"""The schema's revision: what a start refuses on and what readiness confirms (`OPS-R06`, `R09`).

Three readers over the same one query, because there are three moments and they differ. A start asks
once, before it serves anything or runs a pass; readiness asks on every read while the process is
up; and a backup asks once, to write the revision into its manifest (`OPS-R17`). The first two want
the same answer *and* the same silence about a database that is not answering; the third has nowhere
to report a silence to, so it refuses.

**Where the answer comes from.** `alembic_version` is Alembic's own record of the revision the
database is at, and it is the only place the application can read it — the migration step of
`adapters/migrating.py` writes it as part of running the migrations, and `migration_records` (the
ledger of `OPS-R07`) is the same fact with the time it happened attached. What this file adds is the
comparison with the revision *this image* expects, which is the head of the migration chain the
image ships (`adapters/migrating.py`'s `expected_revision()`), and the two answers built from it.

**A revision that cannot be read is not a revision the check can vouch for.** When PostgreSQL cannot
be reached, the schema probe answers failed and says why in the log, rather than passing on a schema
nobody looked at; the database probe answers failed too, and readiness names both parts
(`OPS-R11`). A body says only which parts failed (`OPS-R10`); why is the log's, exactly as it is for
the database probe.
"""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.operations.adapters.migrating import expected_revision
from spendle.operations.domain.errors import TheRevisionCouldNotBeRead
from spendle.operations.domain.migrations import the_refusal_for

logger = logging.getLogger(__name__)

#: What the failing part is called in a readiness body (`OPS-R11`) and in the log.
NAME = "schema"
#: How long a database that is not answering is given, which is the database probe's own patience.
CONNECT_TIMEOUT_SECONDS = 5.0
#: `OPS-R06`: Alembic's record of the revision the database is at.
REVISION_QUERY = text("SELECT version_num FROM alembic_version")


async def read_revision(url: str, *, timeout: float = CONNECT_TIMEOUT_SECONDS) -> str | None:
    """`OPS-R06`: the revision the database at `url` is at, or nothing when it cannot be read.

    One connection and no pool, for the reason the readiness probes have none: this runs once, at a
    start, and a connection left open behind it would be one an operator's migration step is still
    holding.
    """
    engine = create_async_engine(url, poolclass=NullPool, connect_args={"timeout": timeout})
    try:
        return await revision_on(engine, timeout=timeout)
    finally:
        await engine.dispose()


async def revision_on(
    engine: AsyncEngine, *, timeout: float = CONNECT_TIMEOUT_SECONDS
) -> str | None:
    """The revision read over an engine the caller owns, which is the shape a readiness probe wants.

    Nothing rather than an exception when the query cannot run, because an unreachable database is
    an answer both callers report rather than a crash (`OPS-R11`).
    """
    try:
        async with asyncio.timeout(timeout), engine.connect() as connection:
            found = await connection.execute(REVISION_QUERY)
            row = found.one_or_none()
    except Exception:
        logger.warning(
            "the schema revision could not be read",
            exc_info=True,
            extra={"fields": {"probe": NAME, "query": str(REVISION_QUERY)}},
        )
        return None
    return None if row is None else str(row[0])


class SchemaProbe:
    """`OPS-R09`: the second thing readiness confirms, beside the database answering at all."""

    name = NAME

    def __init__(
        self,
        url: str,
        *,
        expected: str | None = None,
        timeout: float = CONNECT_TIMEOUT_SECONDS,
    ) -> None:
        """The address to read, and optionally the revision to hold it to.

        `expected` is left out by the process, which wants the head of the chain its own image
        ships; a test hands one in when the revision it is checking against is the point of the
        test rather than a fact about this checkout.
        """
        self._timeout = timeout
        self._expected = expected
        self._engine: AsyncEngine = create_async_engine(
            url, poolclass=NullPool, connect_args={"timeout": timeout}
        )

    @property
    def expected(self) -> str:
        """The revision this version expects: the head of the chain in this image (`OPS-R06`)."""
        if self._expected is None:
            self._expected = expected_revision()
        return self._expected

    async def healthy(self) -> bool:
        """`OPS-R09`: whether the database is at the revision this version expects."""
        applied = await revision_on(self._engine, timeout=self._timeout)
        refusal = the_refusal_for(applied, self.expected)
        if refusal is not None:
            logger.warning(
                "the readiness check found the schema is not the one this version expects",
                extra={
                    "fields": {
                        "probe": self.name,
                        "expected": self.expected,
                        "reason": refusal,
                    }
                },
            )
        return refusal is None

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


class TheRecordedRevision:
    """`OPS-R17`: the revision a backup's manifest names, or a refusal.

    The third moment of this file, and the one that cannot be silent: readiness *reports* a revision
    it could not read (`OPS-R11`) and a manifest has nowhere to report to — it has to name one — so
    a backup whose revision is unreadable is a backup that is not taken. The engine is poolless, as
    every other reader here is: one connection, and nothing left open behind it.
    """

    def __init__(self, url: str, *, timeout: float = CONNECT_TIMEOUT_SECONDS) -> None:
        self._url = url
        self._timeout = timeout

    async def the_one(self) -> str:
        """`OPS-R17`: the revision the database at this address is at, or a refusal saying so."""
        engine = create_async_engine(
            self._url, poolclass=NullPool, connect_args={"timeout": self._timeout}
        )
        try:
            revision = await revision_on(engine, timeout=self._timeout)
        finally:
            await engine.dispose()
        if revision is None:
            raise TheRevisionCouldNotBeRead(
                "The schema revision could not be read, so this backup cannot name one."
            )
        return revision
