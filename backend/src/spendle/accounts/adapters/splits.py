"""A split's rows: the parts of a transaction, as the schema holds them (`ACC-R31` to `ACC-R34`).

`ACC-R31`'s parts are rows of their own, and the rules about them are not here. The count, the
sum and `ACC-R33`'s exclusivity are the migration's deferred constraint trigger, and the
application's own checks run before any write; what this module does with the schema is
translate its refusal into the domain's, so a write that overtook the application's check is
answered with a code rather than with a 500 (`SPD-R27`).

`replace` is the one write of a whole split: `ACC-R31` makes the parts of a transaction the
whole set of them, so a change is the standing parts gone and the new ones written in one
commit — which is what the trigger being deferred is for, and what makes the translation worth
having. The trigger is asked for *inside* the savepoint, once every part is in place (`SET
CONSTRAINTS ... IMMEDIATE`), exactly as the transfer link's one-to-one rule is answered in
`spendle.accounts.adapters.transfers`: a check deferred to the commit would otherwise fail
past every place the application could catch it, and one asked for too early would see the
first part of a split rather than the set of them.

The transaction's own row is not written here. `ACC-R33`'s clearing of a category is the
application's act (`spendle.accounts.application.splits`), which does it before it calls this,
and it is what keeps the two states the trigger refuses from ever meeting in the application's
writes.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.domain.errors import TransactionIsBothCategorisedAndSplit
from spendle.accounts.domain.splits import SplitPart, the_refusal_for
from spendle.accounts.domain.transactions import Transaction
from spendle.shared.domain.money import Money

#: `ACC-R31`: the trigger the deferred count and sum belong to, which `replace` brings forward.
SPLITS_TRIGGER = "transaction_splits_match_their_transaction"


class SqlSplits:
    """The parts of a transaction, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def all_for(self, transaction_id: str) -> list[SplitPart]:
        """`ACC-R31`: one transaction's parts, in the one order the schema can give them.

        A part carries neither a creation time nor a position — the schema gives it neither,
        because the order of the parts of a split is not a fact the spec asks for — so the
        read orders them by amount and then by id, which is an order two reads of the same
        rows agree on.
        """
        found = await self._connection.execute(
            sa.select(tables.transaction_splits)
            .where(tables.transaction_splits.c.transaction_id == transaction_id)
            .order_by(
                tables.transaction_splits.c.amount_minor,
                tables.transaction_splits.c.id,
            )
        )
        return [_split(row) for row in found.mappings()]

    async def all_for_many(
        self, transaction_ids: Sequence[str]
    ) -> dict[str, tuple[SplitPart, ...]]:
        """`ACC-R31`, `INS-R17`: the parts of these transactions, in one read, grouped by row.

        Ordered by the transaction, then the amount and then the id, so each row's own parts
        come out in `all_for`'s order and two reads of one set agree (`SPD-R36`). No ids means
        no query: an empty set of rows has no parts, and asking the database for nothing is a
        round trip that cannot change the answer.
        """
        if not transaction_ids:
            return {}
        found = await self._connection.execute(
            sa.select(tables.transaction_splits)
            .where(tables.transaction_splits.c.transaction_id.in_(list(transaction_ids)))
            .order_by(
                tables.transaction_splits.c.transaction_id,
                tables.transaction_splits.c.amount_minor,
                tables.transaction_splits.c.id,
            )
        )
        grouped: dict[str, list[SplitPart]] = {}
        for row in found.mappings():
            one = _split(row)
            grouped.setdefault(one.transaction_id, []).append(one)
        return {transaction_id: tuple(parts) for transaction_id, parts in grouped.items()}

    async def replace(self, *, whole: Transaction, parts: Sequence[SplitPart]) -> None:
        """`ACC-R31`, `ACC-R32`: these parts stand and no others, or nothing at all changes.

        The whole is the row the parts belong to, and it is here for the refusal rather than
        for a write: what the trigger refused is read back against it, so the answer is the
        rule's own code.
        """
        try:
            async with self._connection.begin_nested():
                await self._connection.execute(
                    sa.delete(tables.transaction_splits).where(
                        tables.transaction_splits.c.transaction_id == whole.id
                    )
                )
                for part in parts:
                    await self._connection.execute(
                        sa.insert(tables.transaction_splits).values(
                            id=part.id,
                            transaction_id=part.transaction_id,
                            category_id=part.category_id,
                            amount_minor=part.amount.minor_units,
                        )
                    )
                # Every write above is in place, so the deferred checks are asked for now: each one
                # reads the whole set rather than the row that happened to arrive first, and a
                # refusal lands inside this savepoint where it can be translated.
                await self._connection.execute(
                    sa.text(f"SET CONSTRAINTS {SPLITS_TRIGGER} IMMEDIATE")
                )
        except IntegrityError as refused:
            # The schema's refusal, read back as the rule it broke (`SPD-R27`). The fallback is the
            # row's own category, which is the one state the parts in hand cannot describe.
            raise (
                the_refusal_for(whole=whole, parts=parts) or TransactionIsBothCategorisedAndSplit()
            ) from refused

    async def remove_all(self, transaction_id: str) -> int:
        """`ACC-R33` with `SPD-R28`: every part of a row, and how many there were.

        The count is what the caller wants: giving up a split is an act, and a row that held
        no parts is a row an act found nothing to do to, which is not the same as one whose
        parts went.
        """
        removed = await self._connection.execute(
            sa.delete(tables.transaction_splits).where(
                tables.transaction_splits.c.transaction_id == transaction_id
            )
        )
        return int(removed.rowcount or 0)


def _split(row: RowMapping) -> SplitPart:
    """One part as the domain holds one, from the row the database keeps."""
    return SplitPart(
        id=str(row["id"]),
        transaction_id=str(row["transaction_id"]),
        category_id=str(row["category_id"]),
        amount=Money.from_minor(int(row["amount_minor"])),
    )
