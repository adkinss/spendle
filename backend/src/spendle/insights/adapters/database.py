"""The database behind this area's single crossing: `INS-R20`, `SPD-R26`.

The rules read nothing of this area's, so a run has nothing of ours to read: what it needs from a
transaction is readers of other areas' rows, and each area's adapter is built from a *connection*.
So this database takes those adapters as constructor arguments and builds them per transaction —
the same arrangement the bills area uses for `BIL-R06`'s income categories, and the one
`TheFeesCategory`'s own docstring names. Four arrive that way: the categories area's reader of
`CAT-R37`'s record, which is what a run asks about the fees category, and the two the list of 7.4c
asks who may read a finding's rows (`INS-R13`) — the accounts area's and the bills area's, one per
table, because no adapter here reads another area's tables. Nothing here imports those areas: the
composition root is the only layer that knows both (`PLAN.md` section 3), and what arrives is this
area's ports.


**The fifth arrives as a reader rather than as a way of making one.** `INS-R30` has every insight
name when the data behind it was last written, and that fact is `SYN-R07`'s — the sync area's own
use case over its own database (`spendle.sync.adapters.insights`) — so there is no connection of
this area's to build it from. It is handed in whole, for the reason `spendle.forecast.application.
ports.SyncedDataReader` records: a reader is what the composition root has, and this area asks it
once per read.



The engine is poolless, for the reason the identity area's is: an asyncpg connection belongs to
the event loop that made it, and a pool would hand one loop's connection to another.

"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.insights.adapters.runs import SqlInsightRuns
from spendle.insights.adapters.states import SqlInsightStates
from spendle.insights.adapters.store import SqlInsights
from spendle.insights.application.ports import (
    AuditTrail,
    InsightRuns,
    Insights,
    InsightStates,
    ReadableBills,
    ReadableTransactions,
    Repositories,
    SyncedDataReader,
    TheFeesCategory,
)
from spendle.shared.domain.clock import Clock

#: How a transaction's connection becomes the reader of `CAT-R37`'s record: handed in by the
#: composition root, which is the only layer allowed to know whose adapter it is.
type FeesCategoryReader = Callable[[AsyncConnection], TheFeesCategory]
#: `IDN-R51`: how a connection becomes the trail, for the same reason — the trail is the identity
#: area's table, and which adapter writes it is the composition root's to know.
type TrailWriter = Callable[[AsyncConnection], AuditTrail]
#: `INS-R13`: how a connection becomes the answer to which of a finding's rows this member may
#: read. The accounts area's own adapter, handed in for the reason the two above are: `ACC-R09` is
#: its rule about its own table.
type ReadableTransactionsReader = Callable[[AsyncConnection], ReadableTransactions]
#: `INS-R13`, `BIL-R36`: the same, for the bills a finding cites — the bills area's own adapter,
#: because those rows and that rule are its own.
type ReadableBillsReader = Callable[[AsyncConnection], ReadableBills]


class SqlRepositories:
    """Every repository of one transaction, all sharing its connection.

    Every one but `last_sync`, which is another area's read over another area's database and shares
    nothing of this transaction (see this module's docstring). It is carried here all the same,
    because every read that answers with a finding names it (`INS-R30`) and a caller should not have
    to be handed two things to make one read.
    """

    def __init__(
        self,
        connection: AsyncConnection,
        *,
        fees_categories: TheFeesCategory,
        insights: Insights,
        insight_runs: InsightRuns,
        states: InsightStates,
        readable_transactions: ReadableTransactions,
        readable_bills: ReadableBills,
        last_sync: SyncedDataReader,
        trail: AuditTrail,
    ) -> None:
        self.fees_categories: TheFeesCategory = fees_categories
        self.insights: Insights = insights
        self.insight_runs: InsightRuns = insight_runs
        self.states: InsightStates = states
        self.readable_transactions: ReadableTransactions = readable_transactions
        self.readable_bills: ReadableBills = readable_bills
        self.last_sync: SyncedDataReader = last_sync
        self.audit: AuditTrail = trail


class SqlDatabase:
    """This area's database: an engine, and a transaction per use case."""

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        fees_categories: FeesCategoryReader,
        readable_transactions: ReadableTransactionsReader,
        readable_bills: ReadableBillsReader,
        last_sync: SyncedDataReader,
        trail: TrailWriter,
        clock: Clock,
    ) -> None:
        self._engine = engine
        self._fees_categories = fees_categories
        self._readable_transactions = readable_transactions
        self._readable_bills = readable_bills
        self._last_sync = last_sync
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
                insight_runs=SqlInsightRuns(connection, clock=self._clock),
                states=SqlInsightStates(connection, clock=self._clock),
                readable_transactions=self._readable_transactions(connection),
                readable_bills=self._readable_bills(connection),
                last_sync=self._last_sync,
                trail=self._trail(connection),
            )

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_database(
    url: str,
    *,
    fees_categories: FeesCategoryReader,
    readable_transactions: ReadableTransactionsReader,
    readable_bills: ReadableBillsReader,
    last_sync: SyncedDataReader,
    trail: TrailWriter,
    clock: Clock,
) -> SqlDatabase:
    """A database on `url`, with no pool behind it (see this module's docstring)."""
    return SqlDatabase(
        create_async_engine(url, poolclass=NullPool),
        fees_categories=fees_categories,
        readable_transactions=readable_transactions,
        readable_bills=readable_bills,
        last_sync=last_sync,
        trail=trail,
        clock=clock,
    )
