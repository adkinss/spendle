"""The running balance and the low points: `FCT-R34` to `FCT-R38`.

One account's balance, carried forward a day at a time over the days of the horizon that are still
to come: the balance it starts from (`ACC-R14`, `ACC-R15`), less each committed bill on its own due
date (`FCT-R08`), less each month's projected spending spread over that month's remaining days,
plus each projected income on its own date from the schedule (`FCT-R32`). Each period's smallest
balance is its **low point**, and a low point below nought is a **shortfall** — which is the figure
the dashboard's third panel shows (`DSH-R24`), because it is the honest answer to "will the money
run out before the income arrives?".

**Four readings this module takes, each written here so a wrong one is visible rather than buried.**

1. **The days are the ones that remain**: the day after the household's today, through the last day
   of the horizon. `FCT-R34` says one balance for every day and `FCT-R05` with `FCT-R35` says the
   days already gone are history, so today's own movements are already inside the balance the line
   starts from and are not counted twice.
2. **An overdue unpaid bill comes off the first day that remains.** `FCT-R11` counts it in the
   current month, and its own due date is behind the line — so the money it owes has not left yet
   and is taken at the earliest day the line has. Dropping it instead is the "quietly short of
   money" `FCT-R36` refuses.
3. **A month's projected income is credited on the schedule's own dates in that month**, split as
   evenly as whole minor units allow with the leftover on the last of them (`FCT-R23`). A month the
   schedule holds no date in carries its income forward to the next date the line covers — so a
   quarterly or annual pay still arrives in a lump — and a month whose income has no later date
   inside the horizon is credited nowhere, because no date of that schedule falls in it.
4. **A period that holds no day of the horizon has no low point.** That can only be the period in
   progress read on its own last day, which is a boundary rather than a case: nothing is invented
   for it, and the periods themselves are still returned whole (`FCT-R33`).

**Nothing here is added up twice.** The spending is the figure `FCT-R15` already returned for that
month, the bills are the dates `FCT-R08` already returned, and the income is the figure `FCT-R19`
already returned — this is where three existing answers are laid out day by day, not a fourth
arithmetic (`SPD-R36`). Every amount is a whole number of minor units and every sum is a sum of
integers, so `FCT-R23`'s "the parts always sum exactly to the whole" holds by construction.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from spendle.forecast.domain.committed import CommittedAmount
from spendle.forecast.domain.horizon import Horizon
from spendle.forecast.domain.projected import ProjectedAmount, spread_over_the_days
from spendle.forecast.domain.schedule import (
    PayPeriod,
    PaySchedule,
    the_pay_periods,
    the_pay_schedule,
)
from spendle.shared.domain.accounts import StartingBalance
from spendle.shared.domain.money import Money
from spendle.shared.domain.recurrence import RecurringRow
from spendle.shared.domain.timezone import YearMonth

#: The amount a day with nothing in it moves by, which is no movement at all (`SPD-R01`).
NOTHING = Money.from_minor(0)


@dataclass(frozen=True)
class RunningBalanceDay:
    """`FCT-R34`: one day of one account's line, after that day's own movements.

    The balance is the account's own at the end of the day: the day's spending has gone out, the
    day's bills have been paid and the day's income has arrived. Nothing is carried on this record
    but the day and the figure, so two reads of one day are the same value and nothing a panel
    draws can disagree with the answer (`FCT-R38`).
    """

    on: date
    balance: Money


@dataclass(frozen=True)
class PeriodLowPoint:
    """`FCT-R35`: the smallest balance one pay period reaches, and the day it falls on.

    It carries its own period, so a panel drawing one period's low point (`DSH-R24`) names the dates
    it is measured over without a second lookup, and `is_shortfall` is the rule `FCT-R35` states
    about a low point below nought rather than a colour a screen decides.
    """

    period: PayPeriod
    on: date
    amount: Money

    @property
    def is_shortfall(self) -> bool:
        """`FCT-R35`: a low point below nought is a shortfall, and it is named with its date."""
        return self.amount.is_negative


@dataclass(frozen=True)
class AccountCashFlow:
    """`FCT-R34` to `FCT-R37`: one account the viewer may read, and its side of the projection.

    `days` is one balance for every day of the horizon and `low_points` one for every period that
    holds a day of it, in the periods' own order. An account with no balance to start from has
    neither — there is no line to draw — and says so with `has_no_balance` rather than starting at
    nought, which would be a figure no source ever reported (`ACC-R14`, `FCT-R25`).
    """

    account_id: str
    name: str
    days: tuple[RunningBalanceDay, ...]
    low_points: tuple[PeriodLowPoint, ...]
    #: `DSH-R24`: the balance the line starts from — the account's own at the reference date
    #: (`ACC-R14`, `ACC-R15`) — or nothing when no source has reported one. Slice 8.2 added it
    #: because the dashboard's Cash Flow panel names the balance the period starts from, and the
    #: first day of `days` is already the day after it.
    starts_from: Money | None = None

    @property
    def has_no_balance(self) -> bool:
        """`FCT-R25`: whether no source has reported a balance, so this account has no line."""
        return not self.days

    @property
    def the_low_point_of_the_period_in_progress(self) -> PeriodLowPoint | None:
        """`DSH-R24`: the low point the panel shows, or nothing for a household between periods."""
        for one in self.low_points:
            if one.period.is_in_progress:
                return one
        return None

    def the_balance_on(self, day: date) -> Money | None:
        """`FCT-R34`: the balance one day carries, or nothing when that day is not in the line."""
        for one in self.days:
            if one.on == day:
                return one.balance
        return None


@dataclass(frozen=True)
class CashFlow:
    """`FCT-R32` to `FCT-R37`: the schedule, the periods and every account's own line.

    The answer to one read, and the whole of what section 3.7 asks a forecast for: the pay schedule
    (`R32`), the periods it covers (`R33`), one running balance per account (`R34`), the low points
    (`R35`) and how many bills were left out for having no account (`R36`). `starts_on` and
    `ends_on` are the days the lines run between, kept here so a panel names the span without
    walking four months of days to find its ends.
    """

    horizon: Horizon
    schedule: PaySchedule | None
    periods: tuple[PayPeriod, ...]
    accounts: tuple[AccountCashFlow, ...]
    bills_without_an_account: int
    starts_on: date
    ends_on: date
    #: `FCT-R15`, `FCT-R18`, `DSH-R12`: the months the projections were modelled from, carried so a
    #: panel says "too little history" without reading the projection again. Slice 8.2 added it.
    months_averaged: tuple[YearMonth, ...] = ()

    @property
    def is_short(self) -> bool:
        """`FCT-R35`: whether any account's line falls below nought anywhere in the horizon."""
        return any(one.amount.is_negative for line in self.accounts for one in line.low_points)


