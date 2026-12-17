"""The ports the sync talks to its bank through (`SYN-R04`, `SYN-R05`), and the storage it needs.
One provider port, and the client in `adapters/` is its only implementation: SimpleFIN is the
provider this version has, and the port is what a second one would implement (`003` section 1). What
crosses it is the protocol's own shapes — the Access URL as text, and the answer as the records of
`sync.domain.reported` — so a use case names no status code, no header and no JSON key, and the
translations of everything that can go wrong on the wire are the adapter's. The other ports here
are the storage the connection lifecycle needs, and they follow the shape
`spendle.accounts.application.ports` uses: one protocol per thing a use case does, and a
`Database` that hands over every repository of one transaction. The cipher is deliberately **not**
declared here: `shared/application/ports.py` owns `CredentialCipher`, because the same cipher
guards the narration provider's key in phase 10 (`SYN-R09`, `LLM-R08`). Slice 3.5 adds two more,
and they are of two different kinds on purpose. `ReportedAccounts` is this area's own table and
its adapter is this area's; `LinkedAccounts` is the accounts area's, reached through a port the
composition root satisfies with that area's own writer — exactly as `AuditTrail` is, and for the
same reason (`PLAN.md` §3, `tests/unit/test_layering.py`). Slice 3.7 adds no port of its own: a
run is begun and finished through the `SyncRuns` the sync already writes, and its history is the
same port's read.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import date, datetime
from typing import Protocol, runtime_checkable

from spendle.shared.domain.matching import MatchableRow
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Viewer
from spendle.sync.domain.activity import ActivityFile
from spendle.sync.domain.connections import Connection
from spendle.sync.domain.mapping import ReportedAccount
from spendle.sync.domain.paypal import PayPalCredential
from spendle.sync.domain.plaid import (
    HeldKeys,
    PlaidAccount,
    PlaidChanges,
    PlaidExchange,
    PlaidItem,
    PlaidKeys,
)
from spendle.sync.domain.reported import ReportedSet
from spendle.sync.domain.runs import RunInProgress, SyncRun
from spendle.sync.domain.services import Service
from spendle.sync.domain.statement import StatementFile
from spendle.sync.domain.states import AttemptOutcome, ConnectionState


@runtime_checkable
class BankProvider(Protocol):
    """The bank, as the application calls it: one claim, and one read of an Account Set."""

    async def claim(self, address: str) -> str:
        """`SYN-R04`: one `POST` to `address`, and the Access URL the answer carries. Raises
        `AddressNotPublic` or `AddressNotResolvable` when the address is not one Spendle will call
        (`SYN-R03`) — before anything is sent — `ProviderRefused` for a status this client does
        not accept, `ProviderUnreachable` when the bank does not answer, and
        `ProviderAnswerUnreadable` when what it answered is not an Access URL.
        """
        ...

    async def accounts(self, access_url: str, *, since: datetime, until: datetime) -> ReportedSet:
        """`SYN-R24`, `SYN-R25`: the accounts and transactions one window holds. `since` is
        inclusive and `until` exclusive (`SYN-R23`), and both are instants: which instants they are
        is the caller's rule, so nothing behind this port decides a day boundary. The `pending`
        parameter is never sent, because version 1 has no pending state (`SYN-R25`).
        """
        ...


@runtime_checkable
class PayPal(Protocol):
    """`PPL-R01`, `PPL-R02`: the PayPal service, as the application calls it.

    A second provider port beside `BankProvider`, and deliberately not the same one. PayPal's read
    is not SimpleFIN's: there is no claim and no Access URL, the credential is the two values of the
    holder's own REST app (`PPL-R05`), and one read is a set of pieces and a balances call rather
    than one request (`PPL-R08`, `PPL-R09`). What crosses the port is the credential as the domain
    holds it and the answer as `sync.domain.reported` holds one, so no use case names a path, a
    parameter or a token. Its one implementation is `adapters.paypal.PayPalProvider`, and the
    composition root is the only thing that knows which class that is.
    """

    async def check_credential(self, credential: PayPalCredential) -> None:
        """`PPL-R02`, `PPL-R07`: prove a client ID and secret with exactly one token request.

        Raises `ProviderRefused` when PayPal will not accept them, `ProviderUnreachable` when it
        does not answer, and `ProviderAnswerUnreadable` when what it answered is not a token. A
        caller stores nothing in any of those cases, which is what `PPL-R02` asks for.
        """
        ...

    async def read(
        self, credential: PayPalCredential, *, since: datetime, until: datetime
    ) -> ReportedSet:
        """`PPL-R08` to `PPL-R11`: every piece of a window, page by page, and the balances.

        The same window rule as `BankProvider.accounts`: `since` is inclusive and `until` exclusive.
        Nothing is returned until every piece, every page and the balances have been read, which is
        the client's half of `PPL-R10`.
        """
        ...


@runtime_checkable
class Plaid(Protocol):
    """`PLD-R01`, `PLD-R06`: the Plaid service, as the application calls it.

    A third provider port beside `BankProvider` and `PayPal`, for the reason the second one is its
    own: Plaid's calls are not SimpleFIN's, the credential is the household's two keys rather than
    a connection's own, and what crosses the port is the keys as the domain holds them and an
    answer as the domain reads it, so no use case names a path or a header. Its one implementation
    is `adapters.plaid.PlaidProvider`, and the composition root is the only thing that knows which
    class that is.
    """

    async def check_keys(self, keys: PlaidKeys) -> None:
        """`PLD-R01`: prove the keys with exactly one call.

        Raises `PlaidRefused` when Plaid will not accept them, `ProviderUnreachable` when it does
        not answer, and `ProviderAnswerUnreadable` when what it answered cannot be read. A caller
        stores nothing in any of those cases.
        """
        ...

    async def link_token(
        self, keys: PlaidKeys, *, household_id: str, access_token: str | None = None
    ) -> str:
        """`PLD-R05`, `PLD-R06`: one link token for the household, which Link is opened with.

        With an `access_token` it is a token for update mode (`PLD-R08`): the Item's own, so Link
        repairs the login that already exists rather than making another.
        """
        ...

    async def exchange(self, keys: PlaidKeys, public_token: str) -> PlaidExchange:
        """`PLD-R07`: a public token for the access token and the Item's id, in one call."""
        ...

    async def accounts(self, keys: PlaidKeys, access_token: str) -> tuple[PlaidAccount, ...]:
        """`PLD-R11`: the Item's accounts, in one call to `/accounts/get`."""
        ...

    async def remove_item(self, keys: PlaidKeys, access_token: str) -> None:
        """`PLD-R20`: end the Item at Plaid with one call to `/item/remove`.

        Raises `PlaidRefused` when Plaid will not do it, `ProviderUnreachable` when it does not
        answer, and `ProviderAnswerUnreadable` when what it answered cannot be read.
        """
        ...

    async def changes(
        self, keys: PlaidKeys, access_token: str, *, cursor: str | None
    ) -> PlaidChanges:
        """`PLD-R09`, `PLD-R10`: every page of `/transactions/sync` from `cursor`, read as one.

        Nothing is returned until the last page is read, so a caller never holds half a read. A
        mutation answered during the read starts it again from `cursor`, at most three times, and a
        fourth fails with `PlaidDataKeptChanging`.
        """
        ...


