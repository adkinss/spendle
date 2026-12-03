"""The price-history rows, written and read as the domain's own record (`BIL-R34`, `BIL-R35`).

The table is this area's, so it lives here; the three rows an entry points at — its household, the
bill and the transaction — belong to other areas, so those columns are written as the ids they are
and the keys are the migration's (`FOREIGN_KEYS` in `spendle.bills.adapters.tables`, read back by
`tests/integration/bills/test_schema.py`).

**An entry is written once and accepted once.** `record` writes the record `BIL-R34` names and
`save` writes the two columns `BIL-R35`'s acceptance fills in, and nothing writes the amounts, the
day or the transaction again: they are what happened, and a second acceptance of one entry is
refused in the domain rather than overwritten here.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.bills.adapters import tables
from spendle.bills.domain.prices import PriceChange


class SqlPriceHistory:
    """`BIL-R34`: the prices a bill has moved to, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def record(self, change: PriceChange) -> None:
        """`BIL-R34`: the entry a member's own tie of a payment to a date leaves behind."""
        await self._connection.execute(
            sa.insert(tables.bill_price_history).values(**self._values(change))
        )

    async def find_by_id(self, price_change_id: str, *, household_id: str) -> PriceChange | None:
        """`BIL-R35`: one entry of this household, or nothing (`IDN-R49`).

        The household is part of the lookup rather than a check afterwards, for the reason
        `SqlBills.find_by_id` gives: a row that was read and then refused is a row a later act could
        still reach.
        """
        found = await self._connection.execute(
            sa.select(tables.bill_price_history).where(
                tables.bill_price_history.c.id == price_change_id,
                tables.bill_price_history.c.household_id == household_id,
            )
        )
        row = found.mappings().first()
        return None if row is None else _change(row)

    async def all_of_bill(self, bill_id: str) -> list[PriceChange]:
        """One bill's history, oldest first, so a read of it is the story of what it cost."""
        found = await self._connection.execute(
            sa.select(tables.bill_price_history)
            .where(tables.bill_price_history.c.bill_id == bill_id)
            .order_by(tables.bill_price_history.c.changed_on, tables.bill_price_history.c.id)
        )
        return [_change(row) for row in found.mappings()]

    async def save(self, change: PriceChange) -> None:
        """`BIL-R35`: the acceptance, and no other column of the entry."""
        await self._connection.execute(
            sa.update(tables.bill_price_history)
            .where(tables.bill_price_history.c.id == change.id)
            .values(
                accepted_at=change.accepted_at,
                accepted_by_member_id=change.accepted_by_member_id,
            )
        )

    def _values(self, change: PriceChange) -> dict[str, object]:
        """`BIL-R34`'s record as the columns hold it, the acceptance being nothing at first."""
        return {
            "id": change.id,
            "household_id": change.household_id,
            "bill_id": change.bill_id,
            "previous_amount_minor": change.previous_amount_minor,
            "new_amount_minor": change.new_amount_minor,
            "changed_on": change.changed_on,
            "transaction_id": change.transaction_id,
            "recorded_at": change.recorded_at,
            "accepted_at": change.accepted_at,
            "accepted_by_member_id": change.accepted_by_member_id,
        }


def _change(row: RowMapping) -> PriceChange:
    """One entry as the domain holds it, from the row the database keeps (`BIL-R34`)."""
    return PriceChange(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        bill_id=str(row["bill_id"]),
        previous_amount_minor=int(row["previous_amount_minor"]),
        new_amount_minor=int(row["new_amount_minor"]),
        changed_on=row["changed_on"],
        transaction_id=str(row["transaction_id"]),
        recorded_at=row["recorded_at"],
        accepted_at=row["accepted_at"],
        accepted_by_member_id=(
            None if row["accepted_by_member_id"] is None else str(row["accepted_by_member_id"])
        ),
    )
