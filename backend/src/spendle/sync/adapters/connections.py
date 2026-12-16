"""The connections, as the schema holds them (`SYN-R07` to `SYN-R13`).

This is the only place a credential is ever seen. `add` is handed the Access URL and stores
`cipher.encrypt(...)` of it (`SYN-R09`); `access_url` decrypts one back for a call; and `disconnect`
sets the state and writes NULL over the ciphertext **in one statement**, which is what `SYN-R12`
asks for and what the row's own check refuses to let be two. Nothing here returns a ciphertext, so a
use case cannot write one down by accident (`SYN-R11`).

The cipher arrives as a port rather than as a class, for the reason `PLAN.md` section 3 records:
adapters implement ports, and the composition root is the only layer that knows which class that is.
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.shared.application.ports import CredentialCipher
from spendle.sync.adapters import tables
from spendle.sync.domain.connections import Connection
from spendle.sync.domain.errors import ConnectionIsGone
from spendle.sync.domain.services import Service
from spendle.sync.domain.states import AttemptOutcome, ConnectionState
from spendle.sync.domain.ways import Way


class SqlConnections:
    """The connections table, with the cipher that guards the one secret in it."""

    def __init__(self, connection: AsyncConnection, *, cipher: CredentialCipher) -> None:
        self._connection = connection
        self._cipher = cipher

    async def add(self, connection: Connection, *, access_url: str | None) -> None:
        """`SYN-R09`, `SYN-R58`: the row and the ciphertext, written together.

        The credential is encrypted here rather than by the caller, so the plaintext never leaves
        this method and the row is never briefly readable in the clear. A connection by `FILE` has
        none (`SYN-R58`), and the column is then NULL: the row's own check refuses a credential on
        such a connection, so nothing this method can be handed writes one.
        """
        await self._connection.execute(
            sa.insert(tables.connections).values(
                id=connection.id,
                household_id=connection.household_id,
                name=connection.name,
                service=connection.service.value,
                way=connection.way.value,
                encrypted_access_url=(
                    None if access_url is None else self._cipher.encrypt(access_url)
                ),
                state=connection.state.value,
                created_by_member_id=connection.created_by_member_id,
                created_at=connection.created_at,
                last_successful_sync_at=connection.last_successful_sync_at,
                last_attempt_at=connection.last_attempt_at,
                last_attempt_outcome=(
                    None
                    if connection.last_attempt_outcome is None
                    else connection.last_attempt_outcome.value
                ),
            )
        )

    async def find_by_id(self, connection_id: str, *, household_id: str) -> Connection | None:
        """One connection of one household, or nothing (`SYN-R12`, `IDN-R49`)."""
        found = await self._connection.execute(
            sa.select(tables.connections).where(
                tables.connections.c.id == connection_id,
                tables.connections.c.household_id == household_id,
            )
        )
        row = found.mappings().one_or_none()
        return None if row is None else _connection(row)

    async def all_in(self, household_id: str) -> list[Connection]:
        """The household's connections, oldest first (`SYN-R06`)."""
        found = await self._connection.execute(
            sa.select(tables.connections)
            .where(tables.connections.c.household_id == household_id)
            .order_by(tables.connections.c.created_at, tables.connections.c.id)
        )
        return [_connection(row) for row in found.mappings()]

    async def count_live(self, household_id: str, *, service: Service) -> int:
        """`SYN-R06`: the connections of one service that still count, which a removed one does not.

        The service is part of the count rather than a filter applied afterwards (`SYN-R53`): the
        number belongs to the service, so a household that has filled one service's room still has
        the room of every other.
        """
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(tables.connections)
            .where(
                tables.connections.c.household_id == household_id,
                tables.connections.c.service == service.value,
                tables.connections.c.state != ConnectionState.DISCONNECTED.value,
            )
        )
        return int(found.scalar_one())

    async def every_live(self) -> list[Connection]:
        """`SYN-R21`: every connection that still has a bank to call, oldest first.

        One read for the instance rather than for a household, because the day's job is the
        instance's: it runs for whatever connections exist, and each one names its own household
        (`SYN-R07`), which is how the job then reads that household's own schedule. A removed
        connection is left out here rather than filtered later, and the order is the one
        `SYN-R06`'s reads use, so a test that needs two connections in an order can say so with the
        clock.
        """
        found = await self._connection.execute(
            sa.select(tables.connections)
            .where(tables.connections.c.state != ConnectionState.DISCONNECTED.value)
            .order_by(tables.connections.c.created_at, tables.connections.c.id)
        )
        return [_connection(row) for row in found.mappings()]

    async def access_url(self, connection_id: str) -> str:
        """`SYN-R09`: the credential, decrypted, or the refusal that there is none."""
        found = await self._connection.execute(
            sa.select(tables.connections.c.encrypted_access_url).where(
                tables.connections.c.id == connection_id
            )
        )
        stored = found.scalar_one_or_none()
        if stored is None:
            raise ConnectionIsGone()
        return self._cipher.decrypt(str(stored))

    async def save_attempt(
        self,
        connection_id: str,
        *,
        at: datetime,
        outcome: AttemptOutcome,
        state: ConnectionState,
    ) -> None:
        """`SYN-R07`, `SYN-R32`, `SYN-R33`: the last attempt and the state it left, in one write.

        A successful attempt is also the time of the last successful sync (`SYN-R07`), and it is
        written here rather than by a second call: the two are one fact about one attempt, and a
        reader that had to join them could find one without the other. What that time is *used* for
        — the window of `SYN-R23`, the mark of `SYN-R45` — is read and never written back.
        """
        values: dict[str, object] = {
            "state": state.value,
            "last_attempt_at": at,
            "last_attempt_outcome": outcome.value,
        }
        if outcome is AttemptOutcome.SUCCEEDED:
            values["last_successful_sync_at"] = at
        await self._connection.execute(
            sa.update(tables.connections)
            .where(tables.connections.c.id == connection_id)
            .values(**values)
        )

    async def disconnect(self, connection_id: str) -> None:
        """`SYN-R12`: the state and the deleted credential, written in one statement.

        The row's own check — `(state = 'DISCONNECTED') = (encrypted_access_url IS NULL)` — is what
        makes this one statement rather than two: a commit that marked a connection removed and left
        the credential behind is not a state the database will hold.
        """
        await self._connection.execute(
            sa.update(tables.connections)
            .where(tables.connections.c.id == connection_id)
            .values(state=ConnectionState.DISCONNECTED.value, encrypted_access_url=None)
        )

    async def refuse_plaid_keys(self, household_id: str, *, at: datetime) -> None:
        """`PLD-R18`: one statement over the household's live Plaid connections.

        The state, the time and the outcome are written together, as `save_attempt` writes them
        for one connection, so the sentence each connection is shown with is the keys' own
        (`PLD-R19`). A removed connection is not among them: its credential is gone, and the row's
        check ties that to its state.
        """
        await self._connection.execute(
            sa.update(tables.connections)
            .where(
                tables.connections.c.household_id == household_id,
                tables.connections.c.service == Service.PLAID.value,
                tables.connections.c.state != ConnectionState.DISCONNECTED.value,
            )
            .values(
                state=ConnectionState.NEEDS_ATTENTION.value,
                last_attempt_at=at,
                last_attempt_outcome=AttemptOutcome.PLAID_KEYS_REFUSED.value,
            )
        )

    async def rename(self, connection_id: str, *, name: str) -> None:
        """`SYN-R01`, `SYN-R07`: one column, and no call to the bank.

        Nothing else is written, which is what makes this the edit rather than a second act: the
        ciphertext, the state and both times belong to calls that happened, and the name is a
        fact a member chose. It arrives already trimmed by the rule, so the row's own check — not
        blank, and not longer than `NAME_MAX_LENGTH` — cannot refuse a rename a member made.
        """
        await self._connection.execute(
            sa.update(tables.connections)
            .where(tables.connections.c.id == connection_id)
            .values(name=name)
        )

    async def reattach(self, connection_id: str, *, access_url: str, at: datetime) -> None:
        """`SYN-R33`: a fresh credential, and the connection back to `ACTIVE`, in one write.

        The new ciphertext is a value of its own — a fresh nonce, so re-storing the same Access URL
        twice writes two different ciphertexts — and the state cannot be set without it, because the
        one statement sets both.
        """
        await self._connection.execute(
            sa.update(tables.connections)
            .where(tables.connections.c.id == connection_id)
            .values(
                encrypted_access_url=self._cipher.encrypt(access_url),
                state=ConnectionState.ACTIVE.value,
                last_attempt_at=at,
                last_attempt_outcome=AttemptOutcome.SUCCEEDED.value,
            )
        )

    async def reactivate(self, connection_id: str, *, at: datetime) -> None:
        """`PLD-R08`, `SYN-R33`: back to `ACTIVE`, and the credential left exactly as it was.

        Update mode keeps the access token (`PLD-R08`), so this writes neither a ciphertext nor
        the time of a successful *sync*: the proof that Link worked is one read that Plaid
        answered, which is an attempt that succeeded and is not a sync that stored rows.
        """
        await self._connection.execute(
            sa.update(tables.connections)
            .where(tables.connections.c.id == connection_id)
            .values(
                state=ConnectionState.ACTIVE.value,
                last_attempt_at=at,
                last_attempt_outcome=AttemptOutcome.SUCCEEDED.value,
            )
        )

    async def remove(self, connection_id: str) -> None:
        """`SYN-R08`: the row itself, which takes the credential with it."""
        await self._connection.execute(
            sa.delete(tables.connections).where(tables.connections.c.id == connection_id)
        )


def _connection(row: RowMapping) -> Connection:
    """A connection as the domain holds one, from the row the database keeps."""
    outcome = row["last_attempt_outcome"]
    return Connection(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        name=str(row["name"]),
        service=Service(str(row["service"])),
        way=Way(str(row["way"])),
        state=ConnectionState(str(row["state"])),
        created_by_member_id=str(row["created_by_member_id"]),
        created_at=row["created_at"],
        last_successful_sync_at=row["last_successful_sync_at"],
        last_attempt_at=row["last_attempt_at"],
        last_attempt_outcome=None if outcome is None else AttemptOutcome(str(outcome)),
    )
