"""The failures `IDN-R35` counts: one row per refusal, read back inside the window.

Nothing here deletes anything. A failure older than the window is simply not counted (`IDN-R35`),
so there is no second write on the path that matters: the age of a row is what takes it out of play.

The query returns both dimensions at once — this login name *or* this client address — because one
request is both, and the rule decides exactly which of them count.
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables
from spendle.identity.domain.sign_in import SignInAttempt


class SqlSignInAttempts:
    """Failed sign-ins, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, attempt: SignInAttempt) -> None:
        """Write one failed sign-in, with the name that was typed and the address it came from."""
        await self._connection.execute(
            sa.insert(tables.sign_in_attempts).values(
                id=attempt.id,
                login_key=attempt.login_key,
                client_address=attempt.client_address,
                at=attempt.at,
            )
        )

    async def since(
        self, *, login_key: str, client_address: str, since: datetime
    ) -> list[SignInAttempt]:
        """The failures this login name or this client address is part of, at or after `since`.

        `at >= since` rather than `>`, because the rule's own boundary is the stricter of the two:
        a failure exactly the window old comes back here and is then not counted
        (`recent_failures` asks for `now - at < FAILURE_WINDOW`). An extra row costs nothing; a
        missing one would let a lockout through.
        """
        found = await self._connection.execute(
            sa.select(tables.sign_in_attempts).where(
                tables.sign_in_attempts.c.at >= since,
                sa.or_(
                    tables.sign_in_attempts.c.login_key == login_key,
                    tables.sign_in_attempts.c.client_address == client_address,
                ),
            )
        )
        return [_attempt(row) for row in found.mappings()]


def _attempt(row: RowMapping) -> SignInAttempt:
    """A failure as the domain holds one, from the row the database keeps."""
    return SignInAttempt(
        id=str(row["id"]),
        login_key=str(row["login_key"]),
        client_address=str(row["client_address"]),
        at=row["at"],
    )
