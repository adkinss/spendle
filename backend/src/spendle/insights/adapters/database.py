"""The database behind this area's single crossing: `INS-R20`, `SPD-R26`.

The rules read nothing of this area's, so a run has nothing of ours to read: what it needs
from a transaction is one reader of another area's row, and that area's adapter is built from a
*connection*. So this database takes the adapter as a constructor argument and builds it per
transaction — the same arrangement the bills area uses for `BIL-R06`'s income categories, and
the one `TheFeesCategory`'s own docstring names. Nothing here imports the categories area: the
composition root is the only layer that knows both areas (`PLAN.md` section 3), and what
arrives is this area's port.

The engine is poolless, for the reason the identity area's is: an asyncpg connection belongs to
the event loop that made it, and a pool would hand one loop's connection to another.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.insights.adapters.states import SqlInsightStates
from spendle.insights.adapters.store import SqlInsights
from spendle.insights.application.ports import (
    AuditTrail,
    Insights,
    InsightStates,
    Repositories,
    TheFeesCategory,
)
from spendle.shared.domain.clock import Clock

#: How a transaction's connection becomes the reader of `CAT-R37`'s record: handed in by the
#: composition root, which is the only layer allowed to know whose adapter it is.
type FeesCategoryReader = Callable[[AsyncConnection], TheFeesCategory]
#: `IDN-R51`: how a connection becomes the trail, for the same reason — the trail is the identity
#: area's table, and which adapter writes it is the composition root's to know.
type TrailWriter = Callable[[AsyncConnection], AuditTrail]


class SqlRepositories:
    """Every repository of one transaction, all sharing its connection."""

    def __init__(
        self,
        connection: AsyncConnection,
        *,
        fees_categories: TheFeesCategory,
        insights: Insights,
        states: InsightStates,
        trail: AuditTrail,
    ) -> None:
        self.fees_categories: TheFeesCategory = fees_categories
        self.insights: Insights = insights
        self.states: InsightStates = states
        self.audit: AuditTrail = trail


class SqlDatabase:
    """This area's database: an engine, and a transaction per use case."""

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        fees_categories: FeesCategoryReader,
        trail: TrailWriter,
        clock: Clock,
    ) -> None:
        self._engine = engine
        self._fees_categories = fees_categories
        self._trail = trail
        self._clock = clock

    @asynccontextmanager
    async def repositories(self) -> AsyncIterator[Repositories]:
        """The repositories of one transaction, committed when the block ends well."""
        async with self._engine.connect() as connection, connection.begin():
            yield SqlRepositories(
                connection,
                fees_categories=self._fees_categories(connection),
                insights=SqlInsights(connection, clock=self._clock),
                states=SqlInsightStates(connection, clock=self._clock),
                trail=self._trail(connection),
            )

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_database(
    url: str, *, fees_categories: FeesCategoryReader, trail: TrailWriter, clock: Clock
) -> SqlDatabase:
    """A database on `url`, with no pool behind it (see this module's docstring)."""
    return SqlDatabase(
        create_async_engine(url, poolclass=NullPool),
        fees_categories=fees_categories,
        trail=trail,
        clock=clock,
    )
