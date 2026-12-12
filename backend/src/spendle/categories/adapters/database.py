"""The database behind the categories ports: one transaction, and the repositories over it.

`PLAN.md` section 3 puts SQLAlchemy in the adapters layer, so the statements live in this package's
sibling modules and the use cases see ports. `repositories()` is one transaction: everything the
block writes commits together or not at all (`SPD-R26`), which is what a delete needs — the moves,
the row and the record in the trail are one act (`CAT-R08`, `CAT-R10`) — and what an application of
a rule needs, where the categories it sets on other areas' rows, the record of them, and the trail
are one act too (`CAT-R20`, `CAT-R21`).

**Six readers and writers come in from outside.** Every area appends its acts to one trail
(`IDN-R51`), and the trail is neither this area's table nor its adapter, so this area declares an
`AuditTrail` port and the composition root hands in a writer built on this transaction's own
connection — so the record of a delete commits with the delete. The transactions and split parts a
delete moves are the *accounts* area's rows (`ACC-R18`, `ACC-R31`), and this area may not reach for
them, so `CategorisedRows` is a port here and `SqlCategorisedRows` — that area's own writer, over
this same connection — is what the composition root passes (slice 4.2's note, and
`tests/unit/test_layering.py`). Slice 4.4 adds two more of the same kind: `RuleTransactions`, which
reads the rows an application runs over and writes their categories (`CAT-R23`), and the `Accounts`
reader a rule's account condition needs (`CAT-R13`). Slice 4.5 adds the queue's own read
(`CAT-R24`): the rows waiting for a category are that area's rows as well, so `WaitingTransactions`
is one more port this area declares and the composition root satisfies with that area's adapter.
Slice 4.6 adds the last of them: the rows a month's figures are made of, and the accounts those
figures cannot be made of (`CAT-R29`, `CAT-R32`), which are that area's rows and its own rule about
which of them count (`ACC-R23`, `ACC-R28`). Slice 16.6 adds `TiedTags` (`TAG-R18` to `TAG-R20`),
whose rows are the *tags* area's (`013`) and which arrives the same way.

The engine is poolless, for the reason `spendle.identity.adapters.database` records: an asyncpg
connection belongs to the event loop that made it, and the tests build an application per test, each
in a loop of its own.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.categories.adapters.applications import SqlApplications
from spendle.categories.adapters.categories import SqlCategories
from spendle.categories.adapters.rules import SqlRules
from spendle.categories.application.ports import (
    Accounts,
    Applications,
    AuditTrail,
    Categories,
    CategorisedBills,
    CategorisedRows,
    ChosenRowsTags,
    CountedTransactions,
    Exporting,
    Repositories,
    Rules,
    RuleTransactions,
    TiedTags,
    WaitingTransactions,
)

#: How a transaction's connection becomes the trail's writer: handed in by the composition root.
type TrailWriter = Callable[[AsyncConnection], AuditTrail]
#: How a transaction's connection becomes the accounts writer a delete moves rows through
#: (`CAT-R08`), handed in the same way, and for the same reason.
type CategorisedWriter = Callable[[AsyncConnection], CategorisedRows]
#: How a transaction's connection becomes the bills writer a delete moves rows through (`CAT-R08`):
#: the bills area's own adapter, handed in here because a bill is that area's row (`BIL-R10`).
type BilledWriter = Callable[[AsyncConnection], CategorisedBills]
#: How a transaction's connection becomes the reader of the accounts a rule may name (`CAT-R13`):
#: the accounts area's own reader, handed in here because an account is that area's row.
type AccountReader = Callable[[AsyncConnection], Accounts]
#: `CAT-R23`: how a connection becomes the rows an application runs over and the writes it makes.
#: The accounts area's own adapter again, because those rows are its table.
type RuleRows = Callable[[AsyncConnection], RuleTransactions]
#: `CAT-R24`: how a connection becomes the queue's own read, which is that area's adapter as well.
type WaitingReader = Callable[[AsyncConnection], WaitingTransactions]
#: `TAG-R18` to `TAG-R20`: how a connection becomes the tags a category's acts meet. The tags area's
#: own adapter, handed in here because a tag is that area's row (`013`).
type TiedTagsWriter = Callable[[AsyncConnection], TiedTags]
#: `TAG-R23`: how a connection becomes the tags the queue's press adds to one chosen row. The tags
#: area's own adapter once more, over this transaction's connection, so the tag and the category the
#: press sets commit together.
type ChosenRowsTagsWriter = Callable[[AsyncConnection], ChosenRowsTags]
#: `CAT-R29`: how a connection becomes the rows a month's figures are made of, and the accounts they
#: cannot be made of. That area's adapter once more, for the same reason.
type CountedReader = Callable[[AsyncConnection], CountedTransactions]
#: `OPS-R27`: how a connection becomes this area's two files. This area's own adapter, and built per
#: transaction so one export sees one database — the categories and the rules are this area's own
#: rows, and every member reads them (`CAT-R06`).
type ExportingWriter = Callable[[AsyncConnection], Exporting]


class SqlRepositories:
    """Every repository of one transaction, all sharing its connection."""

    def __init__(
        self,
        connection: AsyncConnection,
        *,
        audit: AuditTrail,
        categorised: CategorisedRows,
        billed: CategorisedBills,
        accounts: Accounts,
        rule_transactions: RuleTransactions,
        waiting_transactions: WaitingTransactions,
        counted_transactions: CountedTransactions,
        exporting: Exporting,
        tied_tags: TiedTags,
        chosen_rows_tags: ChosenRowsTags,
    ) -> None:
        self.categories: Categories = SqlCategories(connection)
        self.rules: Rules = SqlRules(connection)
        self.categorised: CategorisedRows = categorised
        self.billed: CategorisedBills = billed
        self.accounts: Accounts = accounts
        self.rule_transactions: RuleTransactions = rule_transactions
        self.waiting_transactions: WaitingTransactions = waiting_transactions
        self.counted_transactions: CountedTransactions = counted_transactions
        # `TAG-R18` to `TAG-R20`: the tags a delete moves, a skip is read from, and an undo takes
        # off.
        self.tied_tags: TiedTags = tied_tags
        # `TAG-R23`: the tag the queue's press puts on one chosen row.
        self.chosen_rows_tags: ChosenRowsTags = chosen_rows_tags
        # `CAT-R20`, `CAT-R21`: this area's own table, so its store is built here and not handed in.
        self.applications: Applications = SqlApplications(connection)
        self.audit: AuditTrail = audit
        # `OPS-R27`: the two files this area contributes to an export (`OPS-S21`).
        self.exporting: Exporting = exporting


class SqlDatabase:
    """The categories area's database: an engine, and a transaction per use case."""

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        trail: TrailWriter,
        categorised: CategorisedWriter,
        billed: BilledWriter,
        accounts: AccountReader,
        rule_transactions: RuleRows,
        waiting_transactions: WaitingReader,
        counted_transactions: CountedReader,
        exporting: ExportingWriter,
        tied_tags: TiedTagsWriter,
        chosen_rows_tags: ChosenRowsTagsWriter,
    ) -> None:
        self._engine = engine
        self._trail = trail
        self._categorised = categorised
        self._billed = billed
        self._accounts = accounts
        self._rule_transactions = rule_transactions
        self._waiting_transactions = waiting_transactions
        self._counted_transactions = counted_transactions
        self._exporting = exporting
        self._tied_tags = tied_tags
        self._chosen_rows_tags = chosen_rows_tags

    @asynccontextmanager
    async def repositories(self) -> AsyncIterator[Repositories]:
        """The repositories of one transaction, committed when the block ends well."""
        async with self._engine.connect() as connection, connection.begin():
            yield SqlRepositories(
                connection,
                audit=self._trail(connection),
                categorised=self._categorised(connection),
                billed=self._billed(connection),
                accounts=self._accounts(connection),
                rule_transactions=self._rule_transactions(connection),
                waiting_transactions=self._waiting_transactions(connection),
                counted_transactions=self._counted_transactions(connection),
                exporting=self._exporting(connection),
                tied_tags=self._tied_tags(connection),
                chosen_rows_tags=self._chosen_rows_tags(connection),
            )

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_database(
    url: str,
    *,
    trail: TrailWriter,
    categorised: CategorisedWriter,
    billed: BilledWriter,
    accounts: AccountReader,
    rule_transactions: RuleRows,
    waiting_transactions: WaitingReader,
    counted_transactions: CountedReader,
    exporting: ExportingWriter,
    tied_tags: TiedTagsWriter,
    chosen_rows_tags: ChosenRowsTagsWriter,
) -> SqlDatabase:
    """A database on `url`: the trail, the rows a delete moves, and the rows this area's reads want.

    All six of the first are handed in for the reason this module's docstring gives: the trail is
    the identity area's table, the rows a delete moves are the accounts area's and the bills area's
    (`CAT-R08`, `BIL-R10`), and whether the household holds the account a rule names (`CAT-R13`),
    the transactions an application runs over and writes (`CAT-R23`), the transactions the review
    queue holds (`CAT-R24`) and the rows a month's figures are made of (`CAT-R29`) are that area's
    reads and writes as well — and the composition root is the only layer allowed to know both
    areas. `exporting` is this area's own adapter (`OPS-R27`), handed in like the rest so that the
    composition root builds every database the same way, and `tied_tags` is the tags area's
    (`TAG-R18` to `TAG-R20`), handed in for the reason the rows a delete moves are.
    `chosen_rows_tags` is the same area's again (`TAG-R23`), because the tag the queue's press adds
    is that area's row.
    """
    return SqlDatabase(
        create_async_engine(url, poolclass=NullPool),
        trail=trail,
        categorised=categorised,
        billed=billed,
        accounts=accounts,
        rule_transactions=rule_transactions,
        waiting_transactions=waiting_transactions,
        counted_transactions=counted_transactions,
        exporting=exporting,
        tied_tags=tied_tags,
        chosen_rows_tags=chosen_rows_tags,
    )
