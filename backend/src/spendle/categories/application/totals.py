"""The month's category totals, as a read: `CAT-S26` to `S30`.

One read and one arithmetic. `spendle.categories.domain.totals` says what the figures mean, the
accounts area's adapter hands over the rows a figure is made of and names the part of the scope it
cannot be made of, and this module composes the two into the answer `CAT-R34` says the categories
endpoint, the dashboard's panel and the forecast all read — one use case rather than three, so the
three cannot disagree (`SPD-R36`).

Three decisions this module takes, each in slice 4.6's note:

- **No role is asked.** Reading a figure is a Viewer's as much as a Member's: `CAT-R11` says every
  member reads the same set, and `DSH-R11` says every member sees every panel, with no control on it
  that changes anything for a Viewer to be refused (`IDN-R12`).
- **The month is named by the caller** rather than defaulted to "this month": the caller that means
  "this month" is the screen, which reads the clock for it (`DSH-R01`, `SPD-R06`). A use case that
  read the clock itself would answer about a month nobody asked for.
- **The zone is the viewer's own**, which is the household's (`SPD-R07`): the answer names where the
  month was measured, and that is the zone the member's own session carries.
"""

from __future__ import annotations

from spendle.categories.application.ports import Database
from spendle.categories.domain.totals import MonthlyTotals, monthly_totals
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Viewer


class ReadMonthlyTotals:
    """`CAT-R29` to `CAT-R35`: one month's category figures in one viewer's own scope."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, month: YearMonth) -> MonthlyTotals:
        """`CAT-S26` to `S30`: the month's figures over exactly the accounts the viewer may read.

        The set, the rows a figure is made of and the accounts it cannot be made of are one
        transaction's reads, so the answer is one reading of the database rather than three that
        could drift apart — and two members who may read the same accounts are read the same rows
        (`CAT-R35`, `SPD-R36`).
        """
        async with self._database.repositories() as repositories:
            categories = await repositories.categories.all_of_household(viewer.household_id)
            rows = await repositories.counted_transactions.counted_in_the_month(
                household_id=viewer.household_id, member_id=viewer.member_id, month=month
            )
            without_rows = await repositories.counted_transactions.accounts_without_rows(
                household_id=viewer.household_id, member_id=viewer.member_id
            )
        return monthly_totals(
            month=month,
            time_zone=viewer.time_zone,
            categories=categories,
            rows=rows,
            accounts_without_rows=without_rows,
        )