@runtime_checkable
class PlaidKeysHeld(Protocol):
    """`PLD-R01`, `PLD-R02`, `PLD-R21`: the household's one set of Plaid keys, as it is stored.

    Nothing here returns a ciphertext, so a use case cannot write one down by accident
    (`SYN-R11`); the keys come back as the domain's own value, decrypted by the repository's cipher.
    """

    async def find(self, household_id: str) -> HeldKeys | None:
        """The household's keys and the facts about their check, or nothing when it holds none."""
        ...

    async def save(
        self, household_id: str, *, keys: PlaidKeys, checked_at: datetime, checked_by: str
    ) -> None:
        """The household's keys, written or replaced in one statement. No connection is touched."""
        ...


@runtime_checkable
class PlaidItems(Protocol):
    """`PLD-R07`: the Item of a Plaid connection, which is a fact about it and no secret."""

    async def add(self, connection_id: str, *, item_id: str) -> None:
        """The Item a new connection was made for, holding no cursor yet."""
        ...

    async def find(self, connection_id: str) -> PlaidItem:
        """`PLD-R09`: the connection's Item and the cursor its last stored sync ended at."""
        ...

    async def save_cursor(self, connection_id: str, *, cursor: str) -> None:
        """`PLD-R09`: the cursor a run ended at, written in the run's own transaction."""
        ...


