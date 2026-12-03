"""One of the categories setup made, crossed from the insights area: `CAT-R37`, `INS-R20`.

`INS-R20` reads spending in "the "Fees" category that setup created (`CAT-R03`), tracked by
that category's id so renaming it keeps the rule working". Which row that is cannot be
answered from the name it has — a member may rename it (`CAT-R02`) — so `CAT-R37` has setup
record the name it gave each row, and this is the read of that record.

The port is the insights area's (`spendle.insights.application.ports`) and this is what the
composition root hands it, exactly as `SqlIncomeCategories` is handed to the bills and
forecast areas: the row is this area's own, and nothing here imports the area that asks. The
answer is two plain strings rather than a record of this area's domain, for the reason the
income read answers a `frozenset[str]` — a type of this area's would have to be imported by an
area that may not name it.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.categories.adapters import tables


class SqlSetupCategories:
    """`CAT-R37`: the categories setup made, read by the name setup gave them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def find_by_default_name(
        self, default_name: str, *, household_id: str
    ) -> tuple[str, str] | None:
        """`CAT-R37`, `INS-R20`: the category setup made under this name, or nothing.

        The answer is `(the category's id, the name it has now)` — the id, because that is
        what `INS-R20` tracks the rule by, and the current name, because that is what a
        sentence calls the category — or `None` for a household that has renamed it out of
        existence, deleted it, or never had a category setup made under that name. The
        household is part of the lookup rather than a check afterwards (`CAT-R11`), so another
        household's category is never loaded.

        The recorded name is read as setup wrote it, exactly: `CAT-R37` records the spec's own
        word, and a row that recorded something else is a row setup did not write.
        """
        found = await self._connection.execute(
            sa.select(tables.categories.c.id, tables.categories.c.name).where(
                tables.categories.c.household_id == household_id,
                tables.categories.c.default_name == default_name,
            )
        )
        row = found.first()
        return None if row is None else (str(row[0]), str(row[1]))
