"""The sessions' rows (`IDN-R38`), with only the hashes of the two tokens."""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables
from spendle.identity.domain.sessions import Session


class SqlSessions:
    """Signed-in browsers, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, session: Session) -> None:
        """Write a session: the two hashes, and never the tokens they were made from."""
        await self._connection.execute(
            sa.insert(tables.sessions).values(
                id=session.id,
                household_id=session.household_id,
                member_id=session.member_id,
                token_hash=session.token_hash,
                csrf_hash=session.csrf_hash,
                created_at=session.created_at,
                last_seen_at=session.last_seen_at,
                expires_at=session.expires_at,
            )
        )