@runtime_checkable
class Connections(Protocol):
    """The connections themselves (`SYN-R07` to `SYN-R13`). The port is the only thing that ever
    sees a credential. `add` is handed the Access URL and stores it encrypted (`SYN-R09`);
    `access_url` reads it back for a call; and `disconnect` deletes it in the same statement that
    marks the connection removed (`SYN-R12`). Nothing here returns the ciphertext, so no use case
    can write one down by accident (`SYN-R11`).
    """

    async def add(self, connection: Connection, *, access_url: str | None) -> None:
        """Store one connection, encrypting its credential when it has one (`SYN-R09`, `SYN-R58`).

        `access_url` is nothing for a connection by `FILE`: `SYN-R58` says such a connection holds
        no credential at all, and the column's own check refuses one, so the *caller* cannot hand
        one in by accident — a connection that reads files has no credential to store.
        """
        ...

    async def find_by_id(self, connection_id: str, *, household_id: str) -> Connection | None:
        """One connection of this household, or nothing (`SYN-R12`, `IDN-R49`). Scoped by the
        household like every other read: another household's connection is not found rather than
        found and refused, so no rule after this one can reach it.
        """
        ...

    async def all_in(self, household_id: str) -> list[Connection]:
        """The household's connections, oldest first, removed ones included (`SYN-R06`, `R13`)."""
        ...

    async def every_live(self) -> list[Connection]:
        """`SYN-R21`: every connection whose bank needs calling, oldest first, removed ones out.

        The day's job runs for the instance rather than for a household it was told about, and a
        connection carries its own household (`SYN-R07`), so what the job reads first is this —
        one list, with the removed connections already gone rather than filtered by the caller. A
        removed connection holds no credential at all (`SYN-R12`), so a pass that reached one
        could only refuse it.
        """
        ...

    async def count_live(self, household_id: str, *, service: Service) -> int:
        """`SYN-R06`: how many live connections of one service the household holds, which a removed
        one does not count as. The number is the service's own (`SYN-R53`), so this is what a claim
        reads before it claims: one service's connections cannot fill the room of another's.
        """
        ...

    async def access_url(self, connection_id: str) -> str:
        """The Access URL, decrypted, for the one call that needs it (`SYN-R08`, `SYN-R09`). Raises
        `CredentialUnreadable` when this instance cannot read the stored value, and
        `ConnectionIsGone` when the connection holds no credential at all (`SYN-R12`).
        """
        ...

    async def save_attempt(
        self,
        connection_id: str,
        *,
        at: datetime,
        outcome: AttemptOutcome,
        state: ConnectionState,
    ) -> None:
        """`SYN-R07`, `SYN-R32`, `SYN-R33`: the last attempt, the state it left, and its time. One
        write, because the three are one fact: `SYN-R07` asks for the time of the last attempt and
        its outcome, the outcome is exactly what decides the state (`SYN-R30`), and an attempt
        that succeeded is the time of the last successful sync as well — which is the time
        `SYN-R23`'s window and `SYN-R45`'s mark are both read from.
        """
        ...

    async def disconnect(self, connection_id: str) -> None:
        """`SYN-R12`, `SYN-R13`: mark the connection removed and delete its credential, in one
        statement.
        """
        ...

    async def refuse_plaid_keys(self, household_id: str, *, at: datetime) -> None:
        """`PLD-R18`: every live Plaid connection of the household is `NEEDS_ATTENTION`, because the
        keys are the household's. A removed connection holds no credential and is left as it is.
        """
        ...

    async def rename(self, connection_id: str, *, name: str) -> None:
        """`SYN-R01`, `SYN-R07`: change a connection's name, and nothing else about it.

        One column, because the name is the only fact of `SYN-R07` a form may change: the
        credential is replaced by a claim (`SYN-R33`), the state is the bank's answer, and the two
        times are records of calls that happened. The name's shape is decided before this is
        called (`check_name`), so what is stored is what the rule allowed and not what was typed.
        """
        ...

    async def reattach(self, connection_id: str, *, access_url: str, at: datetime) -> None:
        """`SYN-R33`, `PPL-R07`: a fresh credential, and the connection back to `ACTIVE`. The other
        half of `SYN-R32`'s "a later success returns it to `ACTIVE`": the way out of
        `NEEDS_REATTACH` is a new setup token, claimed successfully, so the state and the credential
        move together here as they do in `disconnect`. A PayPal connection reaches this through
        Edit's "new client ID and secret" (`PPL-R07`) with the credential's own stored text, and for
        the same reason: the check that proved the credential worked *is* an attempt that succeeded.
        """
        ...

    async def reactivate(self, connection_id: str, *, at: datetime) -> None:
        """`PLD-R08`, `SYN-R33`: back to `ACTIVE` with the credential untouched, and the attempt
        that proved it recorded. The credential is not replaced, so nothing here is encrypted.
        """
        ...

    async def remove(self, connection_id: str) -> None:
        """`SYN-R08`: abandon a staged connection, taking its row and its credential with it."""
        ...


