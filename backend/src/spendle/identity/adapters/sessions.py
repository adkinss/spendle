"""The sessions' rows (`IDN-R38`), with only the hashes of the two tokens."""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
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

    async def find_by_token_hash(self, token_hash: str) -> Session | None:
        """The session a browser's token belongs to, or nothing (`IDN-R38`, `IDN-R40`).

        The lookup is on the hash, because a hash is all there is: the token itself was handed to
        the browser and written down nowhere.
        """
        found = await self._connection.execute(
            sa.select(tables.sessions).where(tables.sessions.c.token_hash == token_hash)
        )
        row = found.mappings().first()
        return None if row is None else _session(row)

    async def remove(self, session_id: str) -> None:
        """`IDN-R36`: the row goes, so that token opens nothing afterwards."""
        await self._connection.execute(
            sa.delete(tables.sessions).where(tables.sessions.c.id == session_id)
        )

    async def all_for_member(self, member_id: str) -> list[Session]:
        """Every session this member is signed in on, oldest first (`IDN-R43`)."""
        found = await self._connection.execute(
            sa.select(tables.sessions)
            .where(tables.sessions.c.member_id == member_id)
            .order_by(tables.sessions.c.created_at, tables.sessions.c.id)
        )
        return [_session(row) for row in found.mappings()]

    async def touch(self, session_id: str, *, at: datetime) -> None:
        """`IDN-R40`: the last-seen instant moves; `created_at` and `expires_at` are left alone, so
        a use can never extend the thirty days a session is good for at the outside."""
        await self._connection.execute(
            sa.update(tables.sessions)
            .where(tables.sessions.c.id == session_id)
            .values(last_seen_at=at)
        )

    async def remove_sessions(self, member_id: str, *, except_id: str | None = None) -> None:
        """`IDN-R18`, `IDN-R43`, `IDN-R44`: end a member's sessions, or all but the one asking."""
        where = [tables.sessions.c.member_id == member_id]
        if except_id is not None:
            where.append(tables.sessions.c.id != except_id)
        await self._connection.execute(sa.delete(tables.sessions).where(*where))


def _session(row: RowMapping) -> Session:
    """A session as the domain holds one, from the row the database keeps."""
    return Session(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        member_id=str(row["member_id"]),
        token_hash=str(row["token_hash"]),
        csrf_hash=str(row["csrf_hash"]),
        created_at=row["created_at"],
        last_seen_at=row["last_seen_at"],
        expires_at=row["expires_at"],
    )
