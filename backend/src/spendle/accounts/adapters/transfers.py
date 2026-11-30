"""A transfer's rows: the link between two transactions, and the pairs a member has answered about.

`ACC-R27`'s link is one table and three queries — written, found by its id and removed — and the
rule that makes it one-to-one is not here at all: it is the migration's deferred constraint trigger,
and the unique index over the pair. What this module does with them is translate the database's
refusal into the domain's (`TransactionAlreadyLinked`), so `ACC-S26` is answered with a code and a
sentence rather than a 500, whether the second writer overtook the read or not.

The write asks the constraint trigger to fire *inside* the savepoint. The trigger is deferred to the
commit — that is what lets `ACC-R29` move a link inside one transaction — so an insert that breaks
it would otherwise fail at the end of the block, past every place the application could catch it.
`SET CONSTRAINTS ... IMMEDIATE` inside the savepoint brings it forward, and the savepoint is what
makes the failure local: the surrounding transaction survives it, exactly as `ACC-R25`'s duplicate
does in `spendle.accounts.adapters.transactions`.

`ACC-R30`'s dismissal is the second table: one row per pair, written once and read as the set of
pairs the suggestion read leaves out. A dismissal is not a link and does not touch either row.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.domain.errors import TransactionAlreadyLinked
from spendle.accounts.domain.transfers import TransferDismissal, TransferLink


class SqlTransfers:
    """Transfer links and dismissed pairs, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, link: TransferLink) -> None:
        """`ACC-R27`: one link, or `TransactionAlreadyLinked` when the pair cannot have another.

        Both of the schema's rules answer here: the unique index over the pair refuses the same two
        rows written twice, and the deferred constraint trigger refuses a pair one of whose ends is
        in another link. The trigger is brought forward inside the savepoint, so both arrive as the
        same domain refusal and neither breaks the transaction around it.
        """
        try:
            async with self._connection.begin_nested():
                await self._connection.execute(
                    sa.text("SET CONSTRAINTS transfer_links_are_one_to_one IMMEDIATE")
                )
                await self._connection.execute(
                    sa.insert(tables.transfer_links).values(
                        id=link.id,
                        transaction_a_id=link.transaction_a_id,
                        transaction_b_id=link.transaction_b_id,
                        created_at=link.created_at,
                    )
                )
        except IntegrityError as refused:
            raise TransactionAlreadyLinked() from refused

    async def find(self, link_id: str, *, household_id: str) -> TransferLink | None:
        """`ACC-R12`: one link of this household, or nothing when nobody holds it.

        The household is read through the link's first end, because a link has no household of its
        own: `ACC-R27` makes it two transactions of one household, so the end that was written first
        is the one to ask.
        """
        found = await self._connection.execute(
            sa.select(tables.transfer_links)
            .join(
                tables.transactions,
                tables.transactions.c.id == tables.transfer_links.c.transaction_a_id,
            )
            .where(
                tables.transfer_links.c.id == link_id,
                tables.transactions.c.household_id == household_id,
            )
        )
        row = found.mappings().first()
        return None if row is None else _link(row)

    async def remove(self, link_id: str) -> None:
        """`ACC-R29`: the link's row. The two transactions are not touched, which is the point."""
        await self._connection.execute(
            sa.delete(tables.transfer_links).where(tables.transfer_links.c.id == link_id)
        )

    async def dismiss(self, dismissal: TransferDismissal) -> None:
        """`ACC-R30`: one member's answer about one pair, stored once however often it is given.

        `ON CONFLICT DO NOTHING` over the pair's unique index is what "once" means: a second
        dismissal of the same pair changes nothing, rather than failing or duplicating the answer.
        """
        pair = tables.transfer_dismissals
        await self._connection.execute(
            pg_insert(pair)
            .values(
                id=dismissal.id,
                transaction_a_id=dismissal.transaction_a_id,
                transaction_b_id=dismissal.transaction_b_id,
                dismissed_by_member_id=dismissal.dismissed_by_member_id,
                dismissed_at=dismissal.dismissed_at,
            )
            .on_conflict_do_nothing(
                index_elements=[
                    sa.func.least(pair.c.transaction_a_id, pair.c.transaction_b_id),
                    sa.func.greatest(pair.c.transaction_a_id, pair.c.transaction_b_id),
                ]
            )
        )

    async def dismissed_pairs(self, household_id: str) -> set[frozenset[str]]:
        """`ACC-R30`: the pairs this household has answered about, either way round.

        The household comes from the pair's first end, as `find` reads it: a dismissal is two
        transactions', and the household is theirs.
        """
        found = await self._connection.execute(
            sa.select(
                tables.transfer_dismissals.c.transaction_a_id,
                tables.transfer_dismissals.c.transaction_b_id,
            )
            .join(
                tables.transactions,
                tables.transactions.c.id == tables.transfer_dismissals.c.transaction_a_id,
            )
            .where(tables.transactions.c.household_id == household_id)
        )
        return {
            frozenset({str(row.transaction_a_id), str(row.transaction_b_id)}) for row in found.all()
        }


def _link(row: RowMapping) -> TransferLink:
    """A transfer link as the domain holds one, from the row the database keeps."""
    return TransferLink(
        id=str(row["id"]),
        transaction_a_id=str(row["transaction_a_id"]),
        transaction_b_id=str(row["transaction_b_id"]),
        created_at=row["created_at"],
    )
