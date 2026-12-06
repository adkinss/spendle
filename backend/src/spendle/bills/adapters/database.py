"""The database behind the bills ports: one transaction, and the repositories over it.

`PLAN.md` section 3 puts SQLAlchemy in the adapters layer, so the statements live in this
package's sibling modules and the use cases see ports. `repositories()` is one transaction:
everything a block writes commits together or not at all (`SPD-R26`), which is what an act needs —
a confirmation or a dismissal writes its row, its proposal and the record of the act as one thing,
and a change writes the bill and the facts that moved as one.

**Five answers come in from outside.** The recurring rows detection groups (`BIL-R01`) are the
accounts area's `transactions`, so this area declares a `RecurringTransactions` port and the
composition root hands in that area's own adapter over this transaction's connection. The rows
matching reads when a bill's dates are recomputed (`BIL-R22`, `BIL-R25`) are that same table seen
whole, so `MatchableTransactions` is a second port of the same kind. Which of the household's
categories are the income kind's (`BIL-R06`) is the categories area's own answer about its own
column, so `IncomeCategories` is a third. Which accounts a member may read (`BIL-R36`) is
`ACC-R09` with `ACC-R11`, that area's rule about its own table, so `ReadableAccounts` is a fourth.
And every area appends its acts to one trail (`IDN-R51`), which is neither this area's table nor
its adapter, so `AuditTrail` is a fifth — handed in the same way, so the record of an act commits
with the act.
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
from spendle.bills.adapters.prices import SqlPriceHistory
from spendle.bills.adapters.unmatches import SqlUnmatches
from spendle.bills.application.ports import (
    AuditTrail,
    Bills,
    Candidates,
    Dismissals,
    Exporting,
    IncomeCategories,
    MatchableTransactions,
    Occurrences,
    PriceHistory,
    ReadableAccounts,
    RecurringTransactions,
    Repositories,
    Unmatches,
)

#: How a transaction's connection becomes the trail's writer: handed in by the composition root.
type TrailWriter = Callable[[AsyncConnection], AuditTrail]
#: `BIL-R01`: how a connection becomes the rows detection groups — the accounts area's own
#: adapter, handed in here because a transaction is that area's row.
type RecurringReader = Callable[[AsyncConnection], RecurringTransactions]
#: `BIL-R22`: how a connection becomes the rows matching reads — the accounts area's own adapter
#: again, for the same reason: the rows are that area's table.
type MatchableReader = Callable[[AsyncConnection], MatchableTransactions]
#: `BIL-R06`: how a connection becomes the ids of the household's income categories. The
#: categories area's own adapter again, for the same reason: the kind is its column.
type IncomeReader = Callable[[AsyncConnection], IncomeCategories]
#: `BIL-R36`: how a connection becomes the ids of the accounts a member may read. The accounts
#: area's own adapter again, for the same reason: `ACC-R09` is its rule about its own table.
type ReadableAccountsReader = Callable[[AsyncConnection], ReadableAccounts]
#: `OPS-R27`: how a connection and the accounts area's own reader of who may read an account become
#: this area's three files. Two arguments rather than one because the files are scoped by `BIL-R36`,
#: which is answered by that reader rather than by this area.
type ExportingWriter = Callable[[AsyncConnection, ReadableAccounts], Exporting]


class SqlRepositories:
    """Every repository of one transaction, all sharing its connection."""

    def __init__(
        self,
        connection: AsyncConnection,
        *,
        trail: AuditTrail,
        recurring: RecurringTransactions,
        matchable_transactions: MatchableTransactions,
        income_categories: IncomeCategories,
        readable_accounts: ReadableAccounts,
        exporting: Exporting,
    ) -> None:
        # `BIL-R10`, `BIL-R07`, `BIL-R11`, `BIL-R16`, `BIL-R27`, `BIL-R34`: this area's own six
        # tables, so their stores are built here.
        self.bills: Bills = SqlBills(connection)
        self.candidates: Candidates = SqlCandidates(connection)
        self.dismissals: Dismissals = SqlDismissals(connection)
        self.occurrences: Occurrences = SqlOccurrences(connection)
        self.unmatches: Unmatches = SqlUnmatches(connection)
        self.prices: PriceHistory = SqlPriceHistory(connection)
        self.recurring: RecurringTransactions = recurring
        self.matchable_transactions: MatchableTransactions = matchable_transactions
        self.income_categories: IncomeCategories = income_categories
        self.readable_accounts: ReadableAccounts = readable_accounts
        self.audit: AuditTrail = trail
        # `OPS-R27`: the three files this area contributes to an export (`OPS-S21`, `OPS-S22`).
        self.exporting: Exporting = exporting


class SqlDatabase:
    """The bills area's database: an engine, and a transaction per use case."""

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        trail: TrailWriter,
        recurring: RecurringReader,
        matchable_transactions: MatchableReader,
        income_categories: IncomeReader,
        readable_accounts: ReadableAccountsReader,
        exporting: ExportingWriter,
    ) -> None:
        self._engine = engine
        self._trail = trail
        self._recurring = recurring
        self._matchable_transactions = matchable_transactions
        self._income_categories = income_categories
        self._readable_accounts = readable_accounts
        self._exporting = exporting

    @asynccontextmanager
    async def repositories(self) -> AsyncIterator[Repositories]:
        """The repositories of one transaction, committed when the block ends well."""
        async with self._engine.connect() as connection, connection.begin():
            readable = self._readable_accounts(connection)
            yield SqlRepositories(
                connection,
                trail=self._trail(connection),
                recurring=self._recurring(connection),
                matchable_transactions=self._matchable_transactions(connection),
                income_categories=self._income_categories(connection),
                readable_accounts=readable,
                exporting=self._exporting(connection, readable),
            )

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_database(
    url: str,
    *,
    trail: TrailWriter,
    recurring: RecurringReader,
    matchable_transactions: MatchableReader,
    income_categories: IncomeReader,
    readable_accounts: ReadableAccountsReader,
    exporting: ExportingWriter,
) -> SqlDatabase:
    """A database on `url`: the trail, and the four readers of another area's own answers.

    All five of the first are handed in for the reason this module's docstring gives: the trail is
    the identity area's table, and the rows detection groups, the rows matching reads, the ids of
    the income categories and the ids of the accounts a member may read are the accounts and
    categories areas' — and the composition root is the only layer allowed to know both sides.
    `exporting` is this area's own adapter (`OPS-R27`), and it takes the readable accounts reader
    as well as the connection because `BIL-R36` is answered by that reader. The engine is poolless,
    for the reason `spendle.identity.adapters.database` records: an asyncpg connection belongs to
    the event loop that made it, and the tests build an application per test, each in a loop of its
    own.
    """
    return SqlDatabase(
        create_async_engine(url, poolclass=NullPool),
        trail=trail,
        recurring=recurring,
        matchable_transactions=matchable_transactions,
        income_categories=income_categories,
        readable_accounts=readable_accounts,
        exporting=exporting,
    )
