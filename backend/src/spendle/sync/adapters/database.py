"""The database behind the sync ports: one transaction, the repositories over it, and the cipher.
`PLAN.md` section 3 puts SQLAlchemy in the adapters layer, so the statements live in this
package's sibling modules and the use cases see ports. `repositories()` is one transaction:
everything the block writes commits together or not at all (`SPD-R26`), which is what `SYN-R12`
asks for — the credential is deleted in the same transaction that marks the connection removed, so
the two cannot become one without the other. **The cipher is built once, by the composition
root.** `AesGcmCipher(settings.encryption_key)` is handed in here and reaches the connections
repository, which is the only thing in the application that ever holds a credential (`SYN-R09`).
It arrives as a port (`CredentialCipher`), so this module names no class and no library. **The
audit trail comes in from outside**, exactly as it does for the accounts area: every area appends
its acts to one trail (`IDN-R51`), and the trail is neither this area's table nor its adapter, so
this area declares an `AuditTrail` port and the composition root hands in a writer built on this
transaction's own connection — so the record of a disconnect commits with the disconnect. Slice
3.5 hands in a second writer the same way. A mapping makes a Spendle account (`SYN-R15`), the
account is the accounts area's table, and this area may not reach for it (`PLAN.md` §3), so
`LinkedAccounts` is a port here and `SqlLinkedAccounts` — the accounts area's own writer over this
same connection — is what the composition root passes. The engine is poolless, for the reason
`spendle.identity.adapters.database` records: an asyncpg connection belongs to the event loop that
made it, and the tests build an application per test, each in a loop of its own.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.shared.application.ports import CredentialCipher
from spendle.sync.adapters.connections import SqlConnections
from spendle.sync.adapters.plaid_items import SqlPlaidItems
from spendle.sync.adapters.plaid_keys import SqlPlaidKeys
from spendle.sync.adapters.reported import SqlReportedAccounts
from spendle.sync.adapters.runs import SqlSyncRuns
from spendle.sync.application.ports import (
    AuditTrail,
    BillMatching,
    Connections,
    Households,
    ImportedRows,
    LinkedAccounts,
    PlaidItems,
    PlaidKeysHeld,
    ReadableAccountIds,
    ReportedAccounts,
    Repositories,
    RuleCategories,
    SyncedRows,
    SyncRuns,
    TheMembers,
)

#: How a transaction's connection becomes the trail's writer: handed in by the composition root.
type TrailWriter = Callable[[AsyncConnection], AuditTrail]
#: How a transaction's connection becomes the accounts writer a mapping makes its account through
#: (`SYN-R15`): handed in by the composition root, the only layer allowed to know both areas.
type LinkedWriter = Callable[[AsyncConnection], LinkedAccounts]
#: How a transaction's connection becomes the writer a sync stores its rows through (`SYN-R34` to
#: `SYN-R40`): handed in the same way, and for the same reason.
type SyncedWriter = Callable[[AsyncConnection], SyncedRows]
#: How a transaction's connection becomes the engine a synced row's category is chosen by
#: (`CAT-R16`): the categories area's own adapter, handed in because a rule is that area's record.
type RuleChooser = Callable[[AsyncConnection], RuleCategories]
#: How a transaction's connection becomes the matcher a stored row is judged by (`BIL-R25`): the
#: bills area's own adapter, handed in for the same reason — a bill is that area's record.
type Matcher = Callable[[AsyncConnection], BillMatching]
#: How a transaction's connection becomes the reader of the household's own zone (`SYN-R23`): the
#: identity area's, handed in here because the household is that area's row.
type HouseholdReader = Callable[[AsyncConnection], Households]
#: How a transaction's connection becomes the reader of who may read an account (`ACC-R09`,
#: `SYN-R45`): the accounts area's own adapter, handed in here because visibility is that area's
#: rule and this area has to make the mark inside one viewer's scope rather than narrow it later.
type ReadableReader = Callable[[AsyncConnection], ReadableAccountIds]
#: How a transaction's connection becomes the writer a member's activity file stores rows through
#: (`PPL-R23`, `ACC-R48`): the accounts area's own writer, handed in as `synced` is.
type ImportedWriter = Callable[[AsyncConnection], ImportedRows]
#: How a transaction's connection becomes the reader of a member's name (`PPL-R23`): the identity
#: area's, handed in here because the member is that area's row.
type MemberReader = Callable[[AsyncConnection], TheMembers]


class SqlRepositories:
    """Every repository of one transaction, all sharing its connection."""

    def __init__(
        self,
        connection: AsyncConnection,
        *,
        cipher: CredentialCipher,
        audit: AuditTrail,
        linked: LinkedAccounts,
        synced: SyncedRows,
        imported: ImportedRows,
        members: TheMembers,
        households: Households,
        rules: RuleCategories,
        bill_matching: BillMatching,
        readable_accounts: ReadableAccountIds,
    ) -> None:
        self.connections: Connections = SqlConnections(connection, cipher=cipher)
        self.plaid_keys: PlaidKeysHeld = SqlPlaidKeys(connection, cipher=cipher)
        self.plaid_items: PlaidItems = SqlPlaidItems(connection)
        self.reported: ReportedAccounts = SqlReportedAccounts(connection)
        self.runs: SyncRuns = SqlSyncRuns(connection)
        self.linked: LinkedAccounts = linked
        self.synced: SyncedRows = synced
        self.imported: ImportedRows = imported
        self.members: TheMembers = members
        self.households: Households = households
        self.rules: RuleCategories = rules
        self.bill_matching: BillMatching = bill_matching
        self.readable_accounts: ReadableAccountIds = readable_accounts
        self.audit: AuditTrail = audit


class SqlDatabase:
    """The sync area's database: an engine, and a transaction per use case."""

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        trail: TrailWriter,
        cipher: CredentialCipher,
        linked: LinkedWriter,
        synced: SyncedWriter,
        imported: ImportedWriter,
        members: MemberReader,
        households: HouseholdReader,
        rules: RuleChooser,
        matching: Matcher,
        readable: ReadableReader,
    ) -> None:
        self._engine = engine
        self._trail = trail
        self._cipher = cipher
        self._linked = linked
        self._synced = synced
        self._imported = imported
        self._members = members
        self._households = households
        self._rules = rules
        self._matching = matching
        self._readable = readable

    @asynccontextmanager
    async def repositories(self) -> AsyncIterator[Repositories]:
        """The repositories of one transaction, committed when the block ends well."""
        async with self._engine.connect() as connection, connection.begin():
            yield SqlRepositories(
                connection,
                cipher=self._cipher,
                audit=self._trail(connection),
                linked=self._linked(connection),
                synced=self._synced(connection),
                imported=self._imported(connection),
                members=self._members(connection),
                households=self._households(connection),
                rules=self._rules(connection),
                bill_matching=self._matching(connection),
                readable_accounts=self._readable(connection),
            )

    async def dispose(self) -> None:
        """Close the engine when the application stops."""
        await self._engine.dispose()