@runtime_checkable
class ActivityFiles(Protocol):
    """`PPL-R20`, `PPL-R21`: the PayPal activity files a member imports, read whole.

    A port for the reason the accounts area's own file readers are (`PLAN.md` §3 puts a file reader
    in the adapters layer). What crosses it is the domain's own shape — a header and rows, each with
    the line it was read from — so the reader decides nothing and the columns' rules stay in one
    place.
    """

    def read(self, content: bytes) -> ActivityFile:
        """`PPL-R21`, `ACC-R45`: the file's header and rows, or a refusal of a file that stops.

        A file that cannot be read to its end is refused here rather than half-answered, which is
        what makes `ACC-R45`'s \"nothing from it was stored\" true rather than lucky.
        """
        ...


@runtime_checkable
class StatementFiles(Protocol):
    """`VNM-R04`, `VNM-R05`: the Venmo statements a member imports, read whole.

    A port for the reason `ActivityFiles` above is one (`PLAN.md` §3 puts a file reader in the
    adapters layer). What crosses it is the domain's own shape — every record the file holds, each
    with the line it was read from — so the reader decides nothing, and *finding* the header among
    those records stays a rule with the other rules (`sync.domain.statement`).
    """

    def read(self, content: bytes) -> StatementFile:
        """`VNM-R04`, `ACC-R45`: every record the file holds, or a refusal of a file that stops.

        A file that cannot be read to its end is refused here rather than half-answered, which is
        what makes `ACC-R45`'s "nothing from it was stored" true rather than lucky. The header is
        *not* chosen here: the records are handed over as the file wrote them, and which of them
        carries the column names is `VNM-R04`'s rule.
        """
        ...


#: `ACC-R25`, `PPL-R17`: one row of a file as the identity read needs it — the id this import minted
#: for it, the source id PayPal gave it, its date, its amount and its description. Five plain values
#: rather than a record, because a record of one area's may not cross into another's (`PLAN.md` §3,
#: `tests/unit/test_layering.py`), and the two identities `ACC-R25` names are read from them.
type RowIdentity = tuple[str, str, date, Money, str]


@runtime_checkable
class ImportedRows(Protocol):
    """`PPL-R23`, `ACC-R48`: what a file writes into the accounts area, and what it finds there.

    Two crossings, and both are about the accounts area's own table, so both are ports like
    `SyncedRows` and for the same reason (`PLAN.md` §3, `tests/unit/test_layering.py`): this area
    names no table of the accounts area's, and `spendle.accounts.adapters.imported` — built on this
    transaction's own connection — is what the composition root hands in, so the rows a file stored
    and the run that says so commit together (`SPD-R26`).
    """

    async def held_of(self, *, account_id: str, rows: Sequence[RowIdentity]) -> Mapping[str, str]:
        """`PPL-R17`, `ACC-R46`: the rows this account already holds, by the id of the row asked.

        Both identities are asked in one read — the source id a file gave a row (`PPL-R13`) and the
        fingerprint the accounts area makes of its date, amount and description (`ACC-R24`) —
        because `ACC-R46` counts a row a duplicate by either of them, so a file's row and the same
        row a sync stored are one row. The value is the id of the row the account already holds,
        **whatever its delete**: the identity is asked for and not the row's state, so a report can
        name the row a
        duplicate already is.
        """
        ...

    async def store(
        self,
        *,
        id: str,
        household_id: str,
        account_id: str,
        posted_date: date,
        amount: Money,
        description: str,
        source_id: str,
        at: datetime,
        file_name: str,
        member_id: str,
        payee: str | None = None,
        left_out_of_reports: bool = False,
    ) -> bool:
        """`PPL-R23`, `ACC-R48`: store the row a file gave, or say the account already holds it.

        The answer is what a report counts: `True` is a row added and `False` is a duplicate — the
        identity of `ACC-R25` — and neither is a failure. The origin is `IMPORT`, and the file's
        name and the member are written on the row, which is what `ACC-R48` asks a stored row to say
        about where it came from.
        """
        ...


@runtime_checkable
class TheMembers(Protocol):
    """`PPL-R23`: the name a member is read by, which is what a run's own sentence says.

    A port for the reason every port here is one: the member is the identity area's row, so this
    area names no table of it, and the composition root hands in that area's own reader. The
    approved run history draws an import as *Imported Download.CSV by Sam.*
    (`docs/mocks/phase-23-paypal/view-paypal.html`), and the name in it is the one the household
    sees a member by — the same name `IDN-R13` lets them change, read at the moment it is written.
    """

    async def display_name_of(self, member_id: str) -> str:
        """`IDN-R13`: the name this member is read by. Raises the identity area's own refusal when
        the id names nobody, which cannot happen for a member a request is signed in as (`IDN-R44`
        deactivates rather than deletes).
        """
        ...


