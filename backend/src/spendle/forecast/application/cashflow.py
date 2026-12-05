"""The pay periods and the running balance, as one read: `FCT-S29` to `FCT-S34`, and `FCT-R31`.

The rules are `spendle.forecast.domain.schedule` (`R32`, `R33`) and
`spendle.forecast.domain.cashflow` (`R34` to `R38`); what is here is the two things a read decides
for itself — which instant the household's own today is, and which parts of the one forecast it is
made of — and the calls to the areas that answer with the rows, the balances and the projections.

**It is made of the same parts the whole forecast is.** `FCT-R31` returns a forecast to the
dashboard, the Forecast page and any API caller from *one* computation, and the running balance is
not a fifth arithmetic beside it: the months' projections and the committed dates are
`ReadProjectedAmounts` and `ReadCommittedAmounts` — the very acts `ReadForecast` calls — so a
panel's line and the Forecast page's figures cannot be two readings of one household. What is new
is only what section 3.7 adds: the rows a schedule is read from and the balance a line starts from.

**No role is asked.** Reading a projection is a Viewer's as much as a Member's (`FCT-R27`), and the
accounts it covers are the viewer's own (`FCT-R37`), which is the scope every port is answered in
rather than something this module passes ids for.
"""

from __future__ import annotations

from spendle.forecast.application.committed import ReadCommittedAmounts
from spendle.forecast.application.ports import (
    DepositRowsReader,
    IncomeCategoriesReader,
    StartingBalancesReader,
)
from spendle.forecast.application.projected import ReadProjectedAmounts
from spendle.forecast.domain.cashflow import CashFlow, the_cash_flow
from spendle.forecast.domain.horizon import the_horizon_for
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.timezone import to_local
from spendle.shared.domain.viewer import Viewer


class ReadCashFlow:
    """`FCT-S29` to `FCT-S34`: the schedule, the periods and every account's own line."""

    def __init__(
        self,
        *,
        clock: Clock,
        projected: ReadProjectedAmounts,
        committed: ReadCommittedAmounts,
        deposits: DepositRowsReader,
        income_categories: IncomeCategoriesReader,
        starting_balances: StartingBalancesReader,
    ) -> None:
        self._clock = clock
        self._projected = projected
        self._committed = committed
        self._deposits = deposits
        self._income_categories = income_categories
        self._starting_balances = starting_balances

    async def __call__(self, *, viewer: Viewer) -> CashFlow:
        """`FCT-R32` to `FCT-R38`: one answer, from the parts a forecast is already made of.

        The horizon and the household's own today are worked out first (`FCT-R02`, `SPD-R06`), then
        the income category ids (`CAT-R01`) — which the *rows* are then read against, so the mark
        `FCT-R19` makes a projection of income from is made where the rule is rather than assumed of
        a row — and then the four answers the projection is laid out from.
        """
        horizon = the_horizon_for(clock=self._clock, zone=viewer.time_zone)
        today = to_local(self._clock.now(), viewer.time_zone).date()
        return the_cash_flow(
            horizon=horizon,
            today=today,
            income_rows=await self._deposits.deposit_rows(viewer=viewer),
            income_category_ids=await self._income_categories.income_category_ids(viewer=viewer),
            committed=await self._committed(viewer=viewer),
            projected=await self._projected(viewer=viewer),
            starting_balances=await self._starting_balances.starting_balances(viewer=viewer),
        )
