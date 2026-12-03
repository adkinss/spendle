"""The whole answer to one read of a forecast: `FCT-R01`, `FCT-R26`, `FCT-R28` to `FCT-R31`.

A forecast is four periods (`FCT-R01`), each carrying the four parts a read answers with — the
period itself with its days (`FCT-R02`), the month's actual figures (`FCT-R06`), what its bills
commit (`FCT-R08`) and what its history projects (`FCT-R15`) — plus the statement `FCT-R28` asks it
to carry about itself and the freshness `FCT-R30` asks it to state. `FCT-R26` is the rule that makes
this one record rather than four: income, spending, actual, committed and projected figures are
returned for *every* period, so a caller is handed one answer rather than four that line up.

**Nothing here is added up again.** Assembling the answer is not a fifth arithmetic: the parts are
the very records the three reads of this area return (`FCT-R31`, `SPD-R36`), and the five figures
are read off them, each with the kind of figure it is (`SPD-R22`). That is what makes "one
computation, shared with the dashboard" a fact about the code rather than a promise about it.

**A month that has not begun carries no actual at all.** `FCT-R06` makes an actual figure the
current month's, so the other three periods carry `None` rather than a nought: nothing has happened
there yet, and `SPD-R25` would rather a screen drew an em dash than a zero it cannot tell from a
month that really spent nothing. That is the approved `periods.html`'s own decision.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from spendle.forecast.domain.basis import BasisStatement, the_basis_statement
from spendle.forecast.domain.committed import CommittedAmount
from spendle.forecast.domain.figures import Kind, LabelledAmount
from spendle.forecast.domain.freshness import Freshness
from spendle.forecast.domain.horizon import Horizon, Period
from spendle.forecast.domain.projected import ProjectedAmount
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import MonthTotals


@dataclass(frozen=True)
class PeriodFigures:
    """`FCT-R26`: one period of the horizon, and the four parts the answer is made of."""

    period: Period
    actual: MonthTotals | None
    committed: CommittedAmount
    projected: ProjectedAmount

    @property
    def month(self) -> YearMonth:
        """`FCT-R01`: the month this period is about."""
        return self.period.month

    @property
    def income_actual(self) -> LabelledAmount | None:
        """`FCT-R26`: what came in, or nothing for a month that has not begun."""
        if self.actual is None:
            return None
        return LabelledAmount(amount=self.actual.income, kind=Kind.ACTUAL)

    @property
    def spending_actual(self) -> LabelledAmount | None:
        """`FCT-R26`: what went out, or nothing for a month that has not begun."""
        if self.actual is None:
            return None
        return LabelledAmount(amount=self.actual.spending, kind=Kind.ACTUAL)

    @property
    def income_projected(self) -> LabelledAmount:
        """`FCT-R19`, `FCT-R26`: what the household's own history suggests will come in."""
        return LabelledAmount(amount=self.projected.income, kind=Kind.PROJECTED)

    @property
    def spending_committed(self) -> LabelledAmount:
        """`FCT-R13`, `FCT-R26`: what the bills falling due in this period commit."""
        return LabelledAmount(amount=self.committed.amount, kind=Kind.COMMITTED)

    @property
    def spending_projected(self) -> LabelledAmount:
        """`FCT-R20`, `FCT-R26`: what the household's own history suggests will go out."""
        return LabelledAmount(amount=self.projected.spending, kind=Kind.PROJECTED)


@dataclass(frozen=True)
class Forecast:
    """`FCT-R26`, `FCT-R28` to `FCT-R31`: the four periods, the statement and the freshness."""

    horizon: Horizon
    periods: tuple[PeriodFigures, ...]
    basis: BasisStatement
    freshness: Freshness

    @property
    def months(self) -> tuple[YearMonth, ...]:
        """`FCT-R01`: the four months, in the order the answer returns them."""
        return self.horizon.months

    @property
    def current(self) -> PeriodFigures:
        """`FCT-R02`: the month in progress, which is the first of the four."""
        return self.periods[0]


def the_forecast(
    *,
    horizon: Horizon,
    actual: MonthTotals | None,
    committed: Sequence[CommittedAmount],
    projected: Sequence[ProjectedAmount],
    freshness: Freshness,
) -> Forecast:
    """`FCT-R26`, `FCT-R28`: the reads of one instant, as the one answer a caller is handed.

    `committed` and `projected` answer for every month of the horizon (`FCT-R26`) and are the
    records the two reads of this area returned rather than anything worked out again; `actual` is
    the month in progress's own (`FCT-R06`), and `freshness` the sync the sync area named
    (`FCT-R30`).

    A month a read did not answer for is a broken composition rather than a household's data — the
    three reads are written for one horizon and wired together by one composition root — so the
    lookup is a plain one and a missing month is refused where it is looked up.
    """
    committed_by_month = {one.month: one for one in committed}
    projected_by_month = {one.month: one for one in projected}
    periods = tuple(
        PeriodFigures(
            period=period,
            actual=actual if period.is_in_progress else None,
            committed=committed_by_month[period.month],
            projected=projected_by_month[period.month],
        )
        for period in horizon.periods
    )
    return Forecast(
        horizon=horizon,
        periods=periods,
        basis=the_basis_statement(committed=periods[0].committed, projected=periods[0].projected),
        freshness=freshness,
    )
