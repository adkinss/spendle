"""The pairs a member has unmatched: `BIL-R26`, `BIL-R27`.

The table is this area's, so it lives here, and the record it writes is the one
`spendle.bills.domain.unmatches` decides. Two columns point at other areas' rows — the bill and
the transaction — so they are written as the ids they are and the keys are the migration's
(`FOREIGN_KEYS` in `spendle.bills.adapters.tables`).

**One row per pair.** `BIL-R26`'s unlink records the pair, and a member who unlinks, links it
again and unlinks it once more records that pair again: the insert moves the row of a pair already
recorded, which is the shape `SqlDismissals.record` has — the unique key over the pair is what
makes "is this pair refused?" one row's answer rather than a list's.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.bills.adapters import tables
from spendle.bills.domain.unmatches import Unmatch


class SqlUnmatches:
    """The refusals a member's own unlinks have left (`BIL-R27`)."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def record(self, unmatch: Unmatch) -> None:
        """`BIL-R26`: the refusal, one row per pair, moving the row of one already recorded."""
        await self._connection.execute(
            pg_insert(tables.bill_unmatches)
            .values(
                id=unmatch.id,
                household_id=unmatch.household_id,
                bill_id=unmatch.bill_id,
                transaction_id=unmatch.transaction_id,
                unmatched_by_member_id=unmatch.unmatched_by_member_id,
                unmatched_at=unmatch.unmatched_at,
            )
            .on_conflict_do_update(
                constraint="uq_bill_unmatches_one_refusal_per_pair",
                set_={
                    "unmatched_by_member_id": unmatch.unmatched_by_member_id,
                    "unmatched_at": unmatch.unmatched_at,
                },
            )
        )

    async def all_of_household(self, household_id: str) -> list[Unmatch]:
        """`BIL-R27`: every refusal the household holds, oldest first."""
        found = await self._connection.execute(
            sa.select(tables.bill_unmatches)
            .where(tables.bill_unmatches.c.household_id == household_id)
            .order_by(tables.bill_unmatches.c.unmatched_at, tables.bill_unmatches.c.id)
        )
        return [_unmatch(row) for row in found.mappings()]


def _unmatch(row: RowMapping) -> Unmatch:
    """One refusal as the domain holds it, from the row the database keeps (`BIL-R27`)."""
    return Unmatch(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        bill_id=str(row["bill_id"]),
        transaction_id=str(row["transaction_id"]),
        unmatched_by_member_id=str(row["unmatched_by_member_id"]),
        unmatched_at=row["unmatched_at"],
    )