@runtime_checkable
class ReadableAccountIds(Protocol):
    """`ACC-R09`, `ACC-R11`, `SYN-R45`, `DSH-R12`: which of the household's accounts a member may
    read.

    Slice 8.5 added this crossing, because `DSH-R12` makes a panel say when its synced figures are
    missing an account a source stopped naming — and saying it about an account the reader may not
    read is exactly what `DSH-R11` and `SPD-R12` forbid, so the mark has to be made *inside* the
    viewer's own scope rather than narrowed afterwards. Which accounts a member may read is the
    accounts area's rule and its table, and an area does not reach for another's (`PLAN.md` §3), so
    it arrives here as a port — the same shape, and for the same reason, as
    `spendle.bills.application.ports.ReadableAccounts`, which that area asks the same question of.
    The composition root hands in the accounts area's own adapter
    (`spendle.accounts.adapters.scope`) over this transaction's connection, so the ids and the rows
    they are judged against are read in one transaction and at one instant.
    """

    async def ids_of_the_accounts_the_member_may_read(
        self, *, household_id: str, member_id: str
    ) -> frozenset[str]:
        """`ACC-R09`, `ACC-R11`: the ids of this household's accounts this member may read."""
        ...


@runtime_checkable
class ReportedAccounts(Protocol):
    """`SYN-R14` to `SYN-R20`: what the source reported, and what the Owner decided about each one.
    One repository for both halves, because they are one row: `record` writes down the four facts
    of `SYN-R14` as a successful call answered them, and the three acts beside it change the one
    decision the row carries. A re-report updates what the source said and never touches the
    decision, which is what makes a mapping survive a sync (`SYN-R15`).
    """

    async def record(self, connection_id: str, *, accounts: Sequence[ReportedAccount]) -> None:
        """`SYN-R14`: the accounts a successful call reported, kept as the source stated them. Each
        record carries the row's own id, which is what a row that is not there yet is written
        with. The source's own id is the identity — the pair `(connection_id, source_account_id)`
        is unique — so a re-report updates what the source said and leaves the decision an Owner
        made about that row exactly as it was (`SYN-R15`).
        """
        ...

    async def all_for(self, connection_id: str) -> list[ReportedAccount]:
        """Every account one connection's bank reported, as the source's own order is read back."""
        ...

    async def find_by_id(
        self, reported_account_id: str, *, connection_id: str
    ) -> ReportedAccount | None:
        """One reported account of one connection, or nothing (`SYN-R18`)."""
        ...

    async def mappings_by_source_account(self, household_id: str) -> Mapping[str, str]:
        """`SYN-R19`: the household's mappings, keyed by source account id, valued by connection.
        One read for the whole household, because the duplicate rule is a fact about two
        connections: a row can only be judged against the mappings that are not its own by holding
        all of them.
        """
        ...

    async def map_to(
        self,
        reported_account_id: str,
        *,
        spendle_account_id: str,
        switch_over_date: date | None = None,
        switched_from_connection_id: str | None = None,
    ) -> None:
        """`SYN-R15`, `SYN-R62`: the decision, the account it names, and the switch-over facts of a
        mapping made onto an account that exists, in one write.
        """
        ...

    async def mapped_in(self, household_id: str) -> list[ReportedAccount]:
        """`SYN-R19`, `SYN-R59`: every reported account of the household that is mapped, by the
        connections it holds. A disconnect ends its mappings (`SYN-R12`), so each of these is
        fed by a live connection.
        """
        ...

    async def unmap_all_for(self, connection_id: str) -> None:
        """`SYN-R12`, `SYN-R13`: a disconnected connection ends every mapping it holds, which frees
        each account it fed to take another feed (`SYN-R60`). No account is touched.
        """
        ...

    async def ignore(self, reported_account_id: str) -> None:
        """`SYN-R16`: the decision to track nothing, which names no account at all."""
        ...

    async def unmap(self, reported_account_id: str) -> None:
        """`SYN-R20`: the mapping goes, and the reported account is open to another one. The linked
        account is not touched: it keeps every transaction, and what makes it no longer syncing is
        that no mapping names it.
        """
        ...

    async def remove_all_for(self, connection_id: str) -> None:
        """`SYN-R08`: the reported accounts go with the connection that reported them. Abandoning a
        staged connection takes its row and its credential; the accounts the source reported are
        the connection's own record of it, so they go too. The key that keeps this from taking
        anything else is the migration's: an account an Owner mapped carries the connection as
        well (`ON DELETE RESTRICT`), so a connection that has been mapped cannot be abandoned at
        all.
        """
        ...


