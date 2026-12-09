"""The bills that name a category: `CAT-R08`'s count and move, over one transaction.

The categories area declares the port (`spendle.categories.application.ports.CategorisedBills`) and
this is what the composition root hands it, exactly as the accounts area's `SqlCategorisedRows` is
handed in for the transactions and the split parts. Nothing here imports the categories area: what
crosses the port is plain values — a category id, and the id it becomes or `None` for uncategorized
— so neither area names the other's types and neither reaches for the other's metadata (`PLAN.md`
section 3).

A **bill** carries an optional category (`BIL-R10`), so it moves to `None` as readily as to another
category: the row stays and loses the category it named, which is a state the requirement allows.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.bills.adapters import tables


class SqlBillsForCategories:
    """What a category's delete moves in this area, on the caller's own transaction."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def count_bills(self, category_id: str) -> int:
        """`CAT-R08`: how many bills name this category."""
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(tables.bills)
            .where(tables.bills.c.category_id == category_id)
        )
        return int(found.scalar_one())

    async def move_bills(self, category_id: str, *, to: str | None) -> int:
        """`CAT-R08`: every bill that names the category, moved, and how many there were.

        `to` is `None` when the member chose uncategorized, which is a value this column may hold
        (`BIL-R10`): the bill stays, carrying no category.
        """
        moved = await self._connection.execute(
            sa.update(tables.bills)
            .where(tables.bills.c.category_id == category_id)
            .values(category_id=to)
        )
        return int(moved.rowcount or 0)
