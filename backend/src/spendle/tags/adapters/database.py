"""The database behind the tags ports: one transaction, and the repositories over it.

`PLAN.md` section 3 puts SQLAlchemy in the adapters layer, so the statements live in this package's
sibling module and the use cases see ports. `repositories()` is one transaction: everything the
block writes commits together or not at all (`SPD-R26`), which is what a delete needs — the rows
that carry the tag, the tag and the record in the trail are one act (`TAG-R08`, `IDN-R51`).

**Two things come in from outside.** Every area appends its acts to one trail (`IDN-R51`), and the
trail is the identity area's table rather than this area's, so this area declares an `AuditTrail`
port and the composition root hands in a writer built on this transaction's own connection — so the
record of an act commits with the act. The name a tag's scope is drawn by is a *category's* column
(`TAG-R04`), so `CategoryNames` is a port here and `spendle.categories.adapters.tags` — a class
around that area's own read — is what the composition root passes.

The engine is poolless, for the reason `spendle.identity.adapters.database` records: an asyncpg
connection belongs to the event loop that made it, and the tests build an application per test, each
in a loop of its own.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.tags.adapters.tags import SqlTags
from spendle.tags.application.ports import (
    AuditTrail,
    CategoryNames,
    Exporting,
    Repositories,
    Tags,
)

#: How a transaction's connection becomes the trail's writer: handed in by the composition root.
type TrailWriter = Callable[[AsyncConnection], AuditTrail]
#: `TAG-R04`: how a connection becomes the household's category names. The categories area's own
#: adapter, handed in here because a category is that area's row.
type CategoryNameReader = Callable[[AsyncConnection], CategoryNames]
#: `OPS-R27`, `TAG-R21`: how a connection becomes this area's two export files.
type ExportingWriter = Callable[[AsyncConnection], Exporting]


class SqlRepositories:
    """Every repository of one transaction, all sharing its connection."""

    def __init__(
        self,
        connection: AsyncConnection,
        *,
        category_names: CategoryNames,
        audit: AuditTrail,
        exporting: Exporting,
    ) -> None:
        # `TAG-R01`, `TAG-R09`: this area's own two tables, so its store is built here.
        self.tags: Tags = SqlTags(connection)
        self.category_names: CategoryNames = category_names
        self.audit: AuditTrail = audit
        # `OPS-R27`: the two files this area contributes to an export (`TAG-R21`).
        self.exporting: Exporting = exporting


class SqlDatabase:
    """The tags area's database: an engine, and a transaction per use case."""

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        trail: TrailWriter,
        category_names: CategoryNameReader,
        exporting: ExportingWriter,
    ) -> None:
        self._engine = engine
        self._trail = trail
        self._category_names = category_names
        self._exporting = exporting

    @asynccontextmanager
    async def repositories(self) -> AsyncIterator[Repositories]:
        """The repositories of one transaction, committed when the block ends well."""
        async with self._engine.connect() as connection, connection.begin():
            yield SqlRepositories(
                connection,
                category_names=self._category_names(connection),
                audit=self._trail(connection),
                exporting=self._exporting(connection),
            )

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_database(
    url: str,
    *,
    trail: TrailWriter,
    category_names: CategoryNameReader,
    exporting: ExportingWriter,
) -> SqlDatabase:
    """A database on `url`: the trail, and the reader of the names a scope is drawn by.

    Both are handed in for the reason this module's docstring gives: the trail is the identity
    area's table, and the names are the categories area's column (`TAG-R04`) — and the composition
    root is the only layer allowed to know both areas. `exporting` is this area's own adapter
    (`OPS-R27`, `TAG-R21`), handed in like the rest so that the composition root builds every
    database the same way.
    """
    return SqlDatabase(
        create_async_engine(url, poolclass=NullPool),
        trail=trail,
        category_names=category_names,
        exporting=exporting,
    )
