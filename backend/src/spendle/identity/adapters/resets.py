"""The reset links, the asks for them and the requests they make (`IDN-R27` to `IDN-R31`).

Only a hash of a link's token is ever written (`IDN-R27`), and a lookup by token is a lookup by that
hash, so an unknown token and a wrong one are one answer.

The asks are a counter and nothing else: this writes one row per ask, and reads the ones an address
made inside its window back for `over_the_ask_limit` to judge. Nothing is deleted — an ask that has
left the window simply stops counting — and a refused ask is never written, or the window would move
forward with every attempt and never clear.

A request is written once per member: `ON CONFLICT DO NOTHING` is what makes a second ask from the
same member leave the pending one it already has, which is the state the schema's partial unique
index keeps unique.
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables
from spendle.identity.domain.links import ResetAsk, ResetLink, ResetRequest


class SqlResets:
    """Reset links, asks and requests, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, reset: ResetLink) -> None:
        """Write a reset link: the facts `IDN-R27` lists, and never the token itself."""
        await self._connection.execute(
            sa.insert(tables.resets).values(
                id=reset.id,
                household_id=reset.household_id,
                member_id=reset.member_id,
                created_by_member_id=reset.created_by,
                token_hash=reset.token_hash,
                created_at=reset.created_at,
                expires_at=reset.expires_at,
                used_at=reset.used_at,
            )
        )

    async def find_by_token_hash(self, token_hash: str) -> ResetLink | None:
        """The reset link a link's token belongs to, or nothing (`IDN-R30`)."""
        found = await self._connection.execute(
            sa.select(tables.resets).where(tables.resets.c.token_hash == token_hash)
        )
        row = found.mappings().first()
        return None if row is None else _reset(row)

    async def mark_used(self, reset_id: str, *, at: datetime) -> None:
        """`IDN-R29`: the one instant this link may be used, written once."""
        await self._connection.execute(
            sa.update(tables.resets).where(tables.resets.c.id == reset_id).values(used_at=at)
        )

    async def add_ask(self, ask: ResetAsk) -> None:
        """Write one ask, with the address it came from and the instant it happened."""
        await self._connection.execute(
            sa.insert(tables.reset_asks).values(
                id=ask.id, client_address=ask.client_address, requested_at=ask.at
            )
        )

    async def asks_since(self, *, client_address: str, since: datetime) -> list[ResetAsk]:
        """The asks this address made at or after `since` (`IDN-R31`).

        `requested_at >= since` rather than `>`, for the reason `sign_in_attempts.since` records:
        the rule's own boundary is the stricter of the two, an extra row costs nothing, and a
        missing one would let a fourth ask through.
        """
        found = await self._connection.execute(
            sa.select(tables.reset_asks)
            .where(
                tables.reset_asks.c.client_address == client_address,
                tables.reset_asks.c.requested_at >= since,
            )
            .order_by(tables.reset_asks.c.requested_at, tables.reset_asks.c.id)
        )
        return [_ask(row) for row in found.mappings()]

    async def pending_requests(self, household_id: str) -> list[ResetRequest]:
        """Every unanswered request of the household, oldest first (`IDN-R31`)."""
        found = await self._connection.execute(
            sa.select(tables.reset_requests)
            .where(
                tables.reset_requests.c.household_id == household_id,
                tables.reset_requests.c.fulfilled_at.is_(None),
            )
            .order_by(tables.reset_requests.c.requested_at, tables.reset_requests.c.id)
        )
        return [_request(row) for row in found.mappings()]

    async def find_request(self, request_id: str) -> ResetRequest | None:
        """The request this id belongs to, or nothing (`IDN-R31`)."""
        found = await self._connection.execute(
            sa.select(tables.reset_requests).where(tables.reset_requests.c.id == request_id)
        )
        row = found.mappings().first()
        return None if row is None else _request(row)

    async def add_request(self, request: ResetRequest) -> bool:
        """Write a pending request, unless the member already holds one (`IDN-R31`).

        The conflict is the schema's partial unique index, so a second ask from a member whose
        request is still pending writes nothing at all and answers `False`.
        """
        written = await self._connection.execute(
            pg_insert(tables.reset_requests)
            .values(
                id=request.id,
                household_id=request.household_id,
                member_id=request.member_id,
                requested_at=request.requested_at,
                fulfilled_at=request.fulfilled_at,
            )
            .on_conflict_do_nothing()
        )
        return written.rowcount == 1

    async def fulfil_request(self, request_id: str, *, at: datetime) -> None:
        """`IDN-R31`: the instant an Owner answered this request."""
        await self._connection.execute(
            sa.update(tables.reset_requests)
            .where(tables.reset_requests.c.id == request_id)
            .values(fulfilled_at=at)
        )


def _reset(row: RowMapping) -> ResetLink:
    """A reset link as the domain holds one, from the row the database keeps."""
    creator = row["created_by_member_id"]
    return ResetLink(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        member_id=str(row["member_id"]),
        created_by=None if creator is None else str(creator),
        created_at=row["created_at"],
        expires_at=row["expires_at"],
        token_hash=str(row["token_hash"]),
        used_at=row["used_at"],
    )


def _ask(row: RowMapping) -> ResetAsk:
    """One ask as the domain holds one, from the row the database keeps."""
    return ResetAsk(
        id=str(row["id"]), client_address=str(row["client_address"]), at=row["requested_at"]
    )


def _request(row: RowMapping) -> ResetRequest:
    """One request as the domain holds one, from the row the database keeps."""
    return ResetRequest(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        member_id=str(row["member_id"]),
        requested_at=row["requested_at"],
        fulfilled_at=row["fulfilled_at"],
    )
