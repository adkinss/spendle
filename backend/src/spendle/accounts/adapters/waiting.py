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

**Since D39 the read is two reads, and they share one clause.** The count over the whole scope
(`CAT-R26`) and the page of a narrowing (`CAT-R38`, `CAT-R39`) apply the same `_waiting` conditions
— once with the narrowing and once without — so what a member is told waits and what they can page
through cannot disagree; and the text narrowing is the one search the transaction list already uses
(`spendle.accounts.adapters.searching`), because a member's words in a search box mean one thing.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.adapters.scope import the_accounts_a_member_may_read
from spendle.accounts.adapters.searching import mentions
from spendle.shared.domain.categorisation import (
    CategorySource,
    WaitingNarrowing,
    WaitingTransaction,
)
from spendle.shared.domain.pagination import Page


class SqlWaitingTransactions:
    """`CAT-R24` to `CAT-R26`: the rows the queue holds, counted and read a page at a time."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def count_in_scope(self, *, household_id: str, member_id: str) -> int:
        """`CAT-R26`: how many waiting transactions this member's accounts hold.

        No narrowing is applied, and that is the rule rather than an omission: `CAT-R26`'s count is
        the scope's, so a figure that moved when a member narrowed the queue would be about what
        they are looking at rather than about the work that is left (`CAT-R38`).
        """
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(self._joined())
            .where(
                *self._waiting(),
                *self._in_scope(household_id=household_id, member_id=member_id),
            )
        )
        return int(found.scalar_one())

    async def a_page_of_waiting(
        self,
        *,
        household_id: str,
        member_id: str,
        narrowing: WaitingNarrowing,
        limit: int,
        offset: int,
    ) -> Page[WaitingTransaction]:
        """`CAT-R38`, `CAT-R39`: one page of the rows a narrowing holds, and the total it holds.

        The total is counted rather than derived from the rows in hand, because it is what tells a
        client how many pages there are (`CAT-R38`), and both it and the page apply the same
        conditions: what a member is told matches and what they can page through are one answer.

        The order is `CAT-R24`'s own and does not move with the window — newest posted first, ties
        by when each row was made and then by its id — so a queue read twice is the same list, which
        is what makes paging never repeat a row nor skip one.
        """
        conditions = [
            *self._waiting(),
            *self._in_scope(household_id=household_id, member_id=member_id),
            *self._narrowed(narrowing),
        ]
        counted = await self._connection.execute(
            sa.select(sa.func.count()).select_from(self._joined()).where(*conditions)
        )
        found = await self._connection.execute(
            self._rows().where(*conditions).order_by(*self._order()).limit(limit).offset(offset)
        )
        rows = [_waiting(row) for row in found.mappings()]
        return Page(items=tuple(rows), total=int(counted.scalar_one()), limit=limit, offset=offset)

    def _joined(self) -> sa.Join:
        """The two tables a queue row is drawn from: the transaction, and the account it sits in.

        The account is joined rather than looked up per row, because a member reads its name in the
        queue's own column and the scope's conditions are the account table's (`ACC-R11`).
        """
        return tables.transactions.join(
            tables.accounts, tables.accounts.c.id == tables.transactions.c.account_id
        )

    def _rows(self) -> sa.Select[tuple[object, ...]]:
        """The columns a queue row is drawn from, from this area's own two tables."""
        return sa.select(
            tables.transactions.c.id,
            tables.transactions.c.posted_date,
            tables.transactions.c.description,
            tables.transactions.c.account_id,
            tables.accounts.c.name.label("account_name"),
            tables.transactions.c.amount_minor,
            tables.transactions.c.origin,
        ).select_from(self._joined())

    def _waiting(self) -> list[sa.ColumnElement[bool]]:
        """`CAT-R24`: the conditions that make a row one the queue holds.

        The schema holds no category and no source together, so the source excluded here is exactly
        `REVIEWED`; and a split row is excluded because its parts are its categorisation (`ACC-R31`,
        `ACC-R33`).
        """
        parts = tables.transaction_splits
        carries_parts = sa.exists(
            sa.select(parts.c.transaction_id).where(
                parts.c.transaction_id == tables.transactions.c.id
            )
        )
        return [
            tables.transactions.c.deleted_at.is_(None),
            tables.transactions.c.category_id.is_(None),
            sa.or_(
                tables.transactions.c.category_source.is_(None),
                tables.transactions.c.category_source != CategorySource.REVIEWED.value,
            ),
            ~carries_parts,
        ]

    def _in_scope(self, *, household_id: str, member_id: str) -> Sequence[sa.ColumnElement[bool]]:
        """`CAT-R24` with `ACC-R11`: the accounts this member may read, as every read does."""
        return the_accounts_a_member_may_read(household_id=household_id, member_id=member_id)

    def _narrowed(self, narrowing: WaitingNarrowing) -> list[sa.ColumnElement[bool]]:
        """`CAT-R39`: the five narrowings, each a condition rather than a check afterwards.

        An account the member may not read narrows to no row rather than being refused, because the
        scope's own conditions are already the outer condition and `CAT-R39` answers a narrowing
        that holds nothing with a list of no rows.
        """
        conditions: list[sa.ColumnElement[bool]] = []
        if narrowing.text is not None:
            conditions.append(mentions(narrowing.text))
        if narrowing.account_id is not None:
            conditions.append(tables.transactions.c.account_id == narrowing.account_id)
        if narrowing.origin is not None:
            conditions.append(tables.transactions.c.origin == narrowing.origin)
        if narrowing.from_date is not None:
            conditions.append(tables.transactions.c.posted_date >= narrowing.from_date)
        if narrowing.to_date is not None:
            conditions.append(tables.transactions.c.posted_date <= narrowing.to_date)
        if narrowing.amount_from is not None:
            conditions.append(
                tables.transactions.c.amount_minor >= narrowing.amount_from.minor_units
            )
        if narrowing.amount_to is not None:
            conditions.append(tables.transactions.c.amount_minor <= narrowing.amount_to.minor_units)
        return conditions

    def _order(self) -> list[sa.ColumnElement[object]]:
        """`CAT-R24`: newest posted first, ties by when it was made and then by its id."""
        return [
            tables.transactions.c.posted_date.desc(),
            tables.transactions.c.created_at.desc(),
            tables.transactions.c.id.desc(),
        ]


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
