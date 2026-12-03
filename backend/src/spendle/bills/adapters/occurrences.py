"""The occurrence rows: the dates a bill falls due on, written and read (`BIL-R16` to `BIL-R20`).

The table is this area's, so it lives here. Two of its columns point at other areas' rows — the
bill and the transaction that paid it — so they are written as the ids they are and the keys are
the migration's (`FOREIGN_KEYS` in `spendle.bills.adapters.tables`).

**A recomputation moves the open rows and nothing else.** `BIL-R20` keeps the occurrences a member
has already paid, and `BIL-R19` recomputes the rest: `replace_the_open` deletes this bill's rows
nobody has answered — no paying transaction and no skip — and writes the fresh schedule in their
place, in one statement pair inside the act's own transaction, so a failure leaves the schedule it
found.

**"Open" is one clause, in one place.** `the_settled_ones` of `spendle.bills.domain.occurrences` is
the rows a member has answered, so the two writes that are about the others — the delete a
recomputation makes and the amount an accepted price writes (`BIL-R35`) — share `_the_open_ones_of`
rather than each spelling the two nulls out again: a rule written twice is a rule that can come to
mean two things.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.bills.adapters import tables
from spendle.bills.domain.occurrences import Occurrence


class SqlOccurrences:
    """The dates a bill falls due on, as the schema holds them (`BIL-R16`)."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def write(self, occurrences: Sequence[Occurrence]) -> None:
        """`BIL-R16`: one bill's whole schedule, as one insert."""
        if not occurrences:
            return
        await self._connection.execute(
            sa.insert(tables.bill_occurrences), [self._values(one) for one in occurrences]
        )

    async def all_of_bill(self, bill_id: str) -> list[Occurrence]:
        """One bill's occurrences, by date, so a read and a recomputation see the same order."""
        found = await self._connection.execute(
            sa.select(tables.bill_occurrences)
            .where(tables.bill_occurrences.c.bill_id == bill_id)
            .order_by(tables.bill_occurrences.c.due_date, tables.bill_occurrences.c.id)
        )
        return [_occurrence(row) for row in found.mappings()]

    async def all_of_household(self, household_id: str) -> list[Occurrence]:
        """`BIL-R22`: every date the household's bills hold, by bill and then by date.

        One join rather than a read per bill, because matching asks about the whole household at
        once: the household is the bill's own column, so the dates of its bills are the dates this
        selects.
        """
        found = await self._connection.execute(
            sa.select(tables.bill_occurrences)
            .join(tables.bills, tables.bill_occurrences.c.bill_id == tables.bills.c.id)
            .where(tables.bills.c.household_id == household_id)
            .order_by(tables.bill_occurrences.c.bill_id, tables.bill_occurrences.c.due_date)
        )
        return [_occurrence(row) for row in found.mappings()]

    async def find_by_id(self, occurrence_id: str) -> Occurrence | None:
        """One date, or nothing (`BIL-R26`)."""
        found = await self._connection.execute(
            sa.select(tables.bill_occurrences).where(tables.bill_occurrences.c.id == occurrence_id)
        )
        row = found.mappings().first()
        return None if row is None else _occurrence(row)

    async def save(self, occurrence: Occurrence) -> None:
        """`BIL-R22`, `BIL-R26`: the three columns a match and an unlink move, and no others.

        The date, the amount the row expects and the instant it was written are its own facts and
        stay as they are (`BIL-R28`): what a payment writes is the transaction that pays it, and
        what an unlink writes is that column going back to nothing.
        """
        await self._connection.execute(
            sa.update(tables.bill_occurrences)
            .where(tables.bill_occurrences.c.id == occurrence.id)
            .values(
                paid_transaction_id=occurrence.paid_transaction_id,
                skipped_at=occurrence.skipped_at,
                skipped_by_member_id=occurrence.skipped_by_member_id,
            )
        )

    async def replace_the_open(self, bill_id: str, occurrences: Sequence[Occurrence]) -> None:
        """`BIL-R19`, `BIL-R20`: the open rows go and these take their place; a settled one stays.

        The delete comes first, because a recomputed date may be the date an open row already
        holds and one date is one row (`BIL-R16`'s own key).
        """
        await self._connection.execute(
            sa.delete(tables.bill_occurrences).where(*_the_open_ones_of(bill_id))
        )
        await self.write(occurrences)

    async def write_what_they_expect(self, occurrences: Sequence[Occurrence]) -> None:
        """`BIL-R35`: what each of these rows now expects, and no other column of them.

        One statement per row, because each carries its own amount and the caller has decided which
        rows these are: the open ones, told here to write the amount an accepted price moved. The
        three facts a member's own acts write — the paying transaction and the skip — are
        `save`'s, and this never touches them (`BIL-R28` is the other side of the same line).
        """
        for occurrence in occurrences:
            await self._connection.execute(
                sa.update(tables.bill_occurrences)
                .where(tables.bill_occurrences.c.id == occurrence.id)
                .values(expected_amount_minor=occurrence.expected_amount_minor)
            )

    def _values(self, occurrence: Occurrence) -> dict[str, object]:
        """One row as the columns hold it, with the two a member's acts fill left empty."""
        return {
            "id": occurrence.id,
            "bill_id": occurrence.bill_id,
            "due_date": occurrence.due_date,
            "expected_amount_minor": occurrence.expected_amount_minor,
            "paid_transaction_id": occurrence.paid_transaction_id,
            "skipped_at": occurrence.skipped_at,
            "skipped_by_member_id": occurrence.skipped_by_member_id,
            "created_at": occurrence.created_at,
        }


def _the_open_ones_of(bill_id: str) -> tuple[sa.ColumnElement[bool], ...]:
    """`BIL-R20`, `BIL-R35`: one bill's rows nobody has answered, as `the_open_ones` in SQL.

    A row is settled when it has a paying transaction or a skip, which is what
    `spendle.bills.domain.occurrences`'s two properties say and what this spells out for the two
    statements that are about the others.
    """
    return (
        tables.bill_occurrences.c.bill_id == bill_id,
        tables.bill_occurrences.c.paid_transaction_id.is_(None),
        tables.bill_occurrences.c.skipped_at.is_(None),
    )


def _occurrence(row: RowMapping) -> Occurrence:
    """One date as the domain holds it, from the row the database keeps (`BIL-R16`)."""
    return Occurrence(
        id=str(row["id"]),
        bill_id=str(row["bill_id"]),
        due_date=row["due_date"],
        expected_amount_minor=int(row["expected_amount_minor"]),
        paid_transaction_id=(
            None if row["paid_transaction_id"] is None else str(row["paid_transaction_id"])
        ),
        skipped_at=row["skipped_at"],
        skipped_by_member_id=(
            None if row["skipped_by_member_id"] is None else str(row["skipped_by_member_id"])
        ),
        created_at=row["created_at"],
    )
