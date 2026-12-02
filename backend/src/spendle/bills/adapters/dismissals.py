"""The dismissal rows: one member's no, and the member who took it back (`BIL-R11`, `BIL-R12`).

`record` is `BIL-R11`'s write, and it is an upsert for the same reason `SqlCandidates.store` is
one: `BIL-R12` makes the six months one row's answer, so a member who dismisses a group that was
dismissed and restored before writes *that* row again rather than a second one. The row keeps its
id and moves both instants — the new dismissal and no restore at all — and the trail keeps every
act of the pair (`BIL-R38`).

`save` is `BIL-R12`'s restore, which moves the two halves of that one fact together. Both are
written as the domain's own record, so the column's shape is decided where the rule is.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.bills.adapters import tables
from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.dismissals import Dismissal


class SqlDismissals:
    """Dismissals, as the schema holds them, one row per merchant, account and cadence."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def record(self, dismissal: Dismissal) -> None:
        """`BIL-R11`: the dismissal, one row per key, moving the row of one already recorded."""
        await self._connection.execute(
            pg_insert(tables.bill_dismissals)
            .values(
                id=dismissal.id,
                household_id=dismissal.household_id,
                merchant=dismissal.merchant,
                account_id=dismissal.account_id,
                cadence=dismissal.cadence.value,
                dismissed_by_member_id=dismissal.dismissed_by_member_id,
                dismissed_at=dismissal.dismissed_at,
                restored_by_member_id=None,
                restored_at=None,
            )
            .on_conflict_do_update(
                constraint="uq_bill_dismissals_one_dismissal_per_group",
                set_={
                    "dismissed_by_member_id": dismissal.dismissed_by_member_id,
                    "dismissed_at": dismissal.dismissed_at,
                    "restored_by_member_id": None,
                    "restored_at": None,
                },
            )
        )

    async def find_by_id(self, dismissal_id: str, *, household_id: str) -> Dismissal | None:
        """One dismissal of this household, or nothing (`BIL-R12`)."""
        found = await self._connection.execute(
            sa.select(tables.bill_dismissals).where(
                tables.bill_dismissals.c.id == dismissal_id,
                tables.bill_dismissals.c.household_id == household_id,
            )
        )
        row = found.mappings().first()
        return None if row is None else _dismissal(row)

    async def all_of_household(self, household_id: str) -> list[Dismissal]:
        """Every dismissal the household holds, oldest first, which a run reads its keys from."""
        found = await self._connection.execute(
            sa.select(tables.bill_dismissals)
            .where(tables.bill_dismissals.c.household_id == household_id)
            .order_by(tables.bill_dismissals.c.dismissed_at, tables.bill_dismissals.c.id)
        )
        return [_dismissal(row) for row in found.mappings()]

    async def save(self, dismissal: Dismissal) -> None:
        """`BIL-R12`: the record with the member's restore on it."""
        await self._connection.execute(
            sa.update(tables.bill_dismissals)
            .where(tables.bill_dismissals.c.id == dismissal.id)
            .values(
                dismissed_by_member_id=dismissal.dismissed_by_member_id,
                dismissed_at=dismissal.dismissed_at,
                restored_by_member_id=dismissal.restored_by_member_id,
                restored_at=dismissal.restored_at,
            )
        )


def _dismissal(row: RowMapping) -> Dismissal:
    """One dismissal as the domain holds it, from the row the database keeps (`BIL-R12`)."""
    return Dismissal(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        merchant=str(row["merchant"]),
        account_id=str(row["account_id"]),
        cadence=Cadence(str(row["cadence"])),
        dismissed_by_member_id=str(row["dismissed_by_member_id"]),
        dismissed_at=row["dismissed_at"],
        restored_by_member_id=(
            None if row["restored_by_member_id"] is None else str(row["restored_by_member_id"])
        ),
        restored_at=row["restored_at"],
    )
