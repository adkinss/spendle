"""The category and rule rows, written and read as the domain's own records (`PLAN.md` section 3).

The two tables are this area's, so both live here; the four rows a delete moves that belong to the
accounts area are `spendle.accounts.adapters.categorised`, over the same connection, because no area
reads another's metadata (`tests/unit/test_layering.py`).
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.categories.adapters import tables
from spendle.categories.domain.categories import Category, CategoryColor, CategoryKind


class SqlCategories:
    """Categories, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, category: Category, *, default_name: str | None = None) -> None:
        """Write one category.

        `name_key` is not passed: the column is generated from the name, and that is what makes
        `CAT-R02`'s case-insensitive uniqueness a property of the row rather than of a caller. The
        kind and the colour are written once, at creation, and no method here changes either.

        `CAT-R37`'s recorded name is the one argument a caller may add, and only setup passes it:
        the fourteen rows `CAT-R03` makes say which name setup gave them, every category a member
        makes records nothing, and no method here changes a recorded name afterwards — a rename
        touches `name` alone (`save_name`).
        """
        await self._connection.execute(
            sa.insert(tables.categories).values(
                id=category.id,
                household_id=category.household_id,
                name=category.name,
                kind=category.kind.value,
                color=category.color.value,
                created_at=category.created_at,
                default_name=default_name,
            )
        )

    async def find_by_id(self, category_id: str, *, household_id: str) -> Category | None:
        """One category of this household, or nothing (`CAT-R11`).

        The household is part of the lookup rather than a check afterwards, so another household's
        category is never loaded: a row that was read and then refused is a row a later rule could
        still reach.
        """
        found = await self._connection.execute(
            sa.select(tables.categories).where(
                tables.categories.c.id == category_id,
                tables.categories.c.household_id == household_id,
            )
        )
        row = found.mappings().first()
        return None if row is None else _category(row)

    async def all_of_household(self, household_id: str) -> list[Category]:
        """`CAT-R11`: every category of the household, whoever is asking.

        Ordered by the generated name key and then by creation, so a list read twice holds the same
        order both times and two categories cannot swap places between two reads.
        """
        found = await self._connection.execute(
            sa.select(tables.categories)
            .where(tables.categories.c.household_id == household_id)
            .order_by(tables.categories.c.name_key, tables.categories.c.created_at)
        )
        return [_category(row) for row in found.mappings()]

    async def save_name(self, category_id: str, name: str) -> None:
        """`CAT-R02`: the name, and nothing else about the category."""
        await self._update(category_id, name=name)

    async def save_color(self, category_id: str, color: CategoryColor) -> None:
        """`CAT-R05`: the colour, and nothing else about the category."""
        await self._update(category_id, color=CategoryColor(color).value)

    async def count_rules(self, category_id: str) -> int:
        """How many rules name the category (`CAT-R08`, `CAT-R12`)."""
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(tables.category_rules)
            .where(tables.category_rules.c.category_id == category_id)
        )
        return int(found.scalar_one())

    async def move_rules(self, category_id: str, *, to: str) -> int:
        """`CAT-R08`: every rule that names the category, moved, and how many there were."""
        moved = await self._connection.execute(
            sa.update(tables.category_rules)
            .where(tables.category_rules.c.category_id == category_id)
            .values(category_id=to)
        )
        return int(moved.rowcount or 0)

    async def remove(self, category_id: str) -> None:
        """`CAT-R08`: the row itself, once nothing names it."""
        await self._connection.execute(
            sa.delete(tables.categories).where(tables.categories.c.id == category_id)
        )

    async def _update(self, category_id: str, **changes: object) -> None:
        """One category's row, with the columns a use case decided have changed."""
        await self._connection.execute(
            sa.update(tables.categories)
            .where(tables.categories.c.id == category_id)
            .values(**changes)
        )


def _category(row: RowMapping) -> Category:
    """A category as the domain holds one, from the row the database keeps."""
    return Category(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        name=str(row["name"]),
        kind=CategoryKind(str(row["kind"])),
        color=CategoryColor(str(row["color"])),
        created_at=row["created_at"],
    )
