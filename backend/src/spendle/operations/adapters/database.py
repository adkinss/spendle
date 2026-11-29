"""The database probe: is PostgreSQL reachable? (`OPS-R09`, `OPS-R11`)

The probe opens a real connection and runs the simplest query there is, so a port that answers and
a database that does not are different answers. It never raises and never says why in the response
(`OPS-R10`); why is written to the log, where the redactor of `OPS-R37` scrubs it.
"""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

logger = logging.getLogger(__name__)

CONNECT_TIMEOUT_SECONDS = 5.0
CHECK_QUERY = text("SELECT 1")


class DatabaseProbe:
    """Readiness probe for PostgreSQL, holding one engine that no pooled connection outlives."""

    name = "database"

    def __init__(self, url: str, *, timeout: float = CONNECT_TIMEOUT_SECONDS) -> None:
        self._timeout = timeout
        self._engine: AsyncEngine = create_async_engine(
            url,
            poolclass=NullPool,
            connect_args={"timeout": timeout},
        )

    async def healthy(self) -> bool:
        """`OPS-R09`: True when a connection can be opened and a query runs on it."""
        try:
            async with asyncio.timeout(self._timeout), self._engine.connect() as connection:
                await connection.execute(CHECK_QUERY)
        except Exception:
            # An unreachable database is an expected answer, not a crash: readiness reports it.
            logger.warning(
                "the readiness check could not reach the database",
                exc_info=True,
                extra={"fields": {"probe": self.name, "query": str(CHECK_QUERY)}},
            )
            return False
        return True

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()
