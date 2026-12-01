"""A linked account's snapshots, as the domain's record (`ACC-R14`)."""

from __future__ import annotations

from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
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

    async def record(
        self,
        *,
        id: str,
        account_id: str,
        balance: Money,
        balance_date: date,
        taken_at: datetime,
        synced_at: datetime,
    ) -> None:
        """`ACC-R14`, `SYN-R39`: one report of this account's balance, on its own date.

        The conflict target is the pair the schema makes unique — the account and the balance date —
        so a second report of one day updates that day's row rather than adding another, and "the
        snapshot with the latest balance date" stays one row. The amount and both times move and
        nothing else does, so the row keeps the id it was first written with.
        """
        statement = pg_insert(tables.balance_snapshots).values(
            id=id,
            account_id=account_id,
            balance_minor=balance.minor_units,
            balance_date=balance_date,
            taken_at=taken_at,
            synced_at=synced_at,
        )
        await self._connection.execute(
            statement.on_conflict_do_update(
                index_elements=[
                    tables.balance_snapshots.c.account_id,
                    tables.balance_snapshots.c.balance_date,
                ],
                set_={
                    "balance_minor": statement.excluded.balance_minor,
                    "taken_at": statement.excluded.taken_at,
                    "synced_at": statement.excluded.synced_at,
                },
            )
        )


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
