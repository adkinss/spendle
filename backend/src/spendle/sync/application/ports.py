"""The ports the sync talks to its bank through (`SYN-R04`, `SYN-R05`), and the storage it needs.

One provider port, and the client in `adapters/` is its only implementation: SimpleFIN is the
provider this version has, and the port is what a second one would implement (`003` section 1). What
crosses it is the protocol's own shapes — the Access URL as text, and the answer as the records of
`sync.domain.reported` — so a use case names no status code, no header and no JSON key, and the
translations of everything that can go wrong on the wire are the adapter's.

The other ports here are the storage the connection lifecycle needs, and they follow the shape
`spendle.accounts.application.ports` uses: one protocol per thing a use case does, and a `Database`
that hands over every repository of one transaction. The cipher is deliberately **not** declared
here: `shared/application/ports.py` owns `CredentialCipher`, because the same cipher guards the
narration provider's key in phase 10 (`SYN-R09`, `LLM-R08`).
"""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, runtime_checkable

from spendle.sync.domain.connections import Connection
from spendle.sync.domain.reported import ReportedSet
from spendle.sync.domain.states import AttemptOutcome, ConnectionState


@runtime_checkable
class BankProvider(Protocol):
    """The bank, as the application calls it: one claim, and one read of an Account Set."""

    async def claim(self, address: str) -> str:
        """`SYN-R04`: one `POST` to `address`, and the Access URL the answer carries.

        Raises `AddressNotPublic` or `AddressNotResolvable` when the address is not one Spendle will
        call (`SYN-R03`) — before anything is sent — `ProviderRefused` for a status this client does
        not accept, `ProviderUnreachable` when the bank does not answer, and
        `ProviderAnswerUnreadable` when what it answered is not an Access URL.
        """
        ...

    async def accounts(self, access_url: str, *, since: datetime, until: datetime) -> ReportedSet:
        """`SYN-R24`, `SYN-R25`: the accounts and transactions one window holds.

        `since` is inclusive and `until` exclusive (`SYN-R23`), and both are instants: which
        instants they are is the caller's rule, so nothing behind this port decides a day
        boundary. The `pending` parameter is never sent, because version 1 has no pending state
        (`SYN-R25`).
        """
        ...


@runtime_checkable
class Connections(Protocol):
    """The connections themselves (`SYN-R07` to `SYN-R13`).

    The port is the only thing that ever sees a credential. `add` is handed the Access URL and
    stores it encrypted (`SYN-R09`); `access_url` reads it back for a call; and `disconnect` deletes
    it in the same statement that marks the connection removed (`SYN-R12`). Nothing here returns the
    ciphertext, so no use case can write one down by accident (`SYN-R11`).
    """

    async def add(self, connection: Connection, *, access_url: str) -> None:
        """Store one connection and its credential, encrypting the Access URL (`SYN-R09`)."""
        ...

    async def find_by_id(self, connection_id: str, *, household_id: str) -> Connection | None:
        """One connection of this household, or nothing (`SYN-R12`, `IDN-R49`).

        Scoped by the household like every other read: another household's connection is not found
        rather than found and refused, so no rule after this one can reach it.
        """
        ...

    async def all_in(self, household_id: str) -> list[Connection]:
        """The household's connections, oldest first, removed ones included (`SYN-R06`, `R13`)."""
        ...

    async def count_live(self, household_id: str) -> int:
        """`SYN-R06`: how many connections the household holds, which a removed one does not count
        as.
        """
        ...

    async def access_url(self, connection_id: str) -> str:
        """The Access URL, decrypted, for the one call that needs it (`SYN-R08`, `SYN-R09`).

        Raises `CredentialUnreadable` when this instance cannot read the stored value, and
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
        """`SYN-R07`, `SYN-R32`, `SYN-R33`: the last attempt, and the state it left behind.

        One write, because the two are one fact: `SYN-R07` asks for the time of the last attempt and
        its outcome, and the outcome is exactly what decides the state (`SYN-R30`).
        """
        ...

    async def disconnect(self, connection_id: str) -> None:
        """`SYN-R12`, `SYN-R13`: mark the connection removed and delete its credential, in one
        statement.
        """
        ...

    async def reattach(self, connection_id: str, *, access_url: str, at: datetime) -> None:
        """`SYN-R33`: a fresh credential, and the connection back to `ACTIVE`.

        The other half of `SYN-R32`'s "a later success returns it to `ACTIVE`": the way out of
        `NEEDS_REATTACH` is a new setup token, claimed successfully, so the state and the credential
        move together here as they do in `disconnect`.
        """
        ...

    async def remove(self, connection_id: str) -> None:
        """`SYN-R08`: abandon a staged connection, taking its row and its credential with it."""
        ...


@runtime_checkable
class AuditTrail(Protocol):
    """The one trail every act is appended to (`IDN-R51`, `SYN-R12`).

    A port like the accounts area's, and the trail is not this area's table: the acts of every area
    are appended to one trail (`IDN-R51`), so an area writes through a port and never through
    another area's adapter. Which writer that is, is decided where everything else is — the
    composition root.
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
    audit: AuditTrail


@runtime_checkable
class Database(Protocol):
    """The database, as a series of transactions (`SPD-R26`)."""

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...