@runtime_checkable
class LinkedAccounts(Protocol):
    """`SYN-R15` with `ACC-R01`: the account a mapping makes, which the accounts area owns. A port
    like `AuditTrail`, and for the same reason: the row is another area's table, and an area talks
    to its neighbours through ports rather than through their internals (`PLAN.md` §3). What
    crosses it are plain values — the mapping form's four fields, the connection, and the source's
    own id — so neither area has to name the other's records, and which writer is handed in is
    decided where everything else is, the composition root. The writer is built on this
    transaction's own connection, so the new account and the mapping that names it commit together
    (`SYN-R15`).
    """

    async def feedable(
        self, account_ids: Sequence[str] | None = None, *, viewer: Viewer
    ) -> list[tuple[str, str, str, bool, date | None, str | None]]:
        """`SYN-R60`: the household's accounts the viewer may read, as plain values.

        Each is `(id, name, type, is_active, newest posted date, the connection the account is
        linked to or nothing)`. The sync area names them as
        `FeedableAccount` (`spendle.sync.domain.feeds`).

        Every account of the household the viewer may read when no id is named, and only the ones
        named otherwise. An account the viewer may not read is absent, as `ACC-R11` says: one
        answer for "not there" and "not yours to know".
        """
        ...

    async def link(self, *, account_id: str, connection_id: str, source_account_id: str) -> None:
        """`SYN-R60`, `SYN-R61`: an account that exists takes a feed. Its connection and the
        source's own id are written together, as `a_linked_account_carries_both` requires, and
        nothing else of the account moves: not its rows, its splits, its links, its categories
        or its tags (`SPD-R18`).
        """
        ...

    async def add(
        self,
        *,
        id: str,
        name: str,
        type: str,
        visibility: str,
        owner_member_id: str,
        connection_id: str,
        source_account_id: str,
        at: datetime,
        viewer: Viewer,
    ) -> str:
        """Make the linked account and answer its id, or refuse it by the accounts area's own rules.
        `ACC-R02` to `ACC-R05` are applied where they are written — a type out of the six, a name
        no active account holds, the visibility, and the role a linked account needs — and the
        refusals are the accounts area's, so a mapping is refused in the same words as an account
        made by hand. The household is the viewer's, as it is for every other account this area
        makes.
        """
        ...


@runtime_checkable
class SyncedRows(Protocol):
    """`SYN-R34` to `SYN-R40`: what a sync writes into the accounts area.

    Two rows, and both are another area's tables: a transaction, and the balance a linked account
    is shown with. A port like `LinkedAccounts` and for the same reason (`PLAN.md` §3,
    `tests/unit/test_layering.py`): this area names no table of the accounts area's, and
    `spendle.accounts.adapters.synced` — built on this transaction's own connection — is what the
    composition root hands in, so everything one sync writes commits together (`SPD-R26`). What
    crosses it are plain values rather than records, so neither area names the other's types.
    """

    async def add_transaction(
        self,
        *,
        id: str,
        household_id: str,
        account_id: str,
        posted_date: date,
        amount: Money,
        description: str,
        source_id: str,
        at: datetime,
        payee: str | None = None,
        category_id: str | None = None,
        left_out_of_reports: bool = False,
    ) -> bool:
        """`SYN-R34`, `SYN-R38`: store one transaction, or say the account already holds its row.

        The answer is what a run counts: `True` is a row added and `False` is a duplicate — the
        identity of `ACC-R25`, by the account and the source id — and neither is a failure.
        Nothing here updates a stored row, which is how a sync never rewrites one (`SYN-R38`,
        `SYN-R40`). That is also what `PPL-R15`'s "a sync SHALL NOT set it again on a row it has
        already stored" (`SPD-R18`) comes to: a row the account holds keeps the flag a member left
        on it, because the row is not written at all.


        `category_id` is what the household's rules gave this row (`CAT-R16`), decided by the sync
        itself and not by the writer: a source's answer states no category, so what a synced row
        is categorized as is a rule's answer or nothing. `left_out_of_reports` is the same shape of
        fact — `ACC-R23`'s flag, decided by the sync from the source's own vocabulary (`PPL-R15`),
        and written only for a row that is new.
        """
        ...

    async def mark(
        self, *, account_id: str, source_ids: Sequence[str], mark: str, at: datetime
    ) -> int:
        """`ACC-R80`, `PLD-R16`: the bank's later word on rows the account holds, and how many.

        Only the two mark columns of a row of origin `SYNC` move, and `WITHDRAWN` wins over
        `CHANGED` (`SYN-R40`, `SYN-R44`). The answer is the number of rows the account holds under
        these source ids, which is what a run counts: an id it never stored counts nothing.
        """
        ...

    async def record_balance(
        self,
        *,
        id: str,
        account_id: str,
        balance: Money,
        balance_date: date,
        taken_at: datetime,
        synced_at: datetime,
    ) -> None:
        """`SYN-R39`, `ACC-R14`: one report of a linked account's balance, on its own date.

        `taken_at` is when the source said the balance was taken and `synced_at` is when this sync
        ran, the two facts `ACC-R16` shows together. A day already reported is written again
        rather than duplicated — the schema's key is the account and the balance date — so an id
        that names a row already there is not the id the row keeps.
        """
        ...


