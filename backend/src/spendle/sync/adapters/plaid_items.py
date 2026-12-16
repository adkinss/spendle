"""A Plaid connection's Item, as the schema holds it (`PLD-R07`, `PLD-R09`).

The Item's id is a fact about the connection and not a secret: the access token that opens the Item
is the connection's own sealed column (`SYN-R09`) and is never here. A row is written in the same
transaction as the connection it belongs to, so a connection of the service always has one.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.sync.adapters import tables


class SqlPlaidItems:
    """The `plaid_items` table."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, connection_id: str, *, item_id: str) -> None:
        """`PLD-R07`: the Item of a new connection, holding no cursor."""
        await self._connection.execute(
            sa.insert(tables.plaid_items).values(connection_id=connection_id, item_id=item_id)
        )
