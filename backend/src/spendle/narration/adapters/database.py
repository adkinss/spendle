"""The database behind the narration ports: one transaction, and the repositories over it.

`PLAN.md` section 3 puts SQLAlchemy in the adapters layer, so the statements live in this package's
sibling modules and the use cases see ports. `repositories()` is one transaction: everything the
block writes commits together or not at all (`SPD-R26`), which is what `LLM-R05` asks for — a change
to the settings and the record of it cannot become one without the other.

**The cipher is built once, by the composition root.** `AesGcmCipher(settings.encryption_key)` is
handed in here and reaches the settings repository, which is the only thing in this application that
ever holds the narration provider's key (`LLM-R08`) — the same cipher, from the same key, that
guards the bank's Access URL (`SYN-R09`). It arrives as a port (`CredentialCipher`), so this module
names no class and no library.

**The trail and the household's zone come in from outside**, exactly as they do for the sync area:
every area appends its acts to one trail (`IDN-R51`), and the household is the identity area's row,
so both are ports here and the composition root hands in that area's own adapters over this
transaction's connection. The engine is poolless, for the reason
`spendle.identity.adapters.database`
records: an asyncpg connection belongs to the event loop that made it, and the tests build an
application per test, each in a loop of its own.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.narration.adapters.calls import SqlNarrationCalls
from spendle.narration.adapters.narrations import SqlNarrations
from spendle.narration.adapters.settings import SqlNarrationSettings
from spendle.narration.application.ports import (
    AuditTrail,
    Households,
    Repositories,
    TheCalls,
    TheHouseholdMembers,
    TheNarrations,
    TheSettings,
)
from spendle.shared.application.ports import CredentialCipher

#: How a transaction's connection becomes the trail's writer: handed in by the composition root.
type TrailWriter = Callable[[AsyncConnection], AuditTrail]
#: How a transaction's connection becomes the reader of the household's own zone (`SPD-R06`): the
#: identity area's adapter, handed in here because the household is that area's row.
type HouseholdReader = Callable[[AsyncConnection], Households]
#: How a transaction's connection becomes the reader of the household's members (`LLM-R24`): the
#: identity area's adapter again, for the same reason — a member is that area's row, and the name a
#: record is read with is resolved where the member is stored.
type MemberReader = Callable[[AsyncConnection], TheHouseholdMembers]


class SqlRepositories:
    """Every repository of one transaction, all sharing its connection."""

    def __init__(
        self,
        connection: AsyncConnection,
        *,
        cipher: CredentialCipher,
        audit: AuditTrail,
        households: Households,
        members: TheHouseholdMembers,
    ) -> None:
        self.settings: TheSettings = SqlNarrationSettings(connection, cipher=cipher)
        self.calls: TheCalls = SqlNarrationCalls(connection)
        self.narrations: TheNarrations = SqlNarrations(connection)
        self.members: TheHouseholdMembers = members
        self.households: Households = households
        self.audit: AuditTrail = audit


class SqlDatabase:
    """The narration area's database: an engine, and a transaction per use case."""

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        trail: TrailWriter,
        cipher: CredentialCipher,
        households: HouseholdReader,
        members: MemberReader,
    ) -> None:
        self._engine = engine
        self._trail = trail
        self._cipher = cipher
        self._households = households
        self._members = members

    @asynccontextmanager
    async def repositories(self) -> AsyncIterator[Repositories]:
        """The repositories of one transaction, committed when the block ends well."""
        async with self._engine.connect() as connection, connection.begin():
            yield SqlRepositories(
                connection,
                cipher=self._cipher,
                audit=self._trail(connection),
                households=self._households(connection),
                members=self._members(connection),
            )

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_database(
    url: str,
    *,
    trail: TrailWriter,
    cipher: CredentialCipher,
    households: HouseholdReader,
    members: MemberReader,
) -> SqlDatabase:
    """A database on `url`, with no pool behind it (see this module's docstring).

    `trail`, `households` and `members` are the identity area's own adapters, handed in for the
    reason the sync area's are: the trail is not this area's table and neither is the household or
    its members, and the composition root is the only layer allowed to know both areas.
    """
    return SqlDatabase(
        create_async_engine(url, poolclass=NullPool),
        trail=trail,
        cipher=cipher,
        households=households,
        members=members,
    )
