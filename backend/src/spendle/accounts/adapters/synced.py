"""The rows a sync writes: `SYN-R34` to `SYN-R40`, over the sync's own transaction. The sync area
declares the port (`spendle.sync.application.ports.SyncedRows`) and this is what the composition
root hands it, exactly as `SqlLinkedAccounts` is handed in for the account a mapping makes and
`SqlAuditTrail` for the trail. Nothing here imports the sync area: what crosses the port is plain
values, and this writer is structurally the port.

Two writes, and both are this area's own tables. A **transaction** is made by the same rule a manual
one is (`new_transaction`), so its identity — the source id the bank gave it, and the fingerprint of
`ACC-R24` beside it — is one rule's rather than two, and its origin is `SYNC` from the first moment:
that is what `ACC-R21` afterwards keeps a member from changing. It is stored by `SqlTransactions`,
whose answer is whether the row was written (`ACC-R25`), which is the duplicate count a run reports.
A **balance** is one row per account per day (`ACC-R14`), and its write is one call:
`SqlBalanceSnapshots.record`, this area's own module for that table, rather than a copy of its SQL.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.adapters.snapshots import SqlBalanceSnapshots
from spendle.accounts.adapters.transactions import SqlTransactions
from spendle.accounts.domain.transactions import Origin, new_transaction
from spendle.shared.domain.categorisation import CategorySource
from spendle.shared.domain.money import Money

#: `ACC-R80`: the word that wins over the other.
WITHDRAWN = "WITHDRAWN"


class SqlSyncedRows:
    """What a sync writes into this area, on the sync's own transaction."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection
        self._transactions = SqlTransactions(connection)
        self._snapshots = SqlBalanceSnapshots(connection)

    async def add_transaction(
        self,
        *,
        id: str,
        household_id: str,
        account_id: str,
        posted_date: date,
        amount: Money,
        description: str,
        source_id: str,
        at: datetime,
        payee: str | None = None,
        category_id: str | None = None,
        left_out_of_reports: bool = False,
    ) -> bool:
        """`SYN-R34`, `SYN-R38`: the row, or the answer that this account already holds its row.

        The row is made by `new_transaction` with origin `SYNC`, so the account and the source
        id are
        its identity (`ACC-R25`) and its date is the calendar date the sync already reduced the
        instant to (`SYN-R35`). Nothing is updated: a row the account already has is left exactly as
        it is, which is how a member's own fields survive a sync (`SYN-R37`, `SYN-R40`).

        `category_id` is the category the sync asked the household's rules for (`CAT-R16`), which
        the sync's own use case decided before calling this: a source's answer carries no category,
        so every row arriving here is one `CAT-R16` applies a rule to, and `None` is the answer no
        rule gave one. `CAT-R36` follows from that: the category here is a rule's and never a
        member's, because no other act reaches this writer, and it says so on the row.

        `left_out_of_reports` is `ACC-R23`'s flag, and it is the source's own word rather than a
        member's: a PayPal funding credit is a purchase seen from the other side, so the sync marks
        it (`PPL-R15`) and a member may clear it afterwards. Because this writer never updates a row
        the account already holds, a clear survives every later sync (`SPD-R18`).
        """
        row = new_transaction(
            id=id,
            household_id=household_id,
            account_id=account_id,
            posted_date=posted_date,
            amount=amount,
            description=description,
            origin=Origin.SYNC,
            now=at,
            payee=payee,
            source_id=source_id,
            category_id=category_id,
            category_source=None if category_id is None else CategorySource.RULE,
            excluded_from_reports=left_out_of_reports,
        )
        return await self._transactions.store(row)

    async def mark(
        self, *, account_id: str, source_ids: Sequence[str], mark: str, at: datetime
    ) -> int:
        """`ACC-R80`, `PLD-R16`: the bank's later word on rows the account holds, and how many held.

        Only a row of origin `SYNC` the account holds under one of these source ids is touched, and
        only its two mark columns: nothing a member set is read or written (`SPD-R18`). `WITHDRAWN`
        wins over `CHANGED` and a row keeps the time of the first word it was given, so a row that
        already says `WITHDRAWN` is left exactly as it is. The answer is the number of rows the
        account holds under these ids, which is what the run counts, whether or not a mark moved.
        """
        asked = list(source_ids)
        if not asked:
            return 0
        held = tables.transactions
        found = await self._connection.execute(
            sa.select(held.c.id, held.c.bank_mark).where(
                held.c.account_id == account_id,
                held.c.origin == Origin.SYNC.value,
                held.c.source_id.in_(asked),
            )
        )
        rows = list(found.mappings())
        moves = [
            row["id"]
            for row in rows
            if row["bank_mark"] is None or (mark == WITHDRAWN and row["bank_mark"] != WITHDRAWN)
        ]
        if moves:
            await self._connection.execute(
                sa.update(held)
                .where(held.c.id.in_(moves))
                .values(bank_mark=mark, bank_marked_at=at)
            )
        return len(rows)

    async def record_balance(
        self,
        *,
        id: str,
        account_id: str,
        balance: Money,
        balance_date: date,
        taken_at: datetime,
        synced_at: datetime,
    ) -> None:
        """`SYN-R39`, `ACC-R14`: one report of a balance, on the day it belongs to."""
        await self._snapshots.record(
            id=id,
            account_id=account_id,
            balance=balance,
            balance_date=balance_date,
            taken_at=taken_at,
            synced_at=synced_at,
        )
