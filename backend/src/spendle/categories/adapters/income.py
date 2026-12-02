"""Which of a household's categories are the income kind's, crossed from the bills area: `BIL-R06`.

The bills area declares the port (`spendle.bills.application.ports.IncomeCategories`) and makes
the mark (`spendle.bills.domain.detection.with_the_income_mark`); the kind is this area's own
column (`CAT-R01`), so this area's adapter is what the composition root hands it — over the
caller's own connection, exactly as `SqlStartingCategories` is handed to the identity area's
setup.

Nothing here decides what "income" means: the answer is the ids of the rows whose kind is
`INCOME`, which is the one word `CAT-R01` defines, and the reading of a group of such rows is the
bills area's. The answer is a set rather than a list because that is how it is used — a row's
category is looked up in it — and it is empty for a household with none, which is the answer a
household set up before `004`'s default set would give.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.categories.adapters import tables
from spendle.categories.domain.categories import CategoryKind


class SqlIncomeCategories:
    """`BIL-R06`: the ids of the household's `INCOME` categories."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def income_category_ids(self, *, household_id: str) -> frozenset[str]:
        """`CAT-R01`, `CAT-R03`: every category of this household whose kind is `INCOME`.

        The household is part of the query rather than a filter afterwards, so another household's
        categories cannot be named — the same shape every read of a category has (`CAT-R11`).
        """
        found = await self._connection.execute(
            sa.select(tables.categories.c.id).where(
                tables.categories.c.household_id == household_id,
                tables.categories.c.kind == CategoryKind.INCOME.value,
            )
        )
        return frozenset(str(row[0]) for row in found)
