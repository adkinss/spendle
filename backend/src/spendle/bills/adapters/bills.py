"""The bill rows, written and read as the domain's own record (`PLAN.md` section 3).

The table is this area's, so it lives here; the five rows a bill points at — its household, the
account, the category, the member who made it and the candidate it came from — belong to other
areas, so those columns are written as the ids they are and the keys are the migration's
(`FOREIGN_KEYS` in `spendle.bills.adapters.tables`, read back by
`tests/integration/bills/test_schema.py`).

`save` is `BIL-R19`'s write: the facts a change may move, under the id the bill always had. What
it does not move is everything that is not a member's to change — the household, the moment it was
made, the member who made it and the candidate it came from.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.bills.adapters import tables
from spendle.bills.domain.bills import Bill, BillKind, BillState
from spendle.bills.domain.detection import Cadence


class SqlBills:
    """Bills, as the schema holds them (`BIL-R10`)."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, bill: Bill) -> None:
        """Write one bill, with the candidate it came from when it came from one."""
        await self._connection.execute(sa.insert(tables.bills).values(**self._values(bill)))

    async def find_by_id(self, bill_id: str, *, household_id: str) -> Bill | None:
        """One bill of this household, or nothing (`IDN-R49`).

        The household is part of the lookup rather than a check afterwards, so another household's
        bill is never loaded: a row that was read and then refused is a row a later act could
        still reach.
        """
        found = await self._connection.execute(
            sa.select(tables.bills).where(
                tables.bills.c.id == bill_id, tables.bills.c.household_id == household_id
            )
        )
        row = found.mappings().first()
        return None if row is None else _bill(row)

    async def find_by_candidate(self, candidate_id: str, *, household_id: str) -> Bill | None:
        """The bill a candidate became, or nothing (`BIL-R10`, `BIL-R11`).

        A candidate makes at most one bill, because confirming it twice is refused (`BIL-R11`);
        the limit of one makes that the database's answer too, should an act ever forget to ask.
        """
        found = await self._connection.execute(
            sa.select(tables.bills)
            .where(
                tables.bills.c.candidate_id == candidate_id,
                tables.bills.c.household_id == household_id,
            )
            .limit(1)
        )
        row = found.mappings().first()
        return None if row is None else _bill(row)

    async def all_of_household(self, household_id: str) -> list[Bill]:
        """Every bill of the household, oldest first (`BIL-R19`'s list, and slice 5.6's scope)."""
        found = await self._connection.execute(
            sa.select(tables.bills)
            .where(tables.bills.c.household_id == household_id)
            .order_by(tables.bills.c.created_at, tables.bills.c.id)
        )
        return [_bill(row) for row in found.mappings()]

    async def save(self, bill: Bill) -> None:
        """`BIL-R19`: the facts a change may move, under the id the bill always had."""
        await self._connection.execute(
            sa.update(tables.bills)
            .where(tables.bills.c.id == bill.id)
            .values(
                description=bill.description,
                kind=bill.kind.value,
                expected_amount_minor=bill.expected_amount_minor,
                cadence=None if bill.cadence is None else bill.cadence.value,
                next_due_date=bill.next_due_date,
                account_id=bill.account_id,
                category_id=bill.category_id,
                match_text=bill.match_text,
                amount_tolerance_percent=bill.amount_tolerance_percent,
                state=bill.state.value,
            )
        )

    def _values(self, bill: Bill) -> dict[str, object]:
        """`BIL-R10`'s record as the columns hold it: enums as their words, a cadence as nothing."""
        return {
            "id": bill.id,
            "household_id": bill.household_id,
            "description": bill.description,
            "kind": bill.kind.value,
            "expected_amount_minor": bill.expected_amount_minor,
            "cadence": None if bill.cadence is None else bill.cadence.value,
            "next_due_date": bill.next_due_date,
            "account_id": bill.account_id,
            "category_id": bill.category_id,
            "match_text": bill.match_text,
            "amount_tolerance_percent": bill.amount_tolerance_percent,
            "state": bill.state.value,
            "candidate_id": bill.candidate_id,
            "created_at": bill.created_at,
            "created_by_member_id": bill.created_by_member_id,
        }


def _bill(row: RowMapping) -> Bill:
    """A bill as the domain holds one, from the row the database keeps (`BIL-R10`)."""
    return Bill(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        description=str(row["description"]),
        kind=BillKind(str(row["kind"])),
        expected_amount_minor=int(row["expected_amount_minor"]),
        cadence=None if row["cadence"] is None else Cadence(str(row["cadence"])),
        next_due_date=row["next_due_date"],
        account_id=None if row["account_id"] is None else str(row["account_id"]),
        category_id=None if row["category_id"] is None else str(row["category_id"]),
        match_text=str(row["match_text"]),
        amount_tolerance_percent=int(row["amount_tolerance_percent"]),
        state=BillState(str(row["state"])),
        candidate_id=None if row["candidate_id"] is None else str(row["candidate_id"]),
        created_at=row["created_at"],
        created_by_member_id=str(row["created_by_member_id"]),
    )
