"""The categories area's two files: `OPS-R27`'s categories and rules, with `OPS-R31`'s order.

Both files are the household's own: `004` makes the categories and the rules a household-level set
that every member reads and only an Owner or a Member changes (`CAT-R06`), so there is no member to
scope these rows to and this module applies no visibility rule at all — the one rule in this area's
own domain is about who may *change* a category, which an export does not do.

**The order is a fact, not a convenience.** The categories come out by name and then id, which is
the order the set is listed in (`CAT-R01`'s own read), and the rules by priority and then id, which
is the order they are applied in (`CAT-R15`). Two exports of one household therefore hold the same
rows in the same order (`OPS-R31`), and a member comparing this month's rules file with last
month's is comparing the same list.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.categories.adapters import tables
from spendle.categories.application.ports import Database
from spendle.shared.domain.exporting import AFile, the_row_of
from spendle.shared.domain.viewer import Viewer

#: `OPS-R27`: the columns of `categories.csv`.
CATEGORIES_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the category's own id, and what a transaction's category_id names"),
    ("name", "the name a member sees and edits"),
    ("kind", "SPENDING, INCOME or TRANSFER as the category was made"),
    ("color", "the chart slot it is drawn in"),
    ("created_at", "when it was made, as an instant with its offset in UTC"),
    ("default_name", "the name setup gave it, where it was one of the first"),
)
#: `OPS-R27`: the columns of `rules.csv`. The tests and their values are separate columns because a
#: rule is a condition, and one column per test is what makes a file readable as a rule list.
RULES_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the rule's own id"),
    ("category_id", "the category it puts a row in (see categories.csv)"),
    ("priority", "the order it is tried in, lowest first"),
    ("state", "ACTIVE, or PAUSED while it is kept but not applied"),
    ("description_test", "how the description is compared, where the rule tests one"),
    ("description_value", "what the description is compared with"),
    ("payee_test", "how the payee is compared, where the rule tests one"),
    ("payee_value", "what the payee is compared with"),
    ("amount_min_minor", "the low end of the amount it matches, in minor units"),
    ("amount_max_minor", "the high end of the amount it matches, in minor units"),
    ("account_id", "the account it is limited to, where it is limited to one"),
    ("created_at", "when it was made, as an instant with its offset in UTC"),
)


class SqlTheCategoryFiles:
    """`OPS-R27`: this area's two files, over one transaction's own connection."""

    name = "categories"

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def the_files(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`OPS-R27`: the categories and rules of this viewer's household, in their own orders."""
        categories = (
            await self._connection.execute(
                sa.select(*[tables.categories.c[name] for name, _ in CATEGORIES_COLUMNS])
                .where(tables.categories.c.household_id == viewer.household_id)
                .order_by(tables.categories.c.name_key, tables.categories.c.id)
            )
        ).mappings()
        rules = (
            await self._connection.execute(
                sa.select(*[tables.category_rules.c[name] for name, _ in RULES_COLUMNS])
                .where(tables.category_rules.c.household_id == viewer.household_id)
                .order_by(tables.category_rules.c.priority, tables.category_rules.c.id)
            )
        ).mappings()
        return (
            AFile(
                file_name="categories.csv",
                columns=CATEGORIES_COLUMNS,
                rows=tuple(
                    the_row_of([row[name] for name, _ in CATEGORIES_COLUMNS]) for row in categories
                ),
            ),
            AFile(
                file_name="rules.csv",
                columns=RULES_COLUMNS,
                rows=tuple(the_row_of([row[name] for name, _ in RULES_COLUMNS]) for row in rules),
            ),
        )


class TheCategoriesAnExportHolds:
    """`OPS-R27`: this area's two files, as the operations area's port asks for them."""

    name = "categories"

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def files_for(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`OPS-R27`: the household's categories and rules, which every member may read."""
        async with self._database.repositories() as repositories:
            return await repositories.exporting.the_files(viewer=viewer)
