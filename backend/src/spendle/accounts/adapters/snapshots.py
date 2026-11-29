"""A linked account's snapshots, as the domain's record (`ACC-R14`)."""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.domain.snapshots import BalanceSnapshot
from spendle.shared.domain.money import Money


class SqlBalanceSnapshots:
    """Balance snapshots, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def for_account(self, account_id: str) -> list[BalanceSnapshot]:
        """Every snapshot of one account (`ACC-R14`).

        The order is the balance date and then the id, which is not what the rule needs — it picks
        by date itself — but it is an order, so two reads of an unchanged account agree.
        """
        found = await self._connection.execute(
            sa.select(tables.balance_snapshots)
            .where(tables.balance_snapshots.c.account_id == account_id)
            .order_by(tables.balance_snapshots.c.balance_date, tables.balance_snapshots.c.id)
        )
        return [_snapshot(row) for row in found.mappings()]


def _snapshot(row: RowMapping) -> BalanceSnapshot:
    """A snapshot as the domain holds one, from the row the database keeps."""
    return BalanceSnapshot(
        id=str(row["id"]),
        account_id=str(row["account_id"]),
        balance=Money.from_minor(int(row["balance_minor"])),
        balance_date=row["balance_date"],
        taken_at=row["taken_at"],
        synced_at=row["synced_at"],
    )
