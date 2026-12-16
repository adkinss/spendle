"""A Plaid connection's Item, as the schema holds it (`PLD-R07`, `PLD-R09`).

The Item's id is a fact about the connection and not a secret: the access token that opens the Item
is the connection's own sealed column (`SYN-R09`) and is never here. A row is written in the same
transaction as the connection it belongs to, so a connection of the service always has one.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.sync.adapters import tables
from spendle.sync.domain.plaid import PlaidItem


class SqlPlaidItems:
    """The `plaid_items` table."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def find(self, connection_id: str) -> PlaidItem:
        """`PLD-R09`: the Item and the cursor of one connection, which always has an Item."""
        found = await self._connection.execute(
            sa.select(tables.plaid_items).where(tables.plaid_items.c.connection_id == connection_id)
        )
        row = found.mappings().one()
        return PlaidItem(
            item_id=str(row["item_id"]),
            cursor=None if row["cursor"] is None else str(row["cursor"]),
        )

    async def save_cursor(self, connection_id: str, *, cursor: str) -> None:
        """`PLD-R09`: the cursor a run ended at, written in the run's own transaction."""
        await self._connection.execute(
            sa.update(tables.plaid_items)
            .where(tables.plaid_items.c.connection_id == connection_id)
            .values(cursor=cursor)
        )

    async def add(self, connection_id: str, *, item_id: str) -> None:
        """`PLD-R07`: the Item of a new connection, holding no cursor."""
        await self._connection.execute(
            sa.insert(tables.plaid_items).values(connection_id=connection_id, item_id=item_id)
        )
