"""The database behind the identity ports: one transaction, and the repositories over it.

`PLAN.md` section 3 puts SQLAlchemy in the adapters layer, so the statements live here and the use
cases see ports. `repositories()` is one transaction: everything the block writes commits together
or not at all (`SPD-R26`), which is what `IDN-R02` and `IDN-R23` need.

The engine is poolless. An asyncpg connection belongs to the event loop that made it, and the tests
build an application per test, each in a loop of its own; a pool would hand a connection from one
loop to another and fail in a way that reads like a database fault. One connection per transaction
is the cost, and a household instance does not notice it.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.identity.adapters.households import SqlHouseholds
from spendle.identity.adapters.invitations import SqlInvitations
from spendle.identity.adapters.members import SqlMembers
from spendle.identity.adapters.resets import SqlResets
from spendle.identity.adapters.sessions import SqlSessions
from spendle.identity.adapters.sign_in_attempts import SqlSignInAttempts
from spendle.identity.application.ports import (
    AuditTrail,
    Households,
    Invitations,
    Members,
    Repositories,
    Resets,
    Sessions,
    SignInAttempts,
    StartingCategories,
)

#: How a transaction's connection becomes the writer of `CAT-R03`'s set: handed in by the
#: composition root, which is the only layer allowed to know that the set is the categories area's.
type StartingWriter = Callable[[AsyncConnection], StartingCategories]


class SqlRepositories:
    """Every repository of one transaction, all sharing its connection.

    The seven are named by their port, which is what makes this the one thing a use case sees: a
    repository can grow a method the ports do not name, and the use case still cannot reach it. The
    eighth is `CAT-R03`'s set, which is the categories area's table and arrives as a port.
    """

    def __init__(self, connection: AsyncConnection, *, starting: StartingCategories) -> None:
        self.households: Households = SqlHouseholds(connection)
        self.members: Members = SqlMembers(connection)
        self.sessions: Sessions = SqlSessions(connection)
        self.invitations: Invitations = SqlInvitations(connection)
        self.resets: Resets = SqlResets(connection)
        self.sign_in_attempts: SignInAttempts = SqlSignInAttempts(connection)
        self.starting: StartingCategories = starting
        self.audit: AuditTrail = SqlAuditTrail(connection)


class SqlDatabase:
    """The application's database: an engine, and a transaction per use case."""

    def __init__(self, engine: AsyncEngine, *, starting: StartingWriter) -> None:
        self._engine = engine
        self._starting = starting

    @asynccontextmanager
    async def repositories(self) -> AsyncIterator[Repositories]:
        """The repositories of one transaction, committed when the block ends well."""
        async with self._engine.connect() as connection, connection.begin():
            yield SqlRepositories(connection, starting=self._starting(connection))

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_database(url: str, *, starting: StartingWriter) -> SqlDatabase:
    """A database on `url`, with no pool behind it (see this module's docstring).

    `starting` is the writer of `CAT-R03`'s set, handed in for the reason the other areas' writers
    are: the categories are `004`'s table, this area names none of it, and the composition root is
    the only layer allowed to know both areas.
    """
    return SqlDatabase(create_async_engine(url, poolclass=NullPool), starting=starting)