@runtime_checkable
class RuleCategories(Protocol):
    """`CAT-R16`: the category a household's rules give a transaction that carries none.

    A port of this area's, satisfied by the categories area's own adapter
    (`spendle.categories.adapters.choosing.SqlRuleCategories`) over this transaction's own
    connection, so the category a rule gives a synced row commits with the row and the run's
    counts. What crosses it are plain values: the five facts a rule reads in, a category id or
    nothing out.


    The sync asks for every row it is about to store, because a synced row never carries a
    category when it arrives (`SYN-R34`) — which is exactly the state `CAT-R16` applies a rule in.
    """

    async def category_for(
        self,
        *,
        household_id: str,
        account_id: str,
        description: str,
        amount: Money,
        payee: str | None = None,
    ) -> str | None:
        """`CAT-R15`: the first matching rule's category, or nothing at all."""
        ...


@runtime_checkable
class BillMatching(Protocol):
    """`BIL-R22`, `BIL-R25`: the dates of the household's bills a synced row may have paid.

    A port of this area's, satisfied by the bills area's own adapter
    (`spendle.bills.adapters.matching.SqlBillMatching`) over this transaction's own connection —
    so the payment a row makes commits with the run that stored it — exactly as `RuleCategories`
    is satisfied by the categories area for a synced row's category. What crosses it is the record
    `spendle.shared.domain.matching` names, which the sync fills from what it has just stored.
    """

    async def match(self, rows: Sequence[MatchableRow], *, household_id: str) -> None:
        """`BIL-R22`: pay whatever these rows pay, and change nothing about them (`BIL-R28`)."""
        ...


@runtime_checkable
class TheInsightsRun(Protocol):
    """`INS-R09`: the engine run this area asks for after a sync of its own has succeeded.

    A port of this area's, satisfied by the insights area's run through
    `spendle.insights.adapters.after_a_sync` — the arrangement `BillMatching` above already has, of
    one area demanding a fact and the area that owns what answers it satisfying the demand. It
    answers nothing, because this area's own answer is its `SyncRun` and a finding is no fact about
    a sync, and it is handed nothing, because a run resolves the household itself (`IDN-R04`).



    **It is asked after this act's transaction, not inside it.** The engine reads the rows this run
    has just written, through a transaction of its own, and a second transaction cannot see rows the
    first has not committed: a call made inside the sync's block would read the household's old data
    and `INS-S09`'s "any new finding is present" would be false. So `synchronise` asks it once the
    run's rows are committed (`SPD-R26`), and only for a run that succeeded — a failed sync, a
    refused connection and a connection passed over by the day's job all store nothing for a rule to
    find.
    """

    async def __call__(self) -> None:
        """`INS-R09`: run the engine over the household's data as it now stands."""
        ...


@runtime_checkable
class SyncRuns(Protocol):
    """`SYN-R47`, `SYN-R48`: the record of each run — written twice, and read as a history.

    Three writes and a read, and the two writes are the two halves of one row (`SYN-R27`): a run
    is **begun** before the bank is called, so a sync that is happening is a row the next request
    can meet, and **finished** when it ends, with what it did. The read is the Owner's history of
    one connection (`SYN-R48`).
    """

    async def begin(self, run: RunInProgress) -> None:
        """`SYN-R27`: write the run down as started.

        Raises `SyncAlreadyRunning` when this connection already has one in progress, which is
        what the schema's partial unique index refuses: one unfinished run per connection, so a
        second sync is refused rather than queued.
        """
        ...

    async def finish(self, run: SyncRun) -> None:
        """`SYN-R47`: complete the run begun here — its end, its outcome, its counts, its sentence.

        Written in the same transaction as the rows the run stored (`SPD-R26`), so what it did and
        the word that it did it cannot become one without the other.
        """
        ...

    async def recent_for(self, connection_id: str, *, limit: int) -> list[SyncRun]:
        """`SYN-R48`: one connection's runs that have ended, newest first, at most `limit` of them.

        Only runs that ended: a run in progress has no outcome and no end to show, and what an
        Owner needs to read about *that* is the connection's own state. The order is the start
        time's, and the bound is the caller's — `RECENT_RUNS` is the rule's.
        """
        ...

    async def skipped_before_the_switch(self, connection_id: str) -> int:
        """`SYN-R63`: the sum of `before_the_switch` over every run of this connection, which is the
        number of rows its feed did not store for being dated on or before a switch-over date.
        """
        ...

    async def last_started_at(self, connection_id: str) -> datetime | None:
        """`SYN-R22`: when this connection's last run that ended began, or nothing if none has.

        A run still in progress is *not* counted, and deliberately: a second sync of a connection
        that is being synced is `SYN-R27`'s own refusal (`SyncAlreadyRunning`), and the hour
        between runs is about syncs that have happened rather than about one that is happening.
        What this reads is the run's own row rather than the connection's last attempt, because an
        attempt is also what a validation call writes (`SYN-R08`) — and a connection that has only
        been validated has not been synced at all.
        """
        ...


