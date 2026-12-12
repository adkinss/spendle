"""The tags a category's acts meet, and the tag the queue's press adds, crossed from the categories
area: `TAG-R18` to `TAG-R20`, and `TAG-R23`.

The categories area declares `spendle.categories.application.ports.TiedTags` and
`spendle.categories.application.ports.ChosenRowsTags`, and the tags are this area's rows, so this
is the one implementation the composition root hands it, over the caller's own connection, so a move
and the delete that needed it commit together (`SPD-R26`) — exactly as
`spendle.tags.adapters.on_transactions` is handed to the accounts area for the tags on a
transaction.

**Every rule here is this area's own.** Which of a row's tags is tied to another category
(`TAG-R19`) is `spendle.tags.domain.tags.is_tied_elsewhere`, applied below over the scopes the store
read; which tags a category it is left with does not tie (`TAG-R20`) is
`what_the_category_leaves_out`, reached through `SqlTransactionTags`, because that is the same
question the accounts area's edit asks when a category changes. Nothing here decides anything
itself, and the categories area neither reads nor repeats any of it.

**`TAG-R18` is a move, and it is the store's.** The tags tied to the category are tied to the
delete's target afterwards, or made global when the target is uncategorized, which is a value the
member chose rather than a decision a rule makes — so there is no rule to keep in the domain and
this module only says what the move is for.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.shared.domain.errors import SpendleError
from spendle.shared.domain.tagging import CarriedTag, RefusedTag
from spendle.tags.adapters.on_transactions import SqlTransactionTags
from spendle.tags.adapters.tags import SqlTags
from spendle.tags.domain.tags import is_tied_elsewhere


class SqlTiedTags:
    """`TAG-R18` to `TAG-R20`: the tags a category's acts meet, over the caller's own connection."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._tags = SqlTags(connection)
        # `TAG-R20`: the removal a restored category makes is the removal a changed category makes,
        # so the act that already reads it (`spendle.tags.adapters.on_transactions`) is what answers
        # it here rather than a second copy of the same rule and the same three statements.
        self._on_transactions = SqlTransactionTags(connection)

    async def move_tags(self, category_id: str, *, to: str | None) -> int:
        """`TAG-R18`: every tag tied to this category, tied to the delete's target instead."""
        return await self._tags.move_tied_tags(category_id, to=to)

    async def carrying_a_tag_of_another_category(
        self, *, transaction_ids: Sequence[str], category_id: str
    ) -> set[str]:
        """`TAG-R19`: which of these rows carry a tag tied to a category other than this one.

        One read of the tags on the rows, and the rule applied to each tag's scope: a row is in the
        answer as soon as one of its tags is tied elsewhere, which is what `CAT-R22`'s third reason
        is read from. A row carrying no tag, and a row carrying only global ones, are not in it.
        """
        scopes = await self._tags.scopes_of_the_tags_on(transaction_ids)
        return {
            transaction_id
            for transaction_id, scope in scopes
            if is_tied_elsewhere(scope, category_id=category_id)
        }

    async def remove_out_of_scope(
        self, *, transaction_id: str, category_id: str | None
    ) -> list[CarriedTag]:
        """`TAG-R20`: the tags this category does not tie, taken off, and which went."""
        return await self._on_transactions.remove_out_of_scope(
            transaction_id=transaction_id, category_id=category_id
        )


class SqlChosenRowsTags:
    """`TAG-R23`: one tag the queue's press puts on one chosen row, over the caller's connection.

    A second class rather than a second method on `SqlTiedTags`, because the two ports answer
    different questions: that one is the tags a *category's* acts meet (`TAG-R18` to `TAG-R20`) and
    this one is a tag a member put on a row from the queue. Both are this area's rows over the
    caller's own transaction, which is why both are here.

    **The write is `spendle.tags.adapters.on_transactions`' own**, so the three rules a tag add is
    held to (`TAG-R09`'s limit, `TAG-R11`'s scope and `TAG-R12`'s once) are applied once in this
    application and not a second time for the queue. What this class adds is the **answer** rather
    than an exception: the categories area owns no error of this area's, so a refusal crosses its
    port as `spendle.shared.domain.tagging.RefusedTag` and the act that met it raises its own
    (`CAT-R40`'s refused row).
    """

    def __init__(self, connection: AsyncConnection) -> None:
        self._on_transactions = SqlTransactionTags(connection)

    async def add(
        self,
        *,
        transaction_id: str,
        tag_id: str,
        household_id: str,
        category_id: str | None,
        at: datetime,
    ) -> CarriedTag | RefusedTag:
        """`TAG-R09` to `TAG-R12`: one tag on this chosen row, or the refusal that says why not.

        `category_id` is the category the press leaves the row with rather than the one it stores:
        the press sets the category in the same act, so the scope a tag is read against is the scope
        the row will be counted in (`TAG-R11`, `TAG-R15`).
        """
        try:
            return await self._on_transactions.add(
                transaction_id=transaction_id,
                tag_id=tag_id,
                household_id=household_id,
                category_id=category_id,
                at=at,
            )
        except SpendleError as no:
            return RefusedTag(code=no.code, message=no.message)
