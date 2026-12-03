"""Matching run inside another area's transaction: `BIL-R25`.

Two areas hand rows to this one implementation. The accounts area does when a member enters a
transaction (`ACC-R19`) and when a file stores one (`ACC-R45`), and the sync area does when a
source's answer makes one (`SYN-R34`) — each declares the port in its own `application/ports.py`
and the composition root hands in this class, exactly as it hands `SqlRuleCategories` to both. It
is built on the **caller's own connection**, so a payment commits with the transaction that made
it (`SPD-R26`) rather than in a second transaction a failure could part from it.

Nothing here decides a match: `spendle.bills.domain.matching` does, through the application's
`match_the_payments`. What this adds is the three stores it reads and writes through — this area's
own tables, over a connection that belongs to a transaction this area did not open — which is the
same shape `SqlRuleCategories` has over `SqlRules` and the rows it is handed.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.bills.adapters.bills import SqlBills
from spendle.bills.adapters.occurrences import SqlOccurrences
from spendle.bills.adapters.unmatches import SqlUnmatches
from spendle.bills.application.matching import match_the_payments
from spendle.shared.domain.matching import MatchableRow


class SqlBillMatching:
    """`BIL-R22`, `BIL-R25`: the dates a transaction that has just been stored pays."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._bills = SqlBills(connection)
        self._occurrences = SqlOccurrences(connection)
        self._unmatches = SqlUnmatches(connection)

    async def match(self, rows: Sequence[MatchableRow], *, household_id: str) -> None:
        """`BIL-R22`: pay what these rows pay, among the household's open dates.

        `BIL-R27` is read here rather than by the caller, because the refusals are this area's
        rows and the pairs they name are about this area's bills: a row a member unmatched is
        dropped by the rule, and the caller that stored it need not know a thing about bills.
        """
        await match_the_payments(
            bills=self._bills,
            occurrences=self._occurrences,
            unmatches=self._unmatches,
            rows=rows,
            household_id=household_id,
        )
