"""The tags one transaction carries, and the acts on them: `TAG-R09` to `TAG-R17`.

Two areas ask about a tag *on a transaction* — the accounts area when a member reads a row, adds a
tag to it or takes one off, and when the row's own category changes — and each declares the port in
its own `application/ports.py`. This is the one implementation the composition root hands them, over
the caller's own connection, so a tag and the act that put it there commit together (`SPD-R26`),
exactly as `spendle.categories.adapters.choosing.SqlRuleCategories` is handed to the accounts area
for the category a rule gives a row.

**The rules here are this area's own, applied by this area's own domain.** Which tags are in scope
for a row (`TAG-R11`), that a row carries at most twenty of them (`TAG-R09`), and which of them a
category it is left with does not tie (`TAG-R15`, `TAG-R16`) are
`spendle.tags.domain.tags.in_scope_for`, `check_room_for_another_tag` and
`what_the_category_leaves_out` — this module decides nothing itself, and the accounts area neither
reads nor repeats any of it. The refusals are this area's own too
(`spendle.tags.domain.errors`), and the API layer's one translation of a `SpendleError` is what
turns each into a status (`SPD-R27`).

What crosses the port is `spendle.shared.domain.tagging.CarriedTag`: an id, a name and a colour, and
never the scope the rules turn on.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.shared.domain.tagging import CarriedTag
from spendle.tags.adapters.tags import SqlTags
from spendle.tags.domain.errors import TagNotInScope, UnknownTag
from spendle.tags.domain.tags import (
    Tag,
    as_carried,
    check_room_for_another_tag,
    in_scope_for,
    what_the_category_leaves_out,
)


class SqlTransactionTags:
    """`TAG-R09` to `TAG-R17`: the tags of one transaction, over the caller's own connection."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._tags = SqlTags(connection)

    async def carried_by(self, transaction_id: str) -> list[CarriedTag]:
        """`TAG-R09`, `TAG-R17`: the tags this row carries, in the order they were added."""
        return [as_carried(one) for one in await self._tags.carried_tags(transaction_id)]

    async def carrying(self, tag_id: str) -> list[str]:
        """`TAG-R22`: the ids of the transactions that carry this tag, and none when nothing does.

        The read behind the list's tag filter: a tag is this area's row, so the accounts area's
        list cannot be narrowed by it in one query and is narrowed by these ids instead
        (`PLAN.md` section 3).
        """
        return await self._tags.transactions_carrying(tag_id)

    async def offered_to(
        self, *, household_id: str, category_id: str | None, carried: Sequence[str]
    ) -> list[CarriedTag]:
        """`TAG-R13`: the tags in scope for this row that it does not already carry, by name.

        The household's own set is read in one query and filtered by the rule, so the picker is one
        read however many tags the household holds — and a set of two hundred is small enough to
        read whole, which is `TAG-R05`'s own limit.
        """
        held = await self._tags.all_of_household(household_id)
        already = set(carried)
        return [
            as_carried(one)
            for one in held
            if one.id not in already and in_scope_for(one.category_id, category_id=category_id)
        ]

    async def coming_off(self, *, transaction_id: str, category_id: str | None) -> list[CarriedTag]:
        """`TAG-R15`: the tags this row would lose if this were its category, and nothing written.

        The read a member answers a confirmation from (`TAG-S19`): it names the tags the act would
        take off, and it changes nothing — so what it answers is what the act will do, not a
        prediction of it.
        """
        held = await self._tags.carried_tags(transaction_id)
        return [
            as_carried(one) for one in what_the_category_leaves_out(held, category_id=category_id)
        ]

    async def add(
        self,
        *,
        transaction_id: str,
        tag_id: str,
        household_id: str,
        category_id: str | None,
        at: datetime,
    ) -> CarriedTag:
        """`TAG-R09`, `TAG-R11`, `TAG-R12`: one tag on this row, and the three refusals.

        The tag is looked up in the viewer's own household, so an id from another household names
        nothing at all (`SPD-R11`). A tag the row already carries is not written a second time: the
        answer is the tag, and the row carries it once (`TAG-R12`).
        """
        tag = await self._of_the_household(tag_id, household_id=household_id)
        if not in_scope_for(tag.category_id, category_id=category_id):
            raise TagNotInScope(tag.name)
        carried = await self._tags.carried_tags(transaction_id)
        check_room_for_another_tag(len(carried))
        if all(one.id != tag.id for one in carried):
            await self._tags.add_a_carrier(transaction_id=transaction_id, tag_id=tag.id, at=at)
        return as_carried(tag)

    async def remove(
        self, *, transaction_id: str, tag_id: str, household_id: str
    ) -> CarriedTag | None:
        """`TAG-R10`, `TAG-R11`: one tag off this row, or nothing when it did not carry it.

        Nothing is the answer for a tag the row does not carry, which is the state the request asked
        for: a member who presses (x) twice is not refused the second time, and a caller records an
        act only when one happened.
        """
        tag = await self._of_the_household(tag_id, household_id=household_id)
        went = await self._tags.remove_a_carrier(transaction_id=transaction_id, tag_id=tag.id)
        return as_carried(tag) if went else None

    async def remove_out_of_scope(
        self, *, transaction_id: str, category_id: str | None
    ) -> list[CarriedTag]:
        """`TAG-R15`, `TAG-R16`: the tags this category does not tie, taken off, and which went.

        One act's own removal, inside the act that changed the category: the list is read and the
        rows are removed in this transaction, so what the trail records is what really went. Slice
        16.6's undo of an application of a rule asks the same question through
        `spendle.tags.adapters.on_categories.SqlTiedTags`, because restoring a category and changing
        one leave a row the same way (`TAG-R20`).
        """
        going = await self.coming_off(transaction_id=transaction_id, category_id=category_id)
        if going:
            await self._tags.remove_carriers_of_a_row(
                transaction_id=transaction_id, tag_ids=[one.id for one in going]
            )
        return going

    async def _of_the_household(self, tag_id: str, *, household_id: str) -> Tag:
        """`TAG-R06`, `TAG-R17`: one tag of the viewer's household, or the refusal absence gets."""
        found = await self._tags.find_by_id(tag_id, household_id=household_id)
        if found is None:
            raise UnknownTag()
        return found
