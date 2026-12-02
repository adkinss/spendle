"""The candidate rows, written as the domain's own record (`PLAN.md` section 3), and repeatably.

`BIL-R07` is the whole of this module's shape: detection creates exactly one candidate per
merchant, account and cadence however often it runs, and the way that is true is that `store`
writes the *row* rather than a row. A group the household has already been offered is written
again with the facts the run found — the amount, the day, how many rows it now holds, and the last
date and instant it was seen — and keeps the id and `first_seen_at` it was given the first time.
So a run may repeat, a group may grow from three rows to four, and the household is offered one
thing rather than a pile of copies.

The write is `ON CONFLICT ... DO UPDATE` over the unique key the migration creates
(`uq_bill_candidates_one_candidate_per_group`), and it answers with the row as it now stands: the
caller learns which candidate it has either way, which is what a screen showing a proposal needs.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.bills.adapters import tables
from spendle.bills.domain.candidates import StoredCandidate
from spendle.bills.domain.detection import Cadence


class SqlCandidates:
    """Candidates, as the schema holds them, one row per group (`BIL-R07`)."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def store(self, candidate: StoredCandidate) -> StoredCandidate:
        """`BIL-R07`: this group's row, written for the first time or found again.

        What a second run must not change is the identity of the row — the id and the instant the
        group was first seen — so both are kept when the row is already there, and every fact a
        run reads from the rows themselves is written again. A run that finds one more occurrence
        of a group therefore moves its count and its last date, which is what makes a proposal
        follow the transactions it is about rather than freeze at what it once was.
        """
        statement = (
            pg_insert(tables.bill_candidates)
            .values(
                id=candidate.id,
                household_id=candidate.household_id,
                merchant=candidate.merchant,
                account_id=candidate.account_id,
                cadence=candidate.cadence.value,
                day=candidate.day,
                expected_amount_minor=candidate.expected_amount_minor,
                occurrences=candidate.occurrences,
                last_posted_date=candidate.last_posted_date,
                first_seen_at=candidate.first_seen_at,
                last_seen_at=candidate.last_seen_at,
            )
            .on_conflict_do_update(
                constraint="uq_bill_candidates_one_candidate_per_group",
                set_={
                    "day": candidate.day,
                    "expected_amount_minor": candidate.expected_amount_minor,
                    "occurrences": candidate.occurrences,
                    "last_posted_date": candidate.last_posted_date,
                    "last_seen_at": candidate.last_seen_at,
                },
            )
            .returning(tables.bill_candidates)
        )
        found = await self._connection.execute(statement)
        return _candidate(found.mappings().one())

    async def find_by_id(self, candidate_id: str, *, household_id: str) -> StoredCandidate | None:
        """One candidate of this household, or nothing (`BIL-R11`)."""
        found = await self._connection.execute(
            sa.select(tables.bill_candidates).where(
                tables.bill_candidates.c.id == candidate_id,
                tables.bill_candidates.c.household_id == household_id,
            )
        )
        row = found.mappings().first()
        return None if row is None else _candidate(row)

    async def all_of_household(self, household_id: str) -> list[StoredCandidate]:
        """Every candidate the household holds, by merchant and then id (`BIL-R07`)."""
        found = await self._connection.execute(
            sa.select(tables.bill_candidates)
            .where(tables.bill_candidates.c.household_id == household_id)
            .order_by(tables.bill_candidates.c.merchant, tables.bill_candidates.c.id)
        )
        return [_candidate(row) for row in found.mappings()]

    async def remove(self, candidate_id: str) -> None:
        """`BIL-R11`: the row a member answered, which is a proposal dismissed rather than kept."""
        await self._connection.execute(
            sa.delete(tables.bill_candidates).where(tables.bill_candidates.c.id == candidate_id)
        )


def _candidate(row: RowMapping) -> StoredCandidate:
    """One candidate as the domain holds it, from the row the database keeps."""
    return StoredCandidate(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        merchant=str(row["merchant"]),
        account_id=str(row["account_id"]),
        cadence=Cadence(str(row["cadence"])),
        day=None if row["day"] is None else int(row["day"]),
        expected_amount_minor=int(row["expected_amount_minor"]),
        occurrences=int(row["occurrences"]),
        last_posted_date=row["last_posted_date"],
        first_seen_at=row["first_seen_at"],
        last_seen_at=row["last_seen_at"],
    )
