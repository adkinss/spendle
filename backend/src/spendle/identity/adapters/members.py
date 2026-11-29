"""The members' rows (`IDN-R06`), written from the domain's own record."""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables
from spendle.identity.domain.members import Member


class SqlMembers:
    """Members, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, member: Member) -> None:
        """Write a member.

        `login_key` is not passed: the column is generated from the name, and that is what makes
        `IDN-R14`'s case-insensitive uniqueness impossible to get around. The two columns the
        domain's record does not carry are written null: a member's own display zone, where null
        means the household's (`IDN-R13`), and the instant of a deactivation, which is nothing at
        creation (`IDN-R44`).
        """
        await self._connection.execute(
            sa.insert(tables.members).values(
                id=member.id,
                household_id=member.household_id,
                login_name=member.login_name,
                display_name=member.display_name,
                password_hash=member.password_hash,
                role=member.role.value,
                status=member.status.value,
                time_zone=None,
                created_at=member.created_at,
                deactivated_at=None,
            )
        )
