"""The transactions the review queue holds, crossed from the categories area: `CAT-R24`, `CAT-R26`.

The categories area declares the port
(`spendle.categories.application.ports.WaitingTransactions`) and says what a queue is
(`spendle.categories.domain.queue`); these are the accounts area's rows, so this area's adapter is
what the composition root hands it — over the caller's own connection, exactly as
`SqlRuleCandidates` is handed over for the rows an application of a rule runs over.

**What "waiting" is, here, is one absence with one fact.** A row waits when it carries no category
(`CAT-R24`) and no mark saying a member left it uncategorized on purpose (`CAT-R27`, `CAT-R36`); and
a row the schema holds with no category carries no source either, so the source excluded here is
`REVIEWED`, which is the value that act writes. A row that carries parts is not waiting: `ACC-R31`
and `ACC-R33` mean its whole carries no category and takes none, so its parts are its categorisation
(`CAT-R29`), and counting it would keep `CAT-R26`'s count from ever reaching zero.

**Which accounts a member may read is this area's own rule** (`ACC-R09`, `ACC-R11`), shared with the
rows an application of a rule is selected by through `spendle.accounts.adapters.scope` — one place
that reads who may see what, rather than two that could disagree.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.adapters.scope import the_accounts_a_member_may_read
from spendle.shared.domain.categorisation import CategorySource, WaitingTransaction


class SqlWaitingTransactions:
    """`CAT-R24`: the rows the review queue holds, in the order the queue reads them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def waiting_in_the_scope_of(
        self, *, household_id: str, member_id: str
    ) -> list[WaitingTransaction]:
        """`CAT-R24`, `CAT-R26`: every waiting transaction of every account this member may read.

        Newest first, because that is the order the queue is read in. Two rows sharing a day are
        ordered by when each was made and then by their ids, so a queue read twice is the same list
        even when a sync stored several rows at one instant — which is what it does.
        """
        found = await self._connection.execute(
            self._rows()
            .where(*the_accounts_a_member_may_read(household_id=household_id, member_id=member_id))
            .order_by(
                tables.transactions.c.posted_date.desc(),
                tables.transactions.c.created_at.desc(),
                tables.transactions.c.id.desc(),
            )
        )
        return [_waiting(row) for row in found.mappings()]

    def _rows(self) -> sa.Select[tuple[object, ...]]:
        """The columns a queue row is drawn from, from this area's own two tables.

        The account is joined rather than looked up per row, because a member reads its name in the
        queue's own column and the scope's conditions are the account table's (`ACC-R11`).
        """
        parts = tables.transaction_splits
        carries_parts = sa.exists(
            sa.select(parts.c.transaction_id).where(
                parts.c.transaction_id == tables.transactions.c.id
            )
        )
        return (
            sa.select(
                tables.transactions.c.id,
                tables.transactions.c.posted_date,
                tables.transactions.c.description,
                tables.transactions.c.account_id,
                tables.accounts.c.name.label("account_name"),
                tables.transactions.c.amount_minor,
                tables.transactions.c.origin,
            )
            .select_from(
                tables.transactions.join(
                    tables.accounts, tables.accounts.c.id == tables.transactions.c.account_id
                )
            )
            .where(
                tables.transactions.c.deleted_at.is_(None),
                tables.transactions.c.category_id.is_(None),
                sa.or_(
                    tables.transactions.c.category_source.is_(None),
                    tables.transactions.c.category_source != CategorySource.REVIEWED.value,
                ),
                ~carries_parts,
            )
        )


def _waiting(row: RowMapping) -> WaitingTransaction:
    """One transaction as the queue reads it, which is the record the port hands the act."""
    return WaitingTransaction(
        transaction_id=str(row["id"]),
        posted_date=row["posted_date"],
        description=str(row["description"]),
        account_id=str(row["account_id"]),
        account_name=str(row["account_name"]),
        amount_minor=int(row["amount_minor"]),
        origin=str(row["origin"]),
    )
