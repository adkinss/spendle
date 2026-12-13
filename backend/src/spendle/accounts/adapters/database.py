"""The database behind the accounts ports: one transaction, and the repositories over it.

`PLAN.md` section 3 puts SQLAlchemy in the adapters layer, so the statements live in this
package's sibling modules and the use cases see ports. `repositories()` is one transaction:
everything the block writes commits together or not at all (`SPD-R26`), which is what a delete
with its audit record and a grant with the read it turns on both need.

**The audit trail comes in from outside.** Every area appends its acts to one trail (`IDN-R51`,
and the note in `PLAN.md` about its free-text kind), and the trail is neither this area's table
nor its adapter: this area declares an `AuditTrail` port, and the composition root hands in a
writer built on this transaction's own connection — so the record of a delete commits with the
delete. A writer built any other way would leave a record behind for an act that never happened,
or lose the record of one that did.

The engine is poolless, for the reason `spendle.identity.adapters.database` records: an asyncpg
connection belongs to the event loop that made it, and the tests build an application per test,
each in a loop of its own.

**The category a rule gives a row comes in from outside too** (`CAT-R16`): a rule is the
categories area's record, so this area declares a `RuleCategories` port and the composition root
hands in that area's own adapter on this transaction's connection — which is what makes the
category a new or imported row is stored with commit with the row. A manual row and an imported
one are this area's use cases, and the sync reaches the same writer through its own port
(`SyncedRows`); all three pass the same five facts and get a category id or nothing back.

**And so does the bill a row pays** (`BIL-R25`): the bills are that area's rows, so this area
declares a `BillMatching` port and the composition root hands in the bills area's own adapter on
this transaction's connection — which is what makes a payment commit with the row that made it
(`SPD-R26`). Two of this area's use cases hand their rows over, and the sync hands its own over
through the port it already has.

**And so do the tags a row carries** (`ACC-R67` to `ACC-R70`): a tag and the join row that puts it
on a transaction are the tags area's (`013`), so this area declares a `TransactionTags` port and the
composition root hands in that area's own adapter on this transaction's connection — which is what
makes a tag commit with the act that put it there, and the removal a category change makes commit
with the change. Slice 16.5's four use cases and two of this area's own acts reach it.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.accounts.adapters.accounts import SqlAccounts
from spendle.accounts.adapters.grants import SqlGrants
from spendle.accounts.adapters.paid_through import SqlPaidThrough
from spendle.accounts.adapters.snapshots import SqlBalanceSnapshots
from spendle.accounts.adapters.splits import SqlSplits
from spendle.accounts.adapters.transactions import SqlTransactions
from spendle.accounts.adapters.transfers import SqlTransfers
from spendle.accounts.application.ports import (
    Accounts,
    AuditTrail,
    BalanceSnapshots,
    BillMatching,
    Exporting,
    Grants,
    PaidThrough,
    ReportedNames,
    Repositories,
    RuleCategories,
    Splits,
    Transactions,
    TransactionTags,
    Transfers,
)

#: How a transaction's connection becomes the trail's writer: handed in by the composition root.
type TrailWriter = Callable[[AsyncConnection], AuditTrail]
#: How a transaction's connection becomes the engine a row's category is chosen by (`CAT-R16`):
#: the categories area's own adapter, handed in here because a rule is that area's record.
type RuleChooser = Callable[[AsyncConnection], RuleCategories]
#: How a transaction's connection becomes the matcher a stored row is judged by (`BIL-R25`): the
#: bills area's own adapter, handed in for the same reason — a bill is that area's record.
type Matcher = Callable[[AsyncConnection], BillMatching]
#: How a transaction's connection becomes the reported names a linked account is shown with
#: (`ACC-R64`): the sync area's own adapter, handed in for the same reason — a reported account is
#: that area's row (`003`), and no area reads another's tables.
type ReportedNameReader = Callable[[AsyncConnection], ReportedNames]
#: How a transaction's connection becomes `OPS-R27`'s five files. This area's own adapter rather
#: than another area's, unlike the three above: an export of this area's tables is this area's read,
#: and it is built per transaction so one export sees one consistent database.
type ExportingReader = Callable[[AsyncConnection], Exporting]
#: `ACC-R67` to `ACC-R70`: how a transaction's connection becomes the tags one row carries. The tags
#: area's own adapter, handed in for the reason the three above are — a tag is that area's row
#: (`013`) — so a tag and the act that put it there commit together (`SPD-R26`).
type TransactionTagReader = Callable[[AsyncConnection], TransactionTags]


class SqlRepositories:
    """Every repository of one transaction, all sharing its connection."""

    def __init__(
        self,
        connection: AsyncConnection,
        *,
        audit: AuditTrail,
        rules: RuleCategories,
        bill_matching: BillMatching,
        reported_names: ReportedNames,
        exporting: Exporting,
        transaction_tags: TransactionTags,
    ) -> None:
        self.accounts: Accounts = SqlAccounts(connection)
        self.grants: Grants = SqlGrants(connection)
        self.transactions: Transactions = SqlTransactions(connection)
        self.transfers: Transfers = SqlTransfers(connection)
        self.paid_through: PaidThrough = SqlPaidThrough(connection)
        self.splits: Splits = SqlSplits(connection)
        self.snapshots: BalanceSnapshots = SqlBalanceSnapshots(connection)
        self.rules: RuleCategories = rules
        self.bill_matching: BillMatching = bill_matching
        self.reported_names: ReportedNames = reported_names
        self.audit: AuditTrail = audit
        # `OPS-R27`: the five files this area contributes to an export (`OPS-S21`, `OPS-S22`).
        self.exporting: Exporting = exporting
        # `ACC-R67` to `ACC-R70`: the tags one transaction carries (`TAG-R09` to `TAG-R17`).
        self.transaction_tags: TransactionTags = transaction_tags


class SqlDatabase:
    """The accounts area's database: an engine, and a transaction per use case."""

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        trail: TrailWriter,
        rules: RuleChooser,
        matching: Matcher,
        reported_names: ReportedNameReader,
        exporting: ExportingReader,
        transaction_tags: TransactionTagReader,
    ) -> None:
        self._engine = engine
        self._trail = trail
        self._rules = rules
        self._matching = matching
        self._reported_names = reported_names
        self._exporting = exporting
        self._transaction_tags = transaction_tags

    @asynccontextmanager
    async def repositories(self) -> AsyncIterator[Repositories]:
        """The repositories of one transaction, committed when the block ends well."""
        async with self._engine.connect() as connection, connection.begin():
            yield SqlRepositories(
                connection,
                audit=self._trail(connection),
                rules=self._rules(connection),
                bill_matching=self._matching(connection),
                reported_names=self._reported_names(connection),
                exporting=self._exporting(connection),
                transaction_tags=self._transaction_tags(connection),
            )

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_database(
    url: str,
    *,
    trail: TrailWriter,
    rules: RuleChooser,
    matching: Matcher,
    reported_names: ReportedNameReader,
    exporting: ExportingReader,
    transaction_tags: TransactionTagReader,
) -> SqlDatabase:
    """A database on `url`, writing the trail through `trail`, choosing categories with `rules`,
    matching stored rows with `matching`, reading reported names with `reported_names`,
    answering an export with `exporting`, and reading and writing a row's tags with
    `transaction_tags`.

    The first four are handed in for the reason this module's docstring gives: the trail is the
    identity area's table, the rules are the categories area's, the bills are the bills area's, the
    reported accounts are the sync area's and the tags are the tags area's, and the composition root
    is the only layer allowed to know all five areas. `exporting` is this area's own read, handed in
    like the others so that the composition root builds every database the same way.
    """
    return SqlDatabase(
        create_async_engine(url, poolclass=NullPool),
        trail=trail,
        rules=rules,
        matching=matching,
        reported_names=reported_names,
        exporting=exporting,
        transaction_tags=transaction_tags,
    )