def create_database(
    url: str,
    *,
    trail: TrailWriter,
    cipher: CredentialCipher,
    linked: LinkedWriter,
    synced: SyncedWriter,
    imported: ImportedWriter,
    members: MemberReader,
    households: HouseholdReader,
    rules: RuleChooser,
    matching: Matcher,
    readable: ReadableReader,
) -> SqlDatabase:
    """A database on `url`, writing the trail through `trail` and encrypting with `cipher`. `linked`
    and `synced` are the accounts area's writers, `households` the identity area's reader, `rules`
    the categories area's engine and `matching` the bills area's matcher, all handed in for the
    reason `trail` is: a mapping makes an account, a sync stores rows in that area's tables, the
    household's own zone is that area's row, what a rule gives a synced row is that area's answer
    (`CAT-R16`), and what a stored row pays is that area's answer too (`BIL-R25`). `readable` is the
    accounts area's reader of who may read an account, handed in for the same reason and since slice
    8.5, which needs `SYN-R45`'s mark made inside one viewer's scope (`DSH-R12`). `imported` is the
    accounts area's writer for a member's own file (`PPL-R23`) and `members` the identity area's
    reader of a member's name, handed in the same way and for the same reason.
    """
    return SqlDatabase(
        create_async_engine(url, poolclass=NullPool),
        trail=trail,
        cipher=cipher,
        linked=linked,
        synced=synced,
        imported=imported,
        members=members,
        households=households,
        rules=rules,
        matching=matching,
        readable=readable,
    )
