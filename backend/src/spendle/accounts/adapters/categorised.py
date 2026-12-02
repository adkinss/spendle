"""The rows that name a category: `CAT-R08`'s two counts and two moves, over one transaction.

The categories area declares the port (`spendle.categories.application.ports.CategorisedRows`) and
this is what the composition root hands it, exactly as `SqlSyncedRows` is handed to a sync and
`SqlLinkedAccounts` to a mapping. Nothing here imports the categories area: what crosses the port is
plain values — a category id, and the id it becomes or `None` for uncategorized — so neither area
names the other's types and neither reaches for the other's metadata (`PLAN.md` section 3).

Both writes are this area's own columns. A **transaction** carries an optional category (`ACC-R18`),
so it moves to `None` as readily as to another category; a **split part** carries one that is not
optional (`ACC-R31`), which is why the categories area refuses an uncategorized target while a part
names the category rather than asking this writer to store a null it cannot store.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables


class SqlCategorisedRows:
    """What a category's delete moves in this area, on the caller's own transaction."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def count_transactions(self, category_id: str) -> int:
        """`CAT-R08`: how many transactions name this category, deleted ones included."""
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(tables.transactions)
            .where(tables.transactions.c.category_id == category_id)
        )
        return int(found.scalar_one())

    async def count_split_parts(self, category_id: str) -> int:
        """`CAT-R08`: how many split parts name this category."""
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(tables.transaction_splits)
            .where(tables.transaction_splits.c.category_id == category_id)
        )
        return int(found.scalar_one())

    async def move_transactions(self, category_id: str, *, to: str | None) -> int:
        """`CAT-R08`: every transaction that names the category, moved, and how many there were.

        `to` is `None` when the member chose uncategorized, which is a value this column may hold
        (`ACC-R18`): the transaction stays, carrying no category. `CAT-R36`'s source goes with the
        category it describes — moved to another category it stays what it was, and moved to
        uncategorized it is dropped, because nothing has set the row's state any more and `0012`'s
        check refuses a `MEMBER` or `RULE` without a category to be about.
        """
        moved = await self._connection.execute(
            sa.update(tables.transactions)
            .where(tables.transactions.c.category_id == category_id)
            .values(
                category_id=to,
                **({} if to is not None else {"category_source": None}),
            )
        )
        return int(moved.rowcount or 0)

    async def move_split_parts(self, category_id: str, *, to: str) -> int:
        """`CAT-R08`: every split part that names the category, moved, and how many there were."""
        moved = await self._connection.execute(
            sa.update(tables.transaction_splits)
            .where(tables.transaction_splits.c.category_id == category_id)
            .values(category_id=to)
        )
        return int(moved.rowcount or 0)
