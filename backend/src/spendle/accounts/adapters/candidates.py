"""The rows a rule's act reads and writes, crossed from the categories area: `CAT-R18`, `CAT-R23`.

Two areas meet here, and the port is the categories area's
(`spendle.categories.application.ports.RuleTransactions`): that area decides what a rule does, and
these are the accounts area's rows, so this area's adapter is what the composition root hands it —
over the caller's own connection, exactly as `SqlCategorisedRows` is handed over for the rows a
category's delete moves.

**Which accounts a member may read is this area's rule**, so the scoping is done here rather than by
a caller passing ids in: `ACC-R09` with `ACC-R11` is a shared account, a private account of the
member's own, and a private account somebody granted the member access to — no role is an exception,
not even an Owner's. `CAT-R23`'s "the transactions the acting member may see" is that, read once.

Nothing here decides whether a rule matches: what comes back is the rows, and the decision is
`spendle.categories.domain.applications`, which never learns the name of a table.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.domain.accounts import Visibility
from spendle.shared.domain.categorisation import CategorisableRow, CategorySource


class SqlRuleCandidates:
    """`CAT-R18`, `CAT-R23`: the transactions of the accounts a member may read, and their
    writes."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def rows_of_the_accounts_the_member_may_read(
        self, *, household_id: str, member_id: str
    ) -> list[CategorisableRow]:
        """`CAT-R23`: every live transaction of every account this member may read.

        A row whose delete is still in force is not among them: `ACC-R20` takes it out of every list
        and out of the balance, and an application of a rule is not the act that brings it back. A
        row that is an end of a transfer link is among them, because `ACC-R28` only takes a transfer
        out of the figures for income and spending — it is still a row a category may be set on, and
        nothing in `004` says an application should pass it over.
        """
        found = await self._connection.execute(
            self._rows()
            .where(*self._mine(household_id=household_id, member_id=member_id))
            .order_by(tables.transactions.c.posted_date, tables.transactions.c.created_at)
        )
        return [_candidate(row) for row in found.mappings()]

    async def accounts_the_member_may_read(self, *, household_id: str, member_id: str) -> int:
        """`CAT-R23`: how many accounts the scope is, which is the figure a report names."""
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(tables.accounts)
            .where(*self._may_read(household_id=household_id, member_id=member_id))
        )
        return int(found.scalar_one())

    async def read_one(
        self, transaction_id: str, *, household_id: str, member_id: str
    ) -> CategorisableRow | None:
        """`CAT-R18`: one transaction this member may read, or nothing.

        Nothing is the answer for a row that is not there, for another household's row, and for a
        row of a private account the member may not read — one answer for all three, because a
        difference between them would tell a member that a row they may not see exists (`ACC-R11`).
        """
        found = await self._connection.execute(
            self._rows()
            .where(
                tables.transactions.c.id == transaction_id,
                *self._mine(household_id=household_id, member_id=member_id),
            )
            .limit(1)
        )
        row = found.mappings().first()
        return None if row is None else _candidate(row)

    async def set_category(
        self, transaction_id: str, *, category_id: str | None, source: CategorySource | None
    ) -> None:
        """`CAT-R20`, `CAT-R21`: the category, and how it came to be set (`CAT-R36`).

        One statement, and the two columns move together: a category with no source would be a row
        the schema refuses (`0012`), and a source with no category is not a state `CAT-R36` names.
        """
        await self._connection.execute(
            sa.update(tables.transactions)
            .where(tables.transactions.c.id == transaction_id)
            .values(
                category_id=category_id,
                category_source=None if source is None else source.value,
            )
        )

    def _rows(self) -> sa.Select[tuple[object, ...]]:
        """The columns an application reads, from this area's own tables.

        The split parts are counted rather than joined, because a count is all `CAT-R22` needs: a
        row with any parts carries no category of its own and may be given none (`ACC-R31`,
        `ACC-R33`).
        """
        parts = tables.transaction_splits
        counted = (
            sa.select(sa.func.count())
            .select_from(parts)
            .where(parts.c.transaction_id == tables.transactions.c.id)
            .scalar_subquery()
        )
        return sa.select(
            tables.transactions.c.id,
            tables.transactions.c.account_id,
            tables.transactions.c.description,
            tables.transactions.c.amount_minor,
            tables.transactions.c.payee,
            tables.transactions.c.category_id,
            tables.transactions.c.category_source,
            counted.label("split_part_count"),
        ).where(tables.transactions.c.deleted_at.is_(None))

    def _mine(self, *, household_id: str, member_id: str) -> tuple[sa.ColumnElement[bool], ...]:
        """The two conditions every read here shares: the household, and the member's scope."""
        return (
            tables.transactions.c.household_id == household_id,
            tables.transactions.c.account_id.in_(
                sa.select(tables.accounts.c.id).where(
                    *self._may_read(household_id=household_id, member_id=member_id)
                )
            ),
        )

    def _may_read(self, *, household_id: str, member_id: str) -> tuple[sa.ColumnElement[bool], ...]:
        """`ACC-R09`, `ACC-R11`: the accounts of this household this member may read.

        An Owner is not an exception (`ACC-R11`): a private account that is not theirs and that they
        were not granted is not here, so an application of a rule counts and changes nothing of it
        (`CAT-R23`), and the report says nothing about it either (`SPD-R12`).
        """
        grants = tables.account_grants
        return (
            tables.accounts.c.household_id == household_id,
            sa.or_(
                tables.accounts.c.visibility == Visibility.SHARED.value,
                tables.accounts.c.owner_member_id == member_id,
                sa.exists(
                    sa.select(grants.c.account_id).where(
                        grants.c.account_id == tables.accounts.c.id,
                        grants.c.member_id == member_id,
                    )
                ),
            ),
        )


def _candidate(row: RowMapping) -> CategorisableRow:
    """One transaction as the port hands it over, from the row the database keeps (`CAT-R36`)."""
    return CategorisableRow(
        transaction_id=str(row["id"]),
        account_id=str(row["account_id"]),
        description=str(row["description"]),
        amount_minor=int(row["amount_minor"]),
        payee=None if row["payee"] is None else str(row["payee"]),
        category_id=None if row["category_id"] is None else str(row["category_id"]),
        category_source=(
            None if row["category_source"] is None else CategorySource(str(row["category_source"]))
        ),
        split_part_count=int(row["split_part_count"] or 0),
    )
