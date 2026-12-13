"""The rows detection groups, crossed from the bills area: `BIL-R01`, `BIL-R06`, `BIL-R08`.

The bills area declares the port (`spendle.bills.application.ports.RecurringTransactions`) and
does the computation (`spendle.bills.domain.detection`); these are the accounts area's rows, so
this area's adapter is what the composition root hands it — over the caller's own connection,
exactly as `SqlWaitingTransactions` is handed over for the review queue's own read.

**What a row is, here.** A transaction's merchant as `ACC-R24` normalizes one, its account, the
date it posted on, its amount, the category it carries, and the two flags `BIL-R08` names: whether
it is an end of a transfer link (`ACC-R28`) and whether a member marked it "leave out of reports"
(`ACC-R23`). The row is read through this area's own repository, so both flags come from the same
reading every other figure in this application is made of rather than from a second clause written
in SQL.

**Which rows.** The household's own rather than a member's: detection is one computation over what
is stored (`BIL-R07`, `BIL-R09`), so two members' runs cannot disagree about a group, while the
scope a *read* is limited to — which bills a member may see — is `BIL-R36`, applied where the read
is served. Rows whose delete is still in force are not among them (`ACC-R20`), and neither are
rows that are not expenses: `BIL-R01` looks for money leaving, and `takes_part_in_detection`
refuses the rest, so passing them here would only make every caller filter the same rows again.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters.transactions import SqlTransactions
from spendle.accounts.domain.transactions import Transaction, merchant_of
from spendle.shared.domain.recurrence import RecurringRow


class SqlRecurringTransactions:
    """`BIL-R01`: the household's live expense rows, as detection reads them.

    The rows come from this area's own repository, so the three facts a row carries besides its
    own columns — the merchant `ACC-R24` normalizes, the transfer link `ACC-R28` is about and the
    "leave out of reports" mark `ACC-R23` sets — are read by the same code every other reader of a
    transaction is made of rather than by a second query written here.
    """

    def __init__(self, connection: AsyncConnection) -> None:
        self._transactions = SqlTransactions(connection)

    async def rows_of_household(self, household_id: str) -> list[RecurringRow]:
        """`BIL-R01`, `BIL-R08`: every live expense row of the household, oldest first.

        An amount of nought never reaches a transaction (`ACC-R19`), so a row is an expense when
        its amount is negative — the sign `BIL-R01` looks at — and a row that is not one is left
        out by the repository's own read rather than returned for a caller to filter again.
        """
        found = await self._transactions.live_expenses_of_household(household_id)
        return [_recurring(row) for row in found]


def _recurring(row: Transaction) -> RecurringRow:
    """One transaction as detection reads it: the group's two keys, its date, its amount, and the
    flags.

    The category crosses as the id it is (`BIL-R06`): which of the household's categories are the
    income kind's is the categories area's own answer, so the mark a group is refused by is made
    in the bills area's domain from the ids rather than decided here. The two link flags are the
    row's own (`ACC-R28`, `ACC-R74`), and the read above hands both over: a row is an end of one
    link at most of either kind (`ACC-R73`), and only the funding of a paid-through pair repeats
    nothing — the purchase is the other end and it does.
    """
    return RecurringRow(
        transaction_id=row.id,
        account_id=row.account_id,
        merchant=merchant_of(row.description),
        posted_date=row.posted_date,
        amount_minor=row.amount.minor_units,
        category_id=row.category_id,
        part_of_a_transfer=row.is_in_transfer,
        funding_of_a_paid_through_pair=row.is_the_funding,
        left_out_of_reports=row.excluded_from_reports,
    )
