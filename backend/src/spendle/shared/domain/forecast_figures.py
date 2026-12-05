"""What the dashboard's panels read from a forecast, crossed from the forecast area: `DSH-R14`,
`R24`, `R27`.

Slice 8.2 makes the dashboard's panels seven routes, and five of the seven show a figure the
forecast
area computed: the month's spending (`DSH-R14`), the pay period's low point (`DSH-R24`), the running
balance as a line of its own (`DSH-R27`), the chart's forecast months (`DSH-R16`) and the pay days
the
schedule names. The arithmetic and its guarantees are `006`'s (`FCT-R26`, `R31`, `R32` to `R38`) and
the
dashboard may not read another area's domain for it (`PLAN.md` section 3) — so what crosses is this
module's records, here for the reason `spendle.shared.domain.totals` and
`spendle.shared.domain.commitments` are here: both areas name them.

**These are selections of the answer, never a second reading of it.** `MonthFigures` is one period
of
`FCT-R26` with its five figures and nothing worked out again; `CashFlowFigures` is the period in
progress and its low point as `FCT-R33` and `FCT-R35` returned them; `BalanceFigures` is one
account's
days, exactly as `FCT-R34` walked them. No amount here is added up, scaled or spread — a panel that
did
that itself would be the fifth arithmetic `SPD-R36` forbids, and the reason the figures are read off
the
forecast's own records rather than reconstructed from the rows behind them.

**The three kinds stay apart.** A month carries its actual, its committed and its projected figure
separately (`FCT-R06`, `FCT-R08`, `FCT-R15`) and each is absent only where the spec says so: a month
that has not begun has no actual (`SPD-R25`), and nothing commits money *into* an account, so income
has no committed figure at all (`FCT-R08`).

**One decision is the forecast's and travels as its answer rather than as a rule.** Whether there
was
enough history to model a projection from is `FCT-R15`'s three months read through `FCT-R18`, and
the
dashboard's "too little history" (`DSH-R12`) is that same fact — so the field is decided by the area
that owns the rule and the panel reports it rather than re-deriving it from a count.

**A running balance may be nothing at all.** `FCT-R25` keeps an account no source has reported a
balance for out of the figures rather than starting it at nought, so `BalanceFigures.days` is empty
and `has_no_balance` is true, and a household between pay periods has no period in progress to point
at. Nothing here is a nought standing in for a figure nobody reported.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth


@dataclass(frozen=True)
class MonthFigures:
    """`FCT-R26`, `DSH-R14`, `DSH-R16`: one month of the horizon, as a panel reads it.

    The five figures `FCT-R26` returns for a period, each with the kind of figure it is decided by
    which field it is in rather than by a label a reader has to trust: `income_actual` and
    `spending_actual` are the month's own (`FCT-R06`), `spending_committed` is what its bills commit
    (`FCT-R08`) and the two `_projected` figures are what the household's history suggests
    (`FCT-R15`, `FCT-R19`).
    """

    month: YearMonth
    income_actual: Money | None
    income_projected: Money
    spending_actual: Money | None
    spending_committed: Money
    spending_projected: Money
    #: `FCT-R15`, `FCT-R18`, `DSH-R12`: whether the projection had the three complete months to
    #: model from, decided by the area that owns the rule.
    has_enough_history_to_project_from: bool


@dataclass(frozen=True)
class DayBalance:
    """`FCT-R34`: one day of a running balance, after that day's own movements."""

    on: date
    balance: Money


@dataclass(frozen=True)
class CashFlowFigures:
    """`DSH-R24`, `DSH-R25`, `FCT-R33`, `FCT-R35`: the pay period in progress, and its low point.

    The panel names the period it covers and the account it draws (`DSH-R25`), so the four parts of
    the period, the low point with its day and its sign, and the account all travel together. A
    household whose history holds no regular income has no period and no low point
    (`FCT-R32`, `DSH-R28`), which is `has_a_pay_schedule` being false rather than a period invented
    from the calendar month — and the balance and the bills it does know are still here.
    """

    has_a_pay_schedule: bool
    period_first_day: date | None
    period_last_day: date | None
    next_pay_day: date | None
    low_point_on: date | None
    low_point: Money | None
    is_shortfall: bool
    account_id: str | None
    account_name: str | None
    #: `DSH-R24`: the balance the account's line starts from — its balance at the reference date
    #: (`ACC-R14`, `ACC-R15`) — or nothing when no source has reported one.
    balance_it_starts_from: Money | None
    has_enough_history_to_project_from: bool
    #: `FCT-R36`: how many bills were left out of every line for having no account.
    bills_without_an_account: int


@dataclass(frozen=True)
class BalanceFigures:
    """`DSH-R27`, `FCT-R34`: one account's running balance over the horizon, day by day.

    The account whose line a panel draws is the one the pay schedule credits, because that is the
    account whose balance the periods are about (`FCT-R32`, `FCT-R34`). When the household has no
    schedule, or the account has no balance to start from, the line is empty and the panel says so
    rather than drawing nought as a fact (`FCT-R25`, `DSH-R28`).
    """

    account_id: str | None
    account_name: str | None
    starts_on: date | None
    ends_on: date | None
    days: tuple[DayBalance, ...]
    has_a_pay_schedule: bool
    has_enough_history_to_project_from: bool

    @property
    def has_no_balance(self) -> bool:
        """`FCT-R25`: whether no source has reported a balance, so there is no line to draw."""
        return not self.days