def the_days_that_remain(horizon: Horizon, *, today: date) -> tuple[date, ...]:
    """`FCT-R34`, `FCT-R05`: the days of the horizon still to come, the household's tomorrow first.

    Today is not among them: its own movements are already inside the balance a line starts from
    (`ACC-R14`, `ACC-R15`), so counting it would take the same money out twice.
    """
    days: list[date] = []
    when = today + timedelta(days=1)
    last = horizon.periods[-1].month.last_day()
    while when <= last:
        days.append(when)
        when = when + timedelta(days=1)
    return tuple(days)


def the_cash_flow(
    *,
    horizon: Horizon,
    today: date,
    income_rows: Sequence[RecurringRow],
    income_category_ids: frozenset[str],
    committed: Sequence[CommittedAmount],
    projected: Sequence[ProjectedAmount],
    starting_balances: Sequence[StartingBalance],
) -> CashFlow:
    """`FCT-R32` to `FCT-R38`: the schedule, the periods and every account's own line.

    Everything this is made of is handed in already answered for this horizon: the rows a schedule
    is read from and the ids that mark one as income (`FCT-R32`, `FCT-R19`), the committed dates
    (`FCT-R08`), the months' projections (`FCT-R15`) and the balances the lines start from
    (`ACC-R14`, `ACC-R15`). What happens here is the laying out — which day carries which amount —
    and the arithmetic is addition of integers throughout (`SPD-R01`), so the same arguments answer
    the same way every time (`FCT-R38`).
    """
    days = the_days_that_remain(horizon, today=today)
    schedule = the_pay_schedule(income_rows, today=today, income_category_ids=income_category_ids)
    periods = (
        ()
        if schedule is None
        else the_pay_periods(schedule=schedule, today=today, last_day=days[-1])
    )
    projected_by_month = {one.month: one for one in projected}
    spending = _the_spending_of_each_day(
        horizon=horizon, days=days, projected_by_month=projected_by_month
    )
    credits = _the_income_on_its_own_dates(
        schedule=schedule, days=days, projected_by_month=projected_by_month
    )
    bills, bills_without_an_account = _the_bills_by_account_and_day(days=days, committed=committed)
    accounts = tuple(
        _the_line(
            one,
            days=days,
            spending=spending,
            credits=(
                credits if schedule is not None and one.account_id == schedule.account_id else {}
            ),
            bills=bills.get(one.account_id, {}),
            periods=periods,
        )
        for one in starting_balances
    )
    return CashFlow(
        horizon=horizon,
        schedule=schedule,
        periods=periods,
        accounts=accounts,
        bills_without_an_account=bills_without_an_account,
        starts_on=days[0],
        ends_on=days[-1],
        months_averaged=projected[0].months_used if projected else (),
    )


