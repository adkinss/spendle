"""The rows a rule of `007` reads, handed to the insights area: `INS-R17`, `INS-R20`, `INS-R21`.

The insights area declares the port
(`spendle.insights.application.ports.SiftedTransactionsReader`) and the rows are this area's,
so this is where the two are joined — the same arrangement as
`spendle.accounts.adapters.totals`, which joins the categories area's own port to these same
rows.

**Which rows count is read here, and read once.** `INS-R21` excludes a transaction marked
"leave out of reports" and a transfer, which are `ACC-R23` and `ACC-R28` — so rather than
writing a second clause in SQL, the rows are read through this area's own repository and
filtered by `counted_in_figures`, the one reading the month's figures are made of. A deleted
row never arrives either, which is the repository's own leaving-out (`ACC-R20`).

**The span is the caller's.** `INS-R17` reads this month up to a day and three complete months
read the 1st to the same day, each capped at its own length; that arithmetic is `007`'s, so
what this answers with is the rows between two days, either end in, and nothing about which
month holds them.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from spendle.accounts.application.ports import Database
from spendle.accounts.domain.reporting import counted_in_figures
from spendle.accounts.domain.splits import SplitPart
from spendle.accounts.domain.transactions import Transaction
from spendle.accounts.domain.visibility import visible_accounts
from spendle.shared.domain.categorisation import CountedPart, SiftedTransaction


class ReadSiftedTransactions:
    """`INS-R17`, `INS-R20`: the household's rows a figure is made of, over a span of two days."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(
        self,
        *,
        household_id: str,
        since: date,
        until: date,
        member_id: str | None = None,
    ) -> list[SiftedTransaction]:
        """`INS-R17`, `INS-R21`: every row posted between these two days that a figure is made
        of.

        The household is part of the read rather than a filter afterwards, so another
        household's rows cannot be named; the order is the repository's own — the day and then
        the id — so one span answers in one order whoever asks (`SPD-R36`).

        A member named narrows the rows to the accounts that member may read, which is
        `ACC-R09`'s and `ACC-R11`'s rule read through `visible_accounts` — the same function this
        area's other reads apply it with — rather than written again here. Two readers of one
        household therefore get two sets of rows out of one query, and a row nobody may read is
        not in either answer (`SPD-R12`). No member is named for the run of `INS-R07`, whose
        findings are the household's own fact.
        """
        async with self._database.repositories() as repositories:
            rows = await repositories.transactions.live_rows_between(
                household_id, since=since, until=until
            )
            counted = [row for row in rows if counted_in_figures(row)]
            if member_id is not None:
                readable = {
                    one.id
                    for one in visible_accounts(
                        await repositories.accounts.all_in(household_id),
                        viewer_member_id=member_id,
                        grants_by_account=await repositories.grants.by_account(household_id),
                    )
                }
                counted = [row for row in counted if row.account_id in readable]
            parts = await repositories.splits.all_for_many([row.id for row in counted])
        return [_sifted(row, parts=parts.get(row.id, ())) for row in counted]


def _sifted(row: Transaction, *, parts: Sequence[SplitPart]) -> SiftedTransaction:
    """`INS-R02`, `INS-R17`: one row as the insights rules read it, its parts included.

    A row's parts come with it because a split row's value is in them and it carries no
    category of its own (`ACC-R33`), and `INS-R17`'s "the month's transactions in that
    category" counts a split part in the category that part names. What crosses is
    `spendle.shared.domain.categorisation`'s own `CountedPart`, so the two areas name one
    shape for a part rather than two.
    """
    return SiftedTransaction(
        transaction_id=row.id,
        posted_date=row.posted_date,
        description=row.description,
        amount_minor=row.amount.minor_units,
        category_id=row.category_id,
        parts=tuple(
            CountedPart(category_id=one.category_id, amount_minor=one.amount.minor_units)
            for one in parts
        ),
    )
