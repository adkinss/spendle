"""A transaction's rows, read as the domain's own record (`ACC-R15`, `ACC-R18`, `ACC-R20`).

The two reads here are the reading half of a transaction, which is what slice 2.3 needs: the
amounts a balance is computed from (`ACC-R15`) and the rows one account's list holds (`ACC-R35`).
What a row is *made* of — `ACC-R19`'s rules, the edit rules of `ACC-R21`, the delete of `ACC-R20` —
arrives with the slices that write one.

Both reads leave out a row whose delete is still in force, and neither leaves out one flagged out of
reports: `ACC-R20` and `ACC-R28` say a deleted row leaves the list and the balance, while `ACC-R23`
keeps an excluded row in both and takes it out of the figures for income and spending — which are a
different reader's sum.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.domain.transactions import Origin, Transaction
from spendle.shared.domain.money import Money


class SqlTransactions:
    """Transactions, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def amounts_for(self, account_id: str) -> list[Money]:
        """`ACC-R15` with `ACC-R20`: the amounts of the account's live rows, in minor units."""
        found = await self._connection.execute(
            sa.select(tables.transactions.c.amount_minor).where(
                tables.transactions.c.account_id == account_id,
                tables.transactions.c.deleted_at.is_(None),
            )
        )
        return [Money.from_minor(int(amount)) for amount in found.scalars()]

    async def all_for(self, account_id: str) -> list[Transaction]:
        """`ACC-R35`, `ACC-R20`: the account's live rows, newest posted first.

        The order is the posted date and then the creation time, both descending, with the id as the
        last word. `ACC-R35` asks for the first two so that paging never repeats or skips a row; the
        id settles two rows that share both, which is what a stable order means.
        """
        found = await self._connection.execute(
            sa.select(tables.transactions)
            .where(
                tables.transactions.c.account_id == account_id,
                tables.transactions.c.deleted_at.is_(None),
            )
            .order_by(
                tables.transactions.c.posted_date.desc(),
                tables.transactions.c.created_at.desc(),
                tables.transactions.c.id.desc(),
            )
        )
        return [_transaction(row) for row in found.mappings()]


def _transaction(row: RowMapping) -> Transaction:
    """A transaction as the domain holds one, from the row the database keeps."""
    return Transaction(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        account_id=str(row["account_id"]),
        posted_date=row["posted_date"],
        amount=Money.from_minor(int(row["amount_minor"])),
        description=str(row["description"]),
        origin=Origin(str(row["origin"])),
        created_at=row["created_at"],
        payee=None if row["payee"] is None else str(row["payee"]),
        note=None if row["note"] is None else str(row["note"]),
        category_id=None if row["category_id"] is None else str(row["category_id"]),
        source_id=None if row["source_id"] is None else str(row["source_id"]),
        fingerprint=None if row["fingerprint"] is None else str(row["fingerprint"]),
        excluded_from_reports=bool(row["excluded_from_reports"]),
        deleted_at=row["deleted_at"],
    )
