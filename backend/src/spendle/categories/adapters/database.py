"""The database behind the categories ports: one transaction, and the repositories over it.

`PLAN.md` section 3 puts SQLAlchemy in the adapters layer, so the statements live in this package's
sibling modules and the use cases see ports. `repositories()` is one transaction: everything the
block writes commits together or not at all (`SPD-R26`), which is what a delete needs — the moves,
the row and the record in the trail are one act (`CAT-R08`, `CAT-R10`).

**Two writers come in from outside.** Every area appends its acts to one trail (`IDN-R51`), and the
trail is neither this area's table nor its adapter, so this area declares an `AuditTrail` port and
the composition root hands in a writer built on this transaction's own connection — so the record
of a delete commits with the delete. The transactions and split parts a delete moves are the
*accounts* area's rows (`ACC-R18`, `ACC-R31`), and this area may not reach for them, so
`CategorisedRows` is a port here and `SqlCategorisedRows` — that area's own writer, over this same
connection — is what the composition root passes (slice 4.2's note, and
`tests/unit/test_layering.py`).

The engine is poolless, for the reason `spendle.identity.adapters.database` records: an asyncpg
connection belongs to the event loop that made it, and the tests build an application per test, each
in a loop of its own.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.categories.adapters.categories import SqlCategories
from spendle.categories.adapters.rules import SqlRules
from spendle.categories.application.ports import (
    Accounts,
    AuditTrail,
    Categories,
    CategorisedRows,
    Repositories,
    Rules,
)

#: How a transaction's connection becomes the trail's writer: handed in by the composition root.
type TrailWriter = Callable[[AsyncConnection], AuditTrail]
#: How a transaction's connection becomes the accounts writer a delete moves rows through
#: (`CAT-R08`), handed in the same way, and for the same reason.
type CategorisedWriter = Callable[[AsyncConnection], CategorisedRows]
#: How a transaction's connection becomes the reader of the accounts a rule may name (`CAT-R13`):
#: the accounts area's own reader, handed in here because an account is that area's row.
type AccountReader = Callable[[AsyncConnection], Accounts]


class SqlRepositories:
    """Every repository of one transaction, all sharing its connection."""

    def __init__(
        self,
        connection: AsyncConnection,
        *,
        audit: AuditTrail,
        categorised: CategorisedRows,
        accounts: Accounts,
    ) -> None:
        self.categories: Categories = SqlCategories(connection)
        self.rules: Rules = SqlRules(connection)
        self.categorised: CategorisedRows = categorised
        self.accounts: Accounts = accounts
        self.audit: AuditTrail = audit


class SqlDatabase:
    """The categories area's database: an engine, and a transaction per use case."""

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        trail: TrailWriter,
        categorised: CategorisedWriter,
        accounts: AccountReader,
    ) -> None:
        self._engine = engine
        self._trail = trail
        self._categorised = categorised
        self._accounts = accounts

    @asynccontextmanager
    async def repositories(self) -> AsyncIterator[Repositories]:
        """The repositories of one transaction, committed when the block ends well."""
        async with self._engine.connect() as connection, connection.begin():
            yield SqlRepositories(
                connection,
                audit=self._trail(connection),
                categorised=self._categorised(connection),
                accounts=self._accounts(connection),
            )

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_database(
    url: str,
    *,
    trail: TrailWriter,
    categorised: CategorisedWriter,
    accounts: AccountReader,
) -> SqlDatabase:
    """A database on `url`: the trail, the rows a delete moves, and the accounts a rule reads.

    All three are handed in for the reason this module's docstring gives: the trail is the identity
    area's table, the rows a delete moves are the accounts area's, and whether the household holds
    the account a rule names (`CAT-R13`) is that area's read as well — and the composition root is
    the only layer allowed to know both areas.
    """
    return SqlDatabase(
        create_async_engine(url, poolclass=NullPool),
        trail=trail,
        categorised=categorised,
        accounts=accounts,
    )
