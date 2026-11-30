"""The database behind the accounts ports: one transaction, and the repositories over it.

`PLAN.md` section 3 puts SQLAlchemy in the adapters layer, so the statements live in this package's
sibling modules and the use cases see ports. `repositories()` is one transaction: everything the
block writes commits together or not at all (`SPD-R26`), which is what a delete with its audit
record and a grant with the read it turns on both need.

**The audit trail comes in from outside.** Every area appends its acts to one trail (`IDN-R51`, and
the note in `PLAN.md` about its free-text kind), and the trail is neither this area's table nor its
adapter: this area declares an `AuditTrail` port, and the composition root hands in a writer built
on this transaction's own connection — so the record of a delete commits with the delete. A writer
built any other way would leave a record behind for an act that never happened, or lose the record
of one that did.

The engine is poolless, for the reason `spendle.identity.adapters.database` records: an asyncpg
connection belongs to the event loop that made it, and the tests build an application per test, each
in a loop of its own.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.accounts.adapters.accounts import SqlAccounts
from spendle.accounts.adapters.grants import SqlGrants
from spendle.accounts.adapters.snapshots import SqlBalanceSnapshots
from spendle.accounts.adapters.splits import SqlSplits
from spendle.accounts.adapters.transactions import SqlTransactions
from spendle.accounts.adapters.transfers import SqlTransfers
from spendle.accounts.application.ports import (
    Accounts,
    AuditTrail,
    BalanceSnapshots,
    Grants,
    Repositories,
    Splits,
    Transactions,
    Transfers,
)

#: How a transaction's connection becomes the trail's writer: handed in by the composition root.
type TrailWriter = Callable[[AsyncConnection], AuditTrail]


class SqlRepositories:
    """Every repository of one transaction, all sharing its connection."""

    def __init__(self, connection: AsyncConnection, *, audit: AuditTrail) -> None:
        self.accounts: Accounts = SqlAccounts(connection)
        self.grants: Grants = SqlGrants(connection)
        self.transactions: Transactions = SqlTransactions(connection)
        self.transfers: Transfers = SqlTransfers(connection)
        self.splits: Splits = SqlSplits(connection)
        self.snapshots: BalanceSnapshots = SqlBalanceSnapshots(connection)
        self.audit: AuditTrail = audit


class SqlDatabase:
    """The accounts area's database: an engine, and a transaction per use case."""

    def __init__(self, engine: AsyncEngine, *, trail: TrailWriter) -> None:
        self._engine = engine
        self._trail = trail

    @asynccontextmanager
    async def repositories(self) -> AsyncIterator[Repositories]:
        """The repositories of one transaction, committed when the block ends well."""
        async with self._engine.connect() as connection, connection.begin():
            yield SqlRepositories(connection, audit=self._trail(connection))

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_database(url: str, *, trail: TrailWriter) -> SqlDatabase:
    """A database on `url`, writing the trail through `trail` (see this module's docstring)."""
    return SqlDatabase(create_async_engine(url, poolclass=NullPool), trail=trail)