def _the_line(
    starting: StartingBalance,
    *,
    days: Sequence[date],
    spending: Mapping[date, Money],
    credits: Mapping[date, Money],
    bills: Mapping[date, Money],
    periods: Sequence[PayPeriod],
) -> AccountCashFlow:
    """`FCT-R34`, `FCT-R35`: one account's days, walked from the balance it starts from.

    A day's balance is the day before it plus that day's own movements, and the movements are three:
    the month's projected spending spread over its days, the bills due on it, and the income the
    schedule lands on it (`FCT-R34`). An account with no balance to start from has no line at all —
    nothing is drawn from a nought nobody reported (`ACC-R14`, `FCT-R25`).
    """
    if starting.balance is None:
        return AccountCashFlow(
            account_id=starting.account_id, name=starting.name, days=(), low_points=()
        )
    balance = starting.balance
    walked: list[RunningBalanceDay] = []
    for day in days:
        balance = balance + spending.get(day, NOTHING) + bills.get(day, NOTHING)
        balance = balance + credits.get(day, NOTHING)
        walked.append(RunningBalanceDay(on=day, balance=balance))
    return AccountCashFlow(
        account_id=starting.account_id,
        name=starting.name,
        days=tuple(walked),
        low_points=_the_low_points(walked, periods=periods),
        starts_from=starting.balance,
    )


def _the_low_points(
    walked: Sequence[RunningBalanceDay], *, periods: Sequence[PayPeriod]
) -> tuple[PeriodLowPoint, ...]:
    """`FCT-R35`: each period's smallest balance and the day it falls on, in the periods' order.

    A period's low point is read over the days *it* holds, so a line that keeps falling into the
    next period does not move this one's figure; the earliest day wins a tie, so two reads of one
    line put the same date on the same amount (`FCT-R38`).
    """
    low_points: list[PeriodLowPoint] = []
    for period in periods:
        held = [one for one in walked if period.first_day <= one.on <= period.last_day]
        if not held:
            continue
        lowest = min(held, key=lambda one: (one.balance.minor_units, one.on))
        low_points.append(PeriodLowPoint(period=period, on=lowest.on, amount=lowest.balance))
    return tuple(low_points)


def _the_spending_of_each_day(
    *,
    horizon: Horizon,
    days: Sequence[date],
    projected_by_month: Mapping[YearMonth, ProjectedAmount],
) -> dict[date, Money]:
    """`FCT-R34`: each month's projected spending, spread over that month's own remaining days.

    The figure is the one `FCT-R16` already scaled — for the month in progress the share of its days
    that remain, and a whole month for a month that has not begun — and `FCT-R23`'s leftover rule is
    applied a day at a time here, so the days of a month come to exactly the month's own figure
    (`FCT-S31`'s 368.00 over sixteen days of 23.00).
    """
    spending: dict[date, Money] = {}
    for period in horizon.periods:
        in_the_month = [one for one in days if period.month.contains(one)]
        if not in_the_month:
            continue
        amounts = spread_over_the_days(
            projected_by_month[period.month].spending, days=len(in_the_month)
        )
        spending.update(dict(zip(in_the_month, amounts, strict=True)))
    return spending


def _the_income_on_its_own_dates(
    *,
    schedule: PaySchedule | None,
    days: Sequence[date],
    projected_by_month: Mapping[YearMonth, ProjectedAmount],
) -> dict[date, Money]:
    """`FCT-R34`: each projected income on its own date, from the schedule of `FCT-R32`.

    A month's projected income is split over the schedule's dates in it, the leftover on the last of
    them (`FCT-R23`); a month the schedule holds no date in carries its income to the next date the
    line covers, so a quarterly or annual pay arrives whole rather than in three pieces. Nothing is
    credited without a date: the reading this module takes is written out in its own docstring.
    """
    if schedule is None or not days:
        return {}
    dates = schedule.dates_between(first=days[0], last=days[-1])
    credits: dict[date, Money] = {}
    carried = NOTHING
    for month in _the_months_of(days):
        in_the_month = [one for one in dates if YearMonth.from_date(one) == month]
        amount = projected_by_month[month].income + carried
        if not in_the_month:
            carried = amount
            continue
        amounts = spread_over_the_days(amount, days=len(in_the_month))
        credits.update(dict(zip(in_the_month, amounts, strict=True)))
        carried = NOTHING
    return credits


def _the_bills_by_account_and_day(
    *, days: Sequence[date], committed: Sequence[CommittedAmount]
) -> tuple[dict[str, dict[date, Money]], int]:
    """`FCT-R34`, `FCT-R36`: each bill on its own due date in its account, and the ones left out.

    A bill with no account is in no line and is counted instead (`FCT-R36`); a bill whose date has
    gone by and is still unpaid comes off the first day the line has, because `FCT-R11` counts it in
    the current month and its money has not left yet. Two bills due on one day in one account are
    one amount on that day, because a line is one figure a day rather than one row per bill.
    """
    by_account: dict[str, dict[date, Money]] = {}
    without_an_account: set[str] = set()
    for period in committed:
        for one in period.occurrences:
            if one.account_id is None:
                without_an_account.add(one.bill_id)
                continue
            if one.due_date > days[-1]:
                continue
            on = max(one.due_date, days[0])
            held = by_account.setdefault(one.account_id, {})
            held[on] = held.get(on, NOTHING) + one.amount
    return by_account, len(without_an_account)


def _the_months_of(days: Iterable[date]) -> tuple[YearMonth, ...]:
    """The months these days fall in, oldest first, each named once (`FCT-R01`)."""
    return tuple(dict.fromkeys(YearMonth.from_date(one) for one in days))
