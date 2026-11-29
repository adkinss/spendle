"""The invitations' rows (`IDN-R20`), with only a hash of each token."""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables
from spendle.identity.domain.links import Invitation, InvitationState
from spendle.shared.domain.viewer import Role


class SqlInvitations:
    """Invitations, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, invitation: Invitation) -> None:
        """Write an invitation: the facts `IDN-R20` lists, and never the token itself."""
        await self._connection.execute(
            sa.insert(tables.invites).values(
                id=invitation.id,
                household_id=invitation.household_id,
                token_hash=invitation.token_hash,
                role=invitation.role.value,
                created_by_member_id=invitation.created_by,
                created_at=invitation.created_at,
                expires_at=invitation.expires_at,
                state=invitation.state.value,
                accepted_at=invitation.accepted_at,
            )
        )

    async def find_by_token_hash(self, token_hash: str) -> Invitation | None:
        """The invitation a link's token belongs to, or nothing (`IDN-R24`)."""
        found = await self._connection.execute(
            sa.select(tables.invites).where(tables.invites.c.token_hash == token_hash)
        )
        row = found.mappings().first()
        return None if row is None else _invitation(row)

    async def find_by_id(self, invitation_id: str) -> Invitation | None:
        """The invitation this id belongs to, or nothing (`IDN-R21`)."""
        found = await self._connection.execute(
            sa.select(tables.invites).where(tables.invites.c.id == invitation_id)
        )
        row = found.mappings().first()
        return None if row is None else _invitation(row)

    async def all_in(self, household_id: str) -> list[Invitation]:
        """Every invitation of the household, oldest first (`IDN-R20`, `IDN-R22`).

        Scoped by the household of the viewer asking (`IDN-R49`), and ordered so a list read twice
        holds the same order both times.
        """
        found = await self._connection.execute(
            sa.select(tables.invites)
            .where(tables.invites.c.household_id == household_id)
            .order_by(tables.invites.c.created_at, tables.invites.c.id)
        )
        return [_invitation(row) for row in found.mappings()]

    async def mark_accepted(self, invitation_id: str, *, at: datetime) -> None:
        """`IDN-R23`: the state and the instant it happened, together, as the schema requires."""
        await self._update(invitation_id, state=InvitationState.ACCEPTED.value, accepted_at=at)

    async def revoke(self, invitation_id: str) -> None:
        """`IDN-R21`: the state of a pending invitation its Owner has revoked."""
        await self._update(invitation_id, state=InvitationState.REVOKED.value)

    async def _update(self, invitation_id: str, **changes: object) -> None:
        """One invitation's row, with the columns a use case decided have changed."""
        await self._connection.execute(
            sa.update(tables.invites).where(tables.invites.c.id == invitation_id).values(**changes)
        )


def _invitation(row: RowMapping) -> Invitation:
    """An invitation as the domain holds one, from the row the database keeps."""
    return Invitation(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        role=Role(str(row["role"])),
        created_by=str(row["created_by_member_id"]),
        created_at=row["created_at"],
        expires_at=row["expires_at"],
        token_hash=str(row["token_hash"]),
        state=InvitationState(str(row["state"])),
        accepted_at=row["accepted_at"],
    )