@runtime_checkable
class Households(Protocol):
    """`SPD-R06`, `SYN-R23`, `SYN-R35`: the household's own time zone.

    A port for the reason every port here is one: the household is the identity area's row, so
    this area names no table of it, and the composition root hands in that area's own reader. One
    fact is what a sync needs — where the household is — because every date it stores is that
    household's (`SYN-R35`) and so is every boundary it asks the bank for (`SYN-R23`). The zone on
    a viewer is deliberately not used for either: it is the *member's* own display zone, which
    `IDN-R13` lets them set to something the household does not live in.
    """

    async def time_zone_of(self, household_id: str) -> str:
        """The zone the household keeps its dates in (`IDN-R11`)."""
        ...

    async def sync_hour_of(self, household_id: str) -> int:
        """`SYN-R21`: the hour of the household's own day the daily sync runs at.

        A read of one column and no rule of its own — whether an hour is a valid one is decided
        where it is written (`IDN-R11`, `SYN-R21`) — so the value a job reads is the value an
        Owner set.
        """
        ...

    async def currency_of(self, household_id: str) -> str:
        """`VNM-R09`, `SPD-R07`: the one currency the household's money is in.

        Read by the import of a statement, which carries no currency of its own: Venmo writes one in
        US dollars and nothing else, so a household whose money is in anything else is refused the
        file with its own currency named (`check_the_households_currency`). Setup offers no choice
        of currency (`IDN-R03`), and this is the row's own value rather than the constant, so a
        household whose money is not the one this version offers is a fact a reader can still see.
        """
        ...


@runtime_checkable
class AuditTrail(Protocol):
    """The one trail every act is appended to (`IDN-R51`, `SYN-R12`). A port like the accounts
    area's, and the trail is not this area's table: the acts of every area are appended to one
    trail (`IDN-R51`), so an area writes through a port and never through another area's adapter.
    Which writer that is, is decided where everything else is — the composition root.
    """

    async def record(
        self,
        *,
        id: str,
        household_id: str,
        acting_member_id: str | None,
        kind: str,
        at: datetime,
        details: Mapping[str, object],
    ) -> None:
        """Append one act, and nothing here changes or removes one (`IDN-R52`)."""
        ...


@runtime_checkable
class Repositories(Protocol):
    """Every repository one transaction hands over."""

    connections: Connections
    #: `PLD-R01`: the household's one set of Plaid keys.
    plaid_keys: PlaidKeysHeld
    #: `PLD-R07`: the Item each Plaid connection was made for.
    plaid_items: PlaidItems
    reported: ReportedAccounts
    linked: LinkedAccounts
    synced: SyncedRows
    runs: SyncRuns
    households: Households
    rules: RuleCategories
    #: `PPL-R23`, `ACC-R48`: the rows a member's activity file stores, and what an account already
    #: holds of them. The accounts area's own table, handed in the same way and for the same reason
    #: as `synced` above.
    imported: ImportedRows
    #: `PPL-R23`: the name the importing member is read by, which is what a run's sentence says. The
    #: identity area's own row, handed in the same way and for the same reason as `households`.
    members: TheMembers
    #: `BIL-R25`: the dates a row this run stored may have paid, handed in the same way and for
    #: the same reason — a bill is the bills area's row.
    bill_matching: BillMatching
    #: `SYN-R45`, `DSH-R12`: which of this household's accounts the asking member may read, handed
    #: in the same way and for the same reason — visibility is the accounts area's rule.
    readable_accounts: ReadableAccountIds
    audit: AuditTrail


@runtime_checkable
class Database(Protocol):
    """The database, as a series of transactions (`SPD-R26`)."""

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...
