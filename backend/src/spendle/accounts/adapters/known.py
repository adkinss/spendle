"""One question about an account: whether the household holds the id a rule's condition names.

The categories area declares the port (`spendle.categories.application.ports.Accounts`) and this is
what the composition root hands it, exactly as `SqlCategorisedRows` is handed over for the rows a
category's delete moves. Nothing here imports the categories area: what crosses the port is an id
in and a yes or a no out, so neither area names the other's types and neither reaches for the
other's metadata (`PLAN.md` section 3).

The read is scoped by the household, like every read of money data (`IDN-R49`, `ACC-R12`): an
account of another household answers the same way one that does not exist does, which is what keeps
`CAT-R13`'s check from telling a member that somebody else's account id is real.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables


class SqlKnownAccounts:
    """Whether a household holds an account, on the caller's own transaction."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def holds(self, account_id: str, *, household_id: str) -> bool:
        """`CAT-R13` with `ACC-R12`: this household holds an account with this id, or it does not.

        An archived account counts: a rule may name one, because the archived account's own rows are
        still there and a transaction of it may still be imported or reported (`ACC-R06`).
        """
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(tables.accounts)
            .where(
                tables.accounts.c.id == account_id,
                tables.accounts.c.household_id == household_id,
            )
        )
        return bool(found.scalar_one())
