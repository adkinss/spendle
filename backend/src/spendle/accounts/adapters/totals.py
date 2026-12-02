"""The month's rows a figure is made of, crossed from the categories area: `CAT-R29`, `CAT-R30`.

The categories area declares the port
(`spendle.categories.application.ports.CountedTransactions`) and does the arithmetic
(`spendle.categories.domain.totals`); these are the accounts area's rows, so this area's adapter is
what the composition root hands it — over the caller's own connection, exactly as
`SqlWaitingTransactions` is handed over for the queue's own read.

**Two of this area's rules are read here, and each is read once.** *Which rows count at all* is
`ACC-R20`, `ACC-R23` and `ACC-R28`, and it is not written a second time in SQL: the month's rows
are read through this area's own repository as its own `Transaction` records and filtered by
`spendle.accounts.domain.reporting.counted_in_figures`, which is the same reading the accounts
area's own month figures are made of. Two readings of "which rows a figure is made of" would be two
chances to disagree, and a figure that disagreed with the list it sits beside is what `SPD-R36`
exists to prevent. *Which accounts a member may read* is `ACC-R09` and `ACC-R11`, and it comes from
`spendle.accounts.adapters.scope` for the same reason: one reading of who may see what.

**The part of the scope a figure cannot be made of** is a question this area's own two tables
answer: an account the member may read that is linked to a connection (`ACC-R01` is what says a bank
reports it) and holds no live transaction. A sync that has never reported leaves nothing to read for
such an account, so its month is unknown rather than empty, and it is named rather than shown as
nought (`SPD-R25`). A hand-made account is never one of these: what a member entered is all of it,
and a linked account holding rows is not one of them either, however its month turned out.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.adapters.scope import the_accounts_a_member_may_read
from spendle.accounts.adapters.transactions import SqlTransactions
from spendle.accounts.domain.reporting import counted_in_figures
from spendle.accounts.domain.transactions import Transaction
from spendle.shared.domain.categorisation import CountedPart, CountedTransaction
from spendle.shared.domain.timezone import YearMonth


class SqlCountedTransactions:
    """`CAT-R29`, `CAT-R30`, `CAT-R32`: the rows a month's figures are made of, and their gaps."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection
        self._transactions = SqlTransactions(connection)

    async def counted_in_the_month(
        self, *, household_id: str, member_id: str, month: YearMonth
    ) -> list[CountedTransaction]:
        """`CAT-R29`, `CAT-R30`: the month's rows a figure is made of, with their parts.

        The rows are this area's own records, read by this area's own repository, and the ones that
        count are chosen by this area's own rule (`ACC-R20`, `ACC-R23`, `ACC-R28`) rather than by a
        second clause in SQL. A member who may read no account is answered with nothing to read:
        there is no row a figure could be made of, and no query is made at all (`ACC-R11`).
        """
        account_ids = await self._readable_account_ids(
            household_id=household_id, member_id=member_id
        )
        if not account_ids:
            return []
        rows = await self._transactions.all_in_month(
            household_id=household_id, account_ids=account_ids, month=month
        )
        counted = [row for row in rows if counted_in_figures(row)]
        parts = await self._parts_of([row.id for row in counted])
        return [_counted(row, parts.get(row.id, ())) for row in counted]

    async def accounts_without_rows(self, *, household_id: str, member_id: str) -> list[str]:
        """`CAT-R32`: the linked accounts this member may read that hold no live transaction.

        Named in the household's own order — the generated name key and then the id, as this area
        reads every set of its accounts — so a figure read twice names the same parts in the same
        order. The scope's conditions are the shared ones (`ACC-R11`), so an account this member may
        not read cannot appear here: saying so would say that a private account exists.
        """
        holds_a_row = sa.exists(
            sa.select(tables.transactions.c.id).where(
                tables.transactions.c.account_id == tables.accounts.c.id,
                tables.transactions.c.deleted_at.is_(None),
            )
        )
        found = await self._connection.execute(
            sa.select(tables.accounts.c.name)
            .where(
                *the_accounts_a_member_may_read(household_id=household_id, member_id=member_id),
                tables.accounts.c.connection_id.is_not(None),
                ~holds_a_row,
            )
            .order_by(tables.accounts.c.name_key, tables.accounts.c.id)
        )
        return [str(row["name"]) for row in found.mappings()]

    async def _readable_account_ids(self, *, household_id: str, member_id: str) -> list[str]:
        """`ACC-R09`, `ACC-R11`: the accounts this member may read, as ids rows are read over."""
        found = await self._connection.execute(
            sa.select(tables.accounts.c.id).where(
                *the_accounts_a_member_may_read(household_id=household_id, member_id=member_id)
            )
        )
        return [str(one) for one in found.scalars()]

    async def _parts_of(self, transaction_ids: Sequence[str]) -> dict[str, tuple[CountedPart, ...]]:
        """The parts of these transactions, keyed by the transaction each belongs to.

        One read for the month's rows rather than one per row: a month of twenty thousand
        transactions stays one query (`SPD-R33`). The parts of a row are a sum's terms, so their
        order is nothing — they are added per category as integers (`SPD-R01`).
        """
        if not transaction_ids:
            return {}
        found = await self._connection.execute(
            sa.select(
                tables.transaction_splits.c.transaction_id,
                tables.transaction_splits.c.category_id,
                tables.transaction_splits.c.amount_minor,
            ).where(tables.transaction_splits.c.transaction_id.in_(transaction_ids))
        )
        held: dict[str, list[CountedPart]] = {}
        for row in found.mappings():
            held.setdefault(str(row["transaction_id"]), []).append(
                CountedPart(
                    category_id=str(row["category_id"]),
                    amount_minor=int(row["amount_minor"]),
                )
            )
        return {one: tuple(parts) for one, parts in held.items()}


def _counted(row: Transaction, parts: tuple[CountedPart, ...]) -> CountedTransaction:
    """One row as the port hands it over: the category it carries, its amount, and its parts."""
    return CountedTransaction(
        category_id=row.category_id,
        amount_minor=row.amount.minor_units,
        parts=parts,
    )
