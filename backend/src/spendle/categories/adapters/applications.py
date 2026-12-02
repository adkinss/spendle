"""What an application of a rule changed, as rows this area owns (`CAT-R20`, `CAT-R21`).

The table is this area's, because the act is: a rule applied to rows that already exist. The rows it
changed are the accounts area's, and this module names none of them — what it holds is their ids and
the category each had before an application reached it, which is what `CAT-R21`'s undo puts back.

Nothing here updates a row of `transactions`: the categories area writes those across
`spendle.categories.application.ports.RuleTransactions`, which the composition root satisfies with
an adapter of the accounts area over this same transaction's connection, so the categories and the
records of them commit together (`SPD-R26`).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.categories.adapters import tables
from spendle.categories.domain.applications import AppliedChange


class SqlApplications:
    """`CAT-R20`, `CAT-R21`: the rows an application changed, written and read as one act each."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, changes: Sequence[AppliedChange]) -> None:
        """One row per changed transaction, all sharing the application's id (`SPD-R19`)."""
        if not changes:
            return
        await self._connection.execute(
            sa.insert(tables.rule_application_changes).values(
                [
                    {
                        "id": change.id,
                        "application_id": change.application_id,
                        "household_id": change.household_id,
                        "rule_id": change.rule_id,
                        "category_id": change.category_id,
                        "previous_category_id": change.previous_category_id,
                        "transaction_id": change.transaction_id,
                        "applied_by_member_id": change.applied_by_member_id,
                        "applied_at": change.applied_at,
                        "undone_at": change.undone_at,
                    }
                    for change in changes
                ]
            )
        )

    async def find_by_id(self, application_id: str, *, household_id: str) -> list[AppliedChange]:
        """`CAT-R21`: the rows of one application of this household, by transaction.

        The household is part of the lookup rather than a check afterwards, exactly as it is when a
        rule is read (`IDN-R49`): another household's application is never loaded.
        """
        found = await self._connection.execute(
            sa.select(tables.rule_application_changes)
            .where(
                tables.rule_application_changes.c.application_id == application_id,
                tables.rule_application_changes.c.household_id == household_id,
            )
            .order_by(tables.rule_application_changes.c.transaction_id)
        )
        return [_change(row) for row in found.mappings()]

    async def mark_undone(self, application_id: str, *, at: datetime) -> int:
        """`CAT-R21`: the instant on every row of the application, and how many they were."""
        marked = await self._connection.execute(
            sa.update(tables.rule_application_changes)
            .where(tables.rule_application_changes.c.application_id == application_id)
            .values(undone_at=at)
        )
        return int(marked.rowcount or 0)


def _change(row: RowMapping) -> AppliedChange:
    """One changed row as the domain holds it, from the row the database keeps."""
    return AppliedChange(
        id=str(row["id"]),
        application_id=str(row["application_id"]),
        household_id=str(row["household_id"]),
        rule_id=str(row["rule_id"]),
        transaction_id=str(row["transaction_id"]),
        category_id=str(row["category_id"]),
        previous_category_id=(
            None if row["previous_category_id"] is None else str(row["previous_category_id"])
        ),
        applied_by_member_id=str(row["applied_by_member_id"]),
        applied_at=row["applied_at"],
        undone_at=row["undone_at"],
    )
