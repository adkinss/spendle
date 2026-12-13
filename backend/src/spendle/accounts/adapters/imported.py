"""The rows a member's activity file writes: `PPL-R23`, `ACC-R48`, over the sync's own transaction.

The sync area declares the port (`spendle.sync.application.ports.ImportedRows`) and this is what the
composition root hands it, exactly as `SqlSyncedRows` is for the rows a sync stores. Nothing here
imports the sync area: what crosses the port is the sync area's own record — a row as the act that
read the file decided it — and this writer is structurally the port.

Two writes, and both are this area's own table. A **row** is made by the same rule a manual one is
(`new_transaction`), so its identity — the source id PayPal gave it (`ACC-R25`) and the fingerprint
of `ACC-R24` beside it — is one rule's rather than two, and its origin is `IMPORT` with the file's
name and the member who imported it (`ACC-R48`). It is stored by `SqlTransactions`, whose answer is
whether the row was written, which is the duplicate count a report carries. The **identity read** is
`SqlTransactions`' own two reads, and it is deliberately one question with two halves: `ACC-R46`
counts a row a duplicate by either identity, so a file's row and the same row a sync stored are one
row (`PPL-R17`).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime

from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters.transactions import SqlTransactions
from spendle.accounts.domain.transactions import Origin, fingerprint_of, new_transaction
from spendle.shared.domain.money import Money

#: The port's own shape (`spendle.sync.application.ports.RowIdentity`), written here rather than
#: imported: an adapter may not reach into another area (`PLAN.md` §3), so it is *structurally* the
#: port — the same five values in the same order — exactly as `SqlSyncedRows` is.
type ARowAsItsIdentityReadsIt = tuple[str, str, date, Money, str]


class SqlImportedRows:
    """What a member's activity file writes into this area, on the sync's own transaction."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._transactions = SqlTransactions(connection)

    async def held_of(
        self, *, account_id: str, rows: Sequence[ARowAsItsIdentityReadsIt]
    ) -> Mapping[str, str]:
        """`PPL-R17`, `ACC-R46`: the rows this account already holds, by the id of the row asked.

        The fingerprint is computed here rather than by the caller, because how a row is identified
        is this area's rule (`ACC-R24`) and the sync area has no business knowing it. A row whose
        fingerprint is already held is a duplicate even when its source id is new, which is
        `ACC-R46`'s first half — the same transaction imported once as a file's row and once by a
        sync is one row.
        """
        if not rows:
            return {}
        by_source_id = await self._transactions.stored_by_source_id(
            account_id=account_id, source_ids=[row[1] for row in rows]
        )
        fingerprints = {
            row[0]: fingerprint_of(
                account_id=account_id,
                posted_date=row[2],
                amount=row[3],
                description=row[4],
            )
            for row in rows
        }
        by_fingerprint = await self._transactions.stored_by_fingerprint(
            account_id=account_id, fingerprints=list(fingerprints.values())
        )
        found: dict[str, str] = {}
        for row in rows:
            held = by_source_id.get(row[1]) or by_fingerprint.get(fingerprints[row[0]])
            if held is not None:
                found[row[0]] = held.id
        return found

    async def store(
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
        file_name: str,
        member_id: str,
        payee: str | None = None,
        left_out_of_reports: bool = False,
    ) -> bool:
        """`PPL-R23`, `ACC-R48`: the row, or the answer that this account already holds its row.

        The row is made with origin `IMPORT` and with the file's name and the member on it, so what
        a member later reads is where the row came from rather than only that it arrived. Nothing is
        updated: a row the account already has is left exactly as it is, which is how a member's own
        fields survive a second import of the same file (`SPD-R18`, `PPL-R17`).
        """
        made = new_transaction(
            id=id,
            household_id=household_id,
            account_id=account_id,
            posted_date=posted_date,
            amount=amount,
            description=description,
            origin=Origin.IMPORT,
            now=at,
            payee=payee,
            source_id=source_id,
            category_id=None,
            category_source=None,
            excluded_from_reports=left_out_of_reports,
            import_file_name=file_name,
            imported_by_member_id=member_id,
        )
        return await self._transactions.store(made)
