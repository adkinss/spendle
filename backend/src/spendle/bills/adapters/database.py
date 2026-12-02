"""The database behind the bills ports: one transaction, and the repositories over it.

`PLAN.md` section 3 puts SQLAlchemy in the adapters layer, so the statements live in this
package's sibling modules and the use cases see ports. `repositories()` is one transaction:
everything a block writes commits together or not at all (`SPD-R26`), which is what an act needs —
a confirmation or a dismissal writes its row, its proposal and the record of the act as one thing,
and a change writes the bill and the facts that moved as one.

**Three readers and writers come in from outside.** The recurring rows detection groups
(`BIL-R01`) are the accounts area's `transactions`, so this area declares a
`RecurringTransactions` port and the composition root hands in that area's own adapter over this
transaction's connection. Which of the household's categories are the income kind's (`BIL-R06`) is
the categories area's own answer about its own column, so `IncomeCategories` is a second port of
the same kind. And every area appends its acts to one trail (`IDN-R51`), which is neither this
area's table nor its adapter, so `AuditTrail` is a third — handed in the same way, so the record
of an act commits with the act.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.bills.adapters.bills import SqlBills
from spendle.bills.adapters.candidates import SqlCandidates
from spendle.bills.adapters.dismissals import SqlDismissals
from spendle.bills.adapters.occurrences import SqlOccurrences
from spendle.bills.application.ports import (
    AuditTrail,
    Bills,
    Candidates,
    Dismissals,
    IncomeCategories,
    Occurrences,
    RecurringTransactions,
    Repositories,
)

#: How a transaction's connection becomes the trail's writer: handed in by the composition root.
type TrailWriter = Callable[[AsyncConnection], AuditTrail]
#: `BIL-R01`: how a connection becomes the rows detection groups — the accounts area's own
#: adapter, handed in here because a transaction is that area's row.
type RecurringReader = Callable[[AsyncConnection], RecurringTransactions]
#: `BIL-R06`: how a connection becomes the ids of the household's income categories. The
#: categories area's own adapter again, for the same reason: the kind is its column.
type IncomeReader = Callable[[AsyncConnection], IncomeCategories]


class SqlRepositories:
    """Every repository of one transaction, all sharing its connection."""

    def __init__(
        self,
        connection: AsyncConnection,
        *,
        trail: AuditTrail,
        recurring: RecurringTransactions,
        income_categories: IncomeCategories,
    ) -> None:
        # `BIL-R10`, `BIL-R07`, `BIL-R11`, `BIL-R16`: this area's own four tables, so their stores
        # are built here.
        self.bills: Bills = SqlBills(connection)
        self.candidates: Candidates = SqlCandidates(connection)
        self.dismissals: Dismissals = SqlDismissals(connection)
        self.occurrences: Occurrences = SqlOccurrences(connection)
        self.recurring: RecurringTransactions = recurring
        self.income_categories: IncomeCategories = income_categories
        self.audit: AuditTrail = trail


class SqlDatabase:
    """The bills area's database: an engine, and a transaction per use case."""

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        trail: TrailWriter,
        recurring: RecurringReader,
        income_categories: IncomeReader,
    ) -> None:
        self._engine = engine
        self._trail = trail
        self._recurring = recurring
        self._income_categories = income_categories

    @asynccontextmanager
    async def repositories(self) -> AsyncIterator[Repositories]:
        """The repositories of one transaction, committed when the block ends well."""
        async with self._engine.connect() as connection, connection.begin():
            yield SqlRepositories(
                connection,
                trail=self._trail(connection),
                recurring=self._recurring(connection),
                income_categories=self._income_categories(connection),
            )

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_database(
    url: str,
    *,
    trail: TrailWriter,
    recurring: RecurringReader,
    income_categories: IncomeReader,
) -> SqlDatabase:
    """A database on `url`: the trail, and the two readers of another area's rows.

    All three are handed in for the reason this module's docstring gives: the trail is the
    identity area's table, and the rows detection groups and the ids of the income categories are
    the accounts and categories areas' — and the composition root is the only layer allowed to
    know both sides. The engine is poolless, for the reason `spendle.identity.adapters.database`
    records: an asyncpg connection belongs to the event loop that made it, and the tests build an
    application per test, each in a loop of its own.
    """
    return SqlDatabase(
        create_async_engine(url, poolclass=NullPool),
        trail=trail,
        recurring=recurring,
        income_categories=income_categories,
    )
