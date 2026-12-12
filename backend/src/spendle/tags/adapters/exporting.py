"""The tags area's two files: `OPS-R27`'s tags and the tags a transaction carries (`TAG-R21`).

Both files are the household's own: `TAG-R06` makes the set one set per household that every member
reads, so there is no member to scope these rows to and this module applies no visibility rule at
all — the one rule in this area's own domain is about who may *change* a tag, which an export does
not do. An Owner's export holds the same two files as a Member's (`OPS-R29` adds three of the
identity area's and nothing of this area's).

**The scope is written, not left out.** `tags.csv` holds the category a tag is tied to, and the
column is empty for a global tag: `TAG-R04` makes global-or-tied a fact about the tag, so an
empty column is that fact rather than a gap, and a member restoring the file gets both kinds back.

**The order is a fact, not a convenience.** The tags come out by name and then id, which is the
order the set is listed in (`TAG-R02`'s own read), and the join by transaction and then tag, which
is the pair its primary key is made of (`TAG-R09`). Two exports of one household therefore hold the
same rows in the same order (`OPS-R31`), and a member comparing this month's tags file with last
month's is comparing the same list.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.shared.domain.exporting import AFile, the_row_of
from spendle.shared.domain.viewer import Viewer
from spendle.tags.adapters import tables
from spendle.tags.application.ports import Database

#: `OPS-R27`, `TAG-R21`: the columns of `tags.csv`.
TAGS_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the tag's own id"),
    ("name", "the name a member sees and edits"),
    ("color", "the chart slot the tag uses"),
    ("category_id", "the category it is tied to, or empty for a global tag"),
    ("created_at", "when a member made the tag, in UTC"),
)
#: `OPS-R27`, `TAG-R21`: the columns of `transaction-tags.csv`, one row for each tag a transaction
#: carries. The pair is the record (`TAG-R09`), so both halves of it are columns of their own.
TRANSACTION_TAGS_COLUMNS: tuple[tuple[str, str], ...] = (
    ("transaction_id", "the transaction it belongs to"),
    ("tag_id", "the tag it carries"),
    ("added_at", "when a member put it there, in UTC"),
)


class SqlTheTagFiles:
    """`OPS-R27`: this area's two files, over one transaction's own connection."""

    name = "tags"

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def the_files(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`TAG-R21`: the household's tags, and which transaction carries which."""
        tags = (
            await self._connection.execute(
                sa.select(*[tables.tags.c[name] for name, _ in TAGS_COLUMNS])
                .where(tables.tags.c.household_id == viewer.household_id)
                .order_by(tables.tags.c.name_key, tables.tags.c.id)
            )
        ).mappings()
        carried = (
            await self._connection.execute(
                sa.select(
                    *[tables.transaction_tags.c[name] for name, _ in TRANSACTION_TAGS_COLUMNS]
                )
                .join(tables.tags, tables.tags.c.id == tables.transaction_tags.c.tag_id)
                .where(tables.tags.c.household_id == viewer.household_id)
                .order_by(
                    tables.transaction_tags.c.transaction_id, tables.transaction_tags.c.tag_id
                )
            )
        ).mappings()
        return (
            AFile(
                file_name="tags.csv",
                columns=TAGS_COLUMNS,
                rows=tuple(the_row_of([row[name] for name, _ in TAGS_COLUMNS]) for row in tags),
            ),
            AFile(
                file_name="transaction-tags.csv",
                columns=TRANSACTION_TAGS_COLUMNS,
                rows=tuple(
                    the_row_of([row[name] for name, _ in TRANSACTION_TAGS_COLUMNS])
                    for row in carried
                ),
            ),
        )


class TheTagsAnExportHolds:
    """`OPS-R27`: this area's two files, as the operations area's port asks for them."""

    name = "tags"

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def files_for(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`TAG-R21`: the household's tags and the join, which every member may read."""
        async with self._database.repositories() as repositories:
            return await repositories.exporting.the_files(viewer=viewer)
