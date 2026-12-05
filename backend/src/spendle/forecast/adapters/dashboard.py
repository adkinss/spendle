"""The forecast area's side of the dashboard's ports: `DSH-R14`, `R24`, `R27`.

The dashboard declares three ports (`spendle.dashboard.application.ports`) and the figures they ask
for
are this area's own — a period's five figures (`FCT-R26`), the pay period in progress with its low
point (`FCT-R33`, `FCT-R35`) and one account's running balance day by day (`FCT-R34`) — so this area
is
where the two are joined: a small adapter in the area that owns the reading, over that area's own
use
cases, and a record both areas can name (`spendle.shared.domain.forecast_figures`).

**It reads the same two acts every other caller is handed.** `ReadForecast` is what the API route
and
the Forecast page read (`FCT-R31`), and `ReadCashFlow` is the section 3.7 half of that one
computation,
so what arrives here is the answer rather than a second arithmetic beside it (`SPD-R36`). What this
class does is the narrowing — the whole answer, cut to the facts a panel draws — and nothing else:
no
amount is added up, no month is scaled and no day is recomputed.

**The account a line is drawn on is the one the schedule credits.** `DSH-R25` makes a panel name the
account whose running balance it draws, and `FCT-R34` credits the household's pay into the account
its
income rows sit on — so that account is the one a household's pay periods are about. A household
with
no schedule at all reads no line (`DSH-R28`), and the panel is told where the accounts it may read
are
rather than being handed a nought.
"""

from __future__ import annotations

from spendle.forecast.application.cashflow import ReadCashFlow
from spendle.forecast.application.forecast import ReadForecast
from spendle.forecast.domain.cashflow import AccountCashFlow, CashFlow
from spendle.forecast.domain.projected import MONTHS_A_PROJECTION_IS_MODELLED_FROM
from spendle.shared.domain.forecast_figures import (
    BalanceFigures,
    CashFlowFigures,
    DayBalance,
    MonthFigures,
)
from spendle.shared.domain.viewer import Viewer


class TheForecastForTheDashboard:
    """`FCT-R26`, `FCT-R31`: this area's answer, narrowed to the figures three panels read."""

    def __init__(self, *, forecast: ReadForecast, cash_flow: ReadCashFlow) -> None:
        self._forecast = forecast
        self._cash_flow = cash_flow

    async def month_figures(self, *, viewer: Viewer) -> tuple[MonthFigures, ...]:
        """`FCT-R26`, `DSH-R14`, `DSH-R16`: the horizon's months, each with its five figures.

        A month that has not begun answers with nothing for its actual (`FCT-R06`, `SPD-R25`), and
        whether the projection had three complete months to model from is `FCT-R15`'s own constant
        read against the months the answer used (`FCT-R18`) — decided here, by the area that owns
        the
        rule, so the dashboard reports it rather than deriving a second opinion about it.
        """
        answer = await self._forecast(viewer=viewer)
        return tuple(
            MonthFigures(
                month=one.month,
                income_actual=None if one.income_actual is None else one.income_actual.amount,
                income_projected=one.income_projected.amount,
                spending_actual=None if one.spending_actual is None else one.spending_actual.amount,
                spending_committed=one.spending_committed.amount,
                spending_projected=one.spending_projected.amount,
                has_enough_history_to_project_from=the_history_is_enough(one.projected.months_used),
            )
            for one in answer.periods
        )

    async def cash_flow_figures(self, *, viewer: Viewer) -> CashFlowFigures:
        """`DSH-R24`, `DSH-R25`, `FCT-R33`, `FCT-R35`: the period in progress and its low point.

        The period is the one `FCT-R33` marked in progress; a household between periods — read on
        the
        last day of one — has none, and says so rather than being handed the next period's dates.
        The
        low point is `FCT-R35`'s own figure and its own sign, so a shortfall is a fact here rather
        than a comparison a panel makes.
        """
        answer = await self._cash_flow(viewer=viewer)
        account = the_account_the_schedule_credits(answer)
        in_progress = next((one for one in answer.periods if one.is_in_progress), None)
        low_point = None if account is None else account.the_low_point_of_the_period_in_progress
        return CashFlowFigures(
            has_a_pay_schedule=answer.schedule is not None,
            period_first_day=None if in_progress is None else in_progress.first_day,
            period_last_day=None if in_progress is None else in_progress.last_day,
            next_pay_day=None if answer.schedule is None else answer.schedule.next_income_date,
            low_point_on=None if low_point is None else low_point.on,
            low_point=None if low_point is None else low_point.amount,
            is_shortfall=low_point is not None and low_point.is_shortfall,
            account_id=None if account is None else account.account_id,
            account_name=None if account is None else account.name,
            balance_it_starts_from=None if account is None else account.starts_from,
            has_enough_history_to_project_from=the_history_is_enough(answer.months_averaged),
            bills_without_an_account=answer.bills_without_an_account,
        )

    async def balance_figures(self, *, viewer: Viewer) -> BalanceFigures:
        """`FCT-R34`, `DSH-R27`: one account's line, a balance for every day of the horizon.

        The days are the ones `FCT-R34` walked, in its own order and with its own figures, and the
        span is the answer's own `starts_on` and `ends_on` — so a panel names the range it draws
        without walking four months of days to find its ends.
        """
        answer = await self._cash_flow(viewer=viewer)
        account = the_account_the_schedule_credits(answer)
        has_a_line = account is not None and bool(account.days)
        return BalanceFigures(
            account_id=None if account is None else account.account_id,
            account_name=None if account is None else account.name,
            starts_on=answer.starts_on if has_a_line else None,
            ends_on=answer.ends_on if has_a_line else None,
            days=(
                ()
                if account is None
                else tuple(DayBalance(on=one.on, balance=one.balance) for one in account.days)
            ),
            has_a_pay_schedule=answer.schedule is not None,
            has_enough_history_to_project_from=the_history_is_enough(answer.months_averaged),
        )


def the_history_is_enough(months_used: tuple[object, ...]) -> bool:
    """`FCT-R15`, `FCT-R18`, `DSH-R12`: whether the projection had its three complete months.

    The rule is this area's — a projection is modelled from the three complete months behind the
    horizon — so the comparison is made here and what crosses is its answer, not the count.
    """
    return len(months_used) == MONTHS_A_PROJECTION_IS_MODELLED_FROM


def the_account_the_schedule_credits(answer: CashFlow) -> AccountCashFlow | None:
    """`FCT-R32`, `FCT-R34`, `DSH-R25`: the account a household's pay periods are about.

    The schedule names the account the money arrives in, which is the account `FCT-R34` credits and
    therefore the one whose line a panel draws. A household with no schedule falls back on the first
    account the viewer may read, so the panel still has the balance and the bills it knows
    (`DSH-R28`) rather than nothing at all; an account the viewer may not read never reaches this
    answer at all, because `FCT-R37` leaves it out of the read.
    """
    if answer.schedule is not None:
        for one in answer.accounts:
            if one.account_id == answer.schedule.account_id:
                return one
    return answer.accounts[0] if answer.accounts else None
