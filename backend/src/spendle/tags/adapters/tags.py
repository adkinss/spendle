"""The tag rows, written and read as the domain's own records (`PLAN.md` section 3).

Both of this area's tables are here, and the join among them is why the counts need no other area:
`TAG-R08`'s "how many transactions carry this tag" is a count of `transaction_tags`, which slice
16.3 gave this area. Slice 16.5 adds the join's own rows: which tags one transaction carries
(`TAG-R09`), one tag put on it or taken off it (`TAG-R10`), and the set a category change takes off
(`TAG-R15`, `TAG-R16`). Slice 16.6 adds the two reads and writes a *category's* acts need — the tags
tied to a category, moved to a delete's target (`TAG-R18`), and the scope of each tag on a set of
rows, which is what `TAG-R19`'s rule is read from. A tag's *scope name* is not here — that is a
category's own column, and it crosses through `spendle.categories.adapters.tags`.

**The rules about a tag on a transaction are not here either.** What is in scope for a row, how many
tags one may carry, which of them a category leaves out, and which of them is tied to another
category are `spendle.tags.domain.tags.in_scope_for` and its neighbours, and
`spendle.tags.adapters.on_transactions` and `on_categories` are what apply them over this store — so
no statement below decides anything.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.tags.adapters import tables
from spendle.tags.domain.tags import Tag, TagColor


class SqlTags:
    """Tags, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, tag: Tag) -> None:
        """Write one tag.

        `name_key` is not passed: the column is generated from the name, and that is what makes
        `TAG-R02`'s case-insensitive uniqueness a property of the row rather than of a caller. The
        scope is written once, at creation, and no method here changes it (`TAG-R04`).
        """
        await self._connection.execute(
            sa.insert(tables.tags).values(
                id=tag.id,
                household_id=tag.household_id,
                name=tag.name,
                category_id=tag.category_id,
                color=tag.color.value,
                created_at=tag.created_at,
            )
        )

    async def find_by_id(self, tag_id: str, *, household_id: str) -> Tag | None:
        """One tag of this household, or nothing (`TAG-R06`).

        The household is part of the lookup rather than a check afterwards, so another household's
        tag is never loaded: a row that was read and then refused is a row a later rule could still
        reach (`SPD-R11`).
        """
        found = await self._connection.execute(
            sa.select(tables.tags).where(
                tables.tags.c.id == tag_id,
                tables.tags.c.household_id == household_id,
            )
        )
        row = found.mappings().first()
        return None if row is None else _tag(row)

    async def all_of_household(self, household_id: str) -> list[Tag]:
        """`TAG-R06`: every tag of the household, whoever is asking.

        Ordered by the generated name key and then by creation, so a set read twice holds the same
        order both times and two tags cannot swap places between two reads.
        """
        found = await self._connection.execute(
            sa.select(tables.tags)
            .where(tables.tags.c.household_id == household_id)
            .order_by(tables.tags.c.name_key, tables.tags.c.created_at)
        )
        return [_tag(row) for row in found.mappings()]

    async def carried_tags(self, transaction_id: str) -> list[Tag]:
        """`TAG-R09`: the tags one transaction carries, in the order they were added.

        The order is `added_at`'s and then the tag's name, which is `TAG-S11`'s: the pills are drawn
        in the order a member put them on, and two tags added at one instant have an order two reads
        of them agree on rather than one the ids' random tails decide.
        """
        found = await self._connection.execute(
            sa.select(tables.tags)
            .select_from(
                tables.transaction_tags.join(
                    tables.tags, tables.tags.c.id == tables.transaction_tags.c.tag_id
                )
            )
            .where(tables.transaction_tags.c.transaction_id == transaction_id)
            .order_by(tables.transaction_tags.c.added_at, tables.tags.c.name_key)
        )
        return [_tag(row) for row in found.mappings()]

    async def add_a_carrier(self, *, transaction_id: str, tag_id: str, at: datetime) -> None:
        """`TAG-R09`, `TAG-R12`: one tag on one transaction, once.

        The pair is the join's primary key, so a second write of the same pair would fail rather
        than store a second row (`SPD-R19`); what a caller does with a tag the row already carries
        is `TAG-R12`'s, and it is decided before this is called.
        """
        await self._connection.execute(
            sa.insert(tables.transaction_tags).values(
                transaction_id=transaction_id, tag_id=tag_id, added_at=at
            )
        )

    async def remove_a_carrier(self, *, transaction_id: str, tag_id: str) -> bool:
        """`TAG-R10`: one tag off one transaction, and whether the row was carrying it."""
        removed = await self._connection.execute(
            sa.delete(tables.transaction_tags).where(
                tables.transaction_tags.c.transaction_id == transaction_id,
                tables.transaction_tags.c.tag_id == tag_id,
            )
        )
        return bool(removed.rowcount)

    async def remove_carriers_of_a_row(self, *, transaction_id: str, tag_ids: Sequence[str]) -> int:
        """`TAG-R15`, `TAG-R16`: these tags off one transaction, and how many rows went.

        One statement for the whole set, because the tags a category takes off are a set rather than
        an act per tag: `TAG-R15` makes the removal part of the act that changed the category, and a
        member made one change.
        """
        if not tag_ids:
            return 0
        removed = await self._connection.execute(
            sa.delete(tables.transaction_tags).where(
                tables.transaction_tags.c.transaction_id == transaction_id,
                tables.transaction_tags.c.tag_id.in_(list(tag_ids)),
            )
        )
        return int(removed.rowcount or 0)

    async def move_tied_tags(self, category_id: str, *, to: str | None) -> int:
        """`TAG-R18`: every tag tied to this category, tied to `to` instead, and how many moved.

        `to` is the delete's target, or `None` when that target is uncategorized — which is the one
        value that keeps every transaction's tags in scope, because a tag left tied to a category
        that is gone is in scope for nothing (`TAG-R04`, `TAG-R11`). One statement for the whole
        set, because the tags tied to a category are a set rather than an act per tag, and the count
        is the statement's own row count so it is what really moved (`SPD-R25`).
        """
        moved = await self._connection.execute(
            sa.update(tables.tags)
            .where(tables.tags.c.category_id == category_id)
            .values(category_id=to)
        )
        return int(moved.rowcount or 0)

    async def scopes_of_the_tags_on(
        self, transaction_ids: Sequence[str]
    ) -> list[tuple[str, str | None]]:
        """`TAG-R19`: the transaction and the scope of each tag it carries, one pair per tag.

        The scope comes back as the tag's own column rather than as a yes or a no, so the rule about
        which of them stands in a rule's way stays in `spendle.tags.domain.tags` and no statement
        here decides it. The ids are the caller's own already-read rows (`CAT-R23`), so nothing here
        reads an account or repeats what a member may see.
        """
        if not transaction_ids:
            return []
        found = await self._connection.execute(
            sa.select(
                tables.transaction_tags.c.transaction_id,
                tables.tags.c.category_id,
            )
            .select_from(
                tables.transaction_tags.join(
                    tables.tags, tables.tags.c.id == tables.transaction_tags.c.tag_id
                )
            )
            .where(tables.transaction_tags.c.transaction_id.in_(list(transaction_ids)))
        )
        return [
            (str(transaction_id), None if scope is None else str(scope))
            for transaction_id, scope in found.all()
        ]

    async def counts_of_household(self, household_id: str) -> Mapping[str, int]:
        """`TAG-R08`: how many transactions carry each tag of the household, by the tag's id.

        One query for the whole set: the join is grouped by the tag, and a tag no transaction
        carries is simply absent from the answer, which a caller reads as nought.
        """
        found = await self._connection.execute(
            sa.select(tables.transaction_tags.c.tag_id, sa.func.count())
            .select_from(
                tables.transaction_tags.join(
                    tables.tags, tables.tags.c.id == tables.transaction_tags.c.tag_id
                )
            )
            .where(tables.tags.c.household_id == household_id)
            .group_by(tables.transaction_tags.c.tag_id)
        )
        return {str(tag_id): int(counted) for tag_id, counted in found.all()}

    async def carriers_of(self, tag_id: str) -> int:
        """`TAG-R08`: how many transactions carry this tag."""
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(tables.transaction_tags)
            .where(tables.transaction_tags.c.tag_id == tag_id)
        )
        return int(found.scalar_one())

    async def transactions_carrying(self, tag_id: str) -> list[str]:
        """`TAG-R22`: the ids of the transactions that carry this tag, and none when nothing does.

        One read of the join by the tag, which is what `ix_transaction_tags_tag_id` serves. Nothing
        of another area is named: the rows a tag is carried by are this area's own, and the accounts
        area's list narrows itself by these ids rather than by the tag (`PLAN.md` section 3).
        """
        found = await self._connection.execute(
            sa.select(tables.transaction_tags.c.transaction_id).where(
                tables.transaction_tags.c.tag_id == tag_id
            )
        )
        return [str(transaction_id) for (transaction_id,) in found.all()]

    async def save_name(self, tag_id: str, name: str) -> None:
        """`TAG-R02`: the name, and nothing else about the tag."""
        await self._update(tag_id, name=name)

    async def save_color(self, tag_id: str, color: TagColor) -> None:
        """`TAG-R03`: the colour, and nothing else about the tag."""
        await self._update(tag_id, color=TagColor(color).value)

    async def remove_carriers(self, tag_id: str) -> int:
        """`TAG-R08`: every row that carries the tag, removed, and how many there were.

        The count is the statement's own row count, so the number the trail keeps is the number of
        rows this act really removed (`SPD-R25`) rather than a count taken a moment before it.
        """
        removed = await self._connection.execute(
            sa.delete(tables.transaction_tags).where(tables.transaction_tags.c.tag_id == tag_id)
        )
        return int(removed.rowcount or 0)

    async def remove(self, tag_id: str) -> None:
        """`TAG-R08`: the row itself, once nothing carries it."""
        await self._connection.execute(sa.delete(tables.tags).where(tables.tags.c.id == tag_id))

    async def _update(self, tag_id: str, **changes: object) -> None:
        """One tag's row, with the columns a use case decided have changed."""
        await self._connection.execute(
            sa.update(tables.tags).where(tables.tags.c.id == tag_id).values(**changes)
        )


def _tag(row: RowMapping) -> Tag:
    """A tag as the domain holds one, from the row the database keeps."""
    return Tag(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        name=str(row["name"]),
        category_id=None if row["category_id"] is None else str(row["category_id"]),
        color=TagColor(str(row["color"])),
        created_at=row["created_at"],
    )
