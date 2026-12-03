"""The rows matching reads, crossed from the bills area: `BIL-R22`, `BIL-R25`.

The bills area declares the port (`spendle.bills.application.ports.MatchableTransactions`) and
decides what a row pays (`spendle.bills.domain.matching`); these are the accounts area's rows, so
this area's adapter is what the composition root hands it — over the caller's own connection,
exactly as `SqlRecurringTransactions` is handed over for detection's own read.

**What a row is, here.** The account it sits in, the day it posted on, its amount, the merchant
`ACC-R24` makes of its description, and `ACC-R23`'s "leave out of reports" flag. The row is read
through this area's own repository and turned into the crossing record by this area's own
`matchable_row_of`, so both come from the same reading every other figure in this application is
made of rather than from a second clause written in SQL.

**Which rows.** The household's own rather than a member's, and the live ones: matching is one
computation over what is stored (`BIL-R25`), so two members' acts cannot disagree about which date
a payment paid, and a row whose delete is still in force pays nothing (`ACC-R20`). The two days
are the caller's — the span of the windows of the dates it is about (`BIL-R22`) — so what the rule
can use is what is read, and the caller's own rule is what decided that span.

**One row, in a member's own scope, is the second read.** When a member ties a transaction to a date
by hand (`BIL-R26`), the bills area names one row rather than handing rows over, and a row is as
visible as the account it sits in (`ACC-R12`): so `find_readable_by_id` reads it through this area's
own repository and asks `SqlReadableAccounts` whether the member may see where it sits — a row on
another member's private account is nothing a hand link can name, and neither is one that is not
there.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters.scope import SqlReadableAccounts
from spendle.accounts.adapters.transactions import SqlTransactions
from spendle.accounts.application.rows import matchable_row_of
from spendle.shared.domain.matching import MatchableRow


class SqlMatchableTransactions:
    """`BIL-R22`: the household's live rows between two days, as the matching rule reads them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._transactions = SqlTransactions(connection)
        self._readable = SqlReadableAccounts(connection)

    async def rows_of_household(
        self, household_id: str, *, since: date, until: date
    ) -> list[MatchableRow]:
        """`BIL-R22`: the rows worth matching, oldest first, each as the crossing record.

        Nothing here filters by amount or by merchant: `BIL-R22`'s other five conditions are the
        matching rule's, and this read is the one of them that is about a day.
        """
        found = await self._transactions.live_rows_between(household_id, since=since, until=until)
        return [matchable_row_of(row) for row in found]

    async def find_readable_by_id(
        self, transaction_id: str, *, household_id: str, member_id: str
    ) -> MatchableRow | None:
        """`BIL-R26`: one live row of this household's that this member may read, or nothing.

        The two conditions are asked in the order that says the most: a row that is not this
        household's or is deleted is nothing at all, and a row on an account the member may not read
        is nothing to them — one answer for both, which is `ACC-R12`'s "as if it did not exist".
        """
        held = await self._transactions.find_by_id(transaction_id, household_id=household_id)
        if held is None:
            return None
        if not await self._readable.may_read_account(
            held.account_id, household_id=household_id, member_id=member_id
        ):
            return None
        return matchable_row_of(held)
