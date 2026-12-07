"""What a response tells a client about a forecast: `FCT-R26` to `FCT-R31`.

The conventions are the parent spec's, and the same ones `spendle.categories.api.facts` follows:
money crosses the wire in minor units with the currency it is in (`SPD-R01`, `SPD-R07`), every
instant is written in the zone it was stored in (`SPD-R05`), and a period is the month it is about
rather than a span of dates (`SPD-R04`). What a screen *does* with a figure — the symbol, the
separators, the explicit sign (`SPD-R08`) — belongs to the screen, so no amount is sent already
formatted. The one sentence that does cross is the basis statement, because `FCT-R29` makes it the
*answer's* own words, generated from its own figures, rather than a sentence a screen assembles.

Three shapes are worth saying out loud.

**Every figure crosses with the kind of figure it is** (`SPD-R22`, `FCT-R26`). A period's income and
spending are lists of `{kind, amount_minor}`, so the three kinds are never added together silently,
and a month that has not begun has no `ACTUAL` entry at all rather than a nought (`FCT-R06`,
`SPD-R25`) — the approved `periods.html`'s own em dash, because a zero cannot be told from a month
that really spent nothing.

**The evidence crosses inside the figure it is evidence for** (`FCT-R13`, `FCT-R21`). The dates a
committed figure is the sum of, and the per-category figures a projected total was built from,
travel in the period they belong to — so a reader can take either apart without asking a second
question, which is what those two rules exist to make possible. The three figures a
`CategoryProjection` carries are the three columns the approved `projected.html` draws; they do not
add up for a month in progress, and are not meant to (`FCT-R16`).

**The freshness is the answer's own** (`FCT-R30`). The age crosses as a number of seconds beside the
two instants it is the distance between, so a screen says it in the member's own words (`SPD-R05`),
and a caller that wants the subtraction does not have to make it from a clock that has moved on.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel

from spendle.forecast.domain.basis import BasisStatement
from spendle.forecast.domain.cashflow import AccountCashFlow, CashFlow, PeriodLowPoint
from spendle.forecast.domain.figures import LabelledAmount
from spendle.forecast.domain.forecast import Forecast, PeriodFigures
from spendle.forecast.domain.freshness import Freshness
from spendle.forecast.domain.projected import CategoryProjection
from spendle.forecast.domain.schedule import PaySchedule


class FigureFacts(BaseModel):
    """`SPD-R22`, `FCT-R26`: one figure, with the kind of figure it is."""

    kind: str
    amount_minor: int


class CommittedOccurrenceFacts(BaseModel):
    """`FCT-R13`: one date a committed figure is made of.

    The bill's own description and the date's own day, so a figure can be taken apart to the rows it
    was summed from (`SPD-R22`) — which is the whole of what `FCT-R13` asks for.
    """

    bill_id: str
    description: str
    category_id: str | None
    occurrence_id: str
    due_date: str
    amount_minor: int


class CategoryProjectionFacts(BaseModel):
    """`FCT-R15`, `FCT-R21`: one category's modelled amount, and the two figures behind it.

    `average` is the months' average spending in that category and `committed` the months' average
    committed amount of it — the two the subtraction is made of (`FCT-R15`). `amount` is what is
    left of them for this period: a whole month's worth for a month that has not begun, and the days
    that remain for the month in progress (`FCT-R16`).
    """

    category_id: str
    name: str
    average_minor: int
    committed_minor: int
    amount_minor: int


class PeriodFacts(BaseModel):
    """`FCT-R01`, `FCT-R02`, `FCT-R26`: one month of the horizon, and everything it is made of.

    `income` and `spending` are `FCT-R26`'s five figures, each labelled with its kind. There is no
    committed income, because nothing commits money *into* an account: `FCT-R08`'s committed part is
    a confirmed bill falling due.
    """

    month: str
    is_in_progress: bool
    days_elapsed: int
    days_remaining: int
    income: list[FigureFacts]
    spending: list[FigureFacts]
    committed_occurrences: list[CommittedOccurrenceFacts]
    months_averaged: list[str]
    projected_spending: list[CategoryProjectionFacts]
    projected_income: list[CategoryProjectionFacts]


class BasisFacts(BaseModel):
    """`FCT-R28`, `FCT-R29`: what the forecast says about itself, and the figures it names.

    The statement is the answer's own sentence and the five facts beside it are the figures it is
    made of, so a screen draws the sentence and takes it apart in one panel (`FCT-R29`) — which is
    exactly what the approved `basis.html` draws.
    """

    statement: str
    bills_counted: int
    committed_total_minor: int
    months_averaged: list[str]
    categories_counted: int
    projected_total_minor: int


class FreshnessFacts(BaseModel):
    """`FCT-R30`, `SPD-R24`: when the household's synced data was last written, and how long ago.

    `last_successful_sync_at` and `age_seconds` are both nothing exactly when a household has never
    synced successfully (`FCT-R25`), which is a different fact from a sync that has just succeeded —
    and `read_at` is the instant this answer was taken, not the instant it is read.
    """

    last_successful_sync_at: str | None
    read_at: str
    age_seconds: int | None
    has_never_succeeded: bool
    #: `FCT-R30`, `SYN-R21`: when the daily sync is next scheduled and how long until then. Both are
    #: nothing when no connection can sync (`SYN-R26`), which a screen says as "no sync is
    #: scheduled".
    next_sync_at: str | None
    seconds_until_next_sync: int | None


class ForecastFacts(BaseModel):
    """`FCT-R01`, `FCT-R26`: the whole answer, as the one shape every caller is told in.

    `time_zone` is the household's own, which is what the days in progress are measured in
    (`SPD-R06`), and `currency` the one currency `SPD-R07` gives a household, taken from the figures
    themselves so an answer cannot name a currency its own amounts are not in.

    `cash_flow` is section 3.7's half, added by slice 8.2 with the dashboard that reads it: the same
    answer's pay schedule, periods and running balance, so the endpoint that owns a panel's figure
    really returns it (`DSH-R04`, `FCT-R31`). It is absent only where a caller asks for a forecast
    without it — the Forecast page of phase 6 does not read it — and never nought.
    """

    reference_month: str
    months: list[str]
    time_zone: str
    currency: str
    periods: list[PeriodFacts]
    basis: BasisFacts
    freshness: FreshnessFacts
    cash_flow: CashFlowFacts | None = None


def _figure(one: LabelledAmount) -> FigureFacts:
    """`SPD-R22`: one amount and the kind of figure it is, which travel together or not at all."""
    return FigureFacts(kind=one.kind.value, amount_minor=one.amount.minor_units)


def _figures(held: Sequence[LabelledAmount | None]) -> list[FigureFacts]:
    """`FCT-R06`, `FCT-R26`: the figures a side has, and nothing for a month that has not begun.

    An absent figure is left out rather than drawn as a nought (`SPD-R25`), which is how a client
    can tell "nothing has happened there yet" from "this month really came to nothing".
    """
    return [_figure(one) for one in held if one is not None]


def _occurrence_facts(period: PeriodFigures) -> list[CommittedOccurrenceFacts]:
    """`FCT-R13`: the dates behind a committed figure, in the order the answer reads them in."""
    return [
        CommittedOccurrenceFacts(
            bill_id=one.bill_id,
            description=one.description,
            category_id=one.category_id,
            occurrence_id=one.occurrence_id,
            due_date=one.due_date.isoformat(),
            amount_minor=one.amount.minor_units,
        )
        for one in period.committed.occurrences
    ]


def _projection_facts(held: Sequence[CategoryProjection]) -> list[CategoryProjectionFacts]:
    """`FCT-R21`: the per-category figures a total was built from, noughts and all."""
    return [
        CategoryProjectionFacts(
            category_id=one.category_id,
            name=one.name,
            average_minor=one.average.minor_units,
            committed_minor=one.committed.minor_units,
            amount_minor=one.amount.minor_units,
        )
        for one in held
    ]


def _period_facts(period: PeriodFigures) -> PeriodFacts:
    """`FCT-R01`, `FCT-R26`: one period, with its days, its figures and the evidence behind them."""
    return PeriodFacts(
        month=str(period.month),
        is_in_progress=period.period.is_in_progress,
        days_elapsed=period.period.days_elapsed,
        days_remaining=period.period.days_remaining,
        income=_figures([period.income_actual, period.income_projected]),
        spending=_figures(
            [period.spending_actual, period.spending_committed, period.spending_projected]
        ),
        committed_occurrences=_occurrence_facts(period),
        months_averaged=[str(one) for one in period.projected.months_used],
        projected_spending=_projection_facts(period.projected.categories),
        projected_income=_projection_facts(period.projected.income_categories),
    )


def _basis_facts(statement: BasisStatement) -> BasisFacts:
    """`FCT-R28`, `FCT-R29`: the statement as the answer generated it, and the figures it names."""
    return BasisFacts(
        statement=statement.as_words(),
        bills_counted=statement.bills_counted,
        committed_total_minor=statement.committed_total.minor_units,
        months_averaged=[str(one) for one in statement.months_averaged],
        categories_counted=statement.categories_counted,
        projected_total_minor=statement.projected_total.minor_units,
    )


def _freshness_facts(freshness: Freshness) -> FreshnessFacts:
    """`FCT-R30`: the sync and its age, with an age of nothing for a household that never synced."""
    age = freshness.age
    last_sync = freshness.last_successful_sync_at
    next_sync = freshness.next_sync_at
    until = freshness.until_next_sync
    return FreshnessFacts(
        last_successful_sync_at=None if last_sync is None else last_sync.isoformat(),
        read_at=freshness.read_at.isoformat(),
        age_seconds=None if age is None else int(age.total_seconds()),
        has_never_succeeded=freshness.has_never_succeeded,
        next_sync_at=None if next_sync is None else next_sync.isoformat(),
        seconds_until_next_sync=None if until is None else int(until.total_seconds()),
    )


class RunningBalanceDayFacts(BaseModel):
    """`FCT-R34`: one day of one account's balance, after that day's own movements."""

    on: str
    balance_minor: int


class LowPointFacts(BaseModel):
    """`FCT-R35`: one pay period's smallest balance, the day it falls on and its own period."""

    period_opens_on: str
    period_last_day: str
    is_in_progress: bool
    on: str
    amount_minor: int
    is_shortfall: bool


class AccountLineFacts(BaseModel):
    """`FCT-R34`, `DSH-R24`: one account's running balance, and the balance it starts from."""

    account_id: str
    name: str
    starts_from_minor: int | None
    days: list[RunningBalanceDayFacts]
    low_points: list[LowPointFacts]


class PayScheduleFacts(BaseModel):
    """`FCT-R32`: the anchor and the cadence the household's income is read to arrive on."""

    account_id: str
    cadence: str
    anchor: str
    next_income_date: str
    day: int | None


class PayPeriodFacts(BaseModel):
    """`FCT-R33`: one pay period, which is a span of days rather than a month."""

    opens_on: str
    last_day: str
    is_in_progress: bool


class CashFlowFacts(BaseModel):
    """`FCT-R32` to `FCT-R38`: the pay schedule, the periods and every account's own line.

    `has_a_pay_schedule` is the fact `DSH-R28` turns on: a household whose history holds no regular
    income has no schedule and no periods, which is said rather than answered with a calendar month.
    """

    has_a_pay_schedule: bool
    schedule: PayScheduleFacts | None
    periods: list[PayPeriodFacts]
    accounts: list[AccountLineFacts]
    bills_without_an_account: int
    starts_on: str
    ends_on: str


def _schedule_facts(schedule: PaySchedule) -> PayScheduleFacts:
    """`FCT-R32`: the schedule as the answer read it, anchor and cadence included."""
    return PayScheduleFacts(
        account_id=schedule.account_id,
        cadence=schedule.cadence.value,
        anchor=schedule.anchor.isoformat(),
        next_income_date=schedule.next_income_date.isoformat(),
        day=schedule.day,
    )


def _low_point_facts(one: PeriodLowPoint) -> LowPointFacts:
    """`FCT-R35`: one period's low point, with the dates it is measured over."""
    return LowPointFacts(
        period_opens_on=one.period.first_day.isoformat(),
        period_last_day=one.period.last_day.isoformat(),
        is_in_progress=one.period.is_in_progress,
        on=one.on.isoformat(),
        amount_minor=one.amount.minor_units,
        is_shortfall=one.is_shortfall,
    )


def _line_facts(line: AccountCashFlow) -> AccountLineFacts:
    """`FCT-R34`: one account's days and low points, in the order the answer walked them."""
    return AccountLineFacts(
        account_id=line.account_id,
        name=line.name,
        starts_from_minor=None if line.starts_from is None else line.starts_from.minor_units,
        days=[
            RunningBalanceDayFacts(on=one.on.isoformat(), balance_minor=one.balance.minor_units)
            for one in line.days
        ],
        low_points=[_low_point_facts(one) for one in line.low_points],
    )


def cash_flow_facts(answer: CashFlow) -> CashFlowFacts:
    """`FCT-R32` to `FCT-R38`: section 3.7's answer, as a client is told about it.

    It is the forecast's own answer and crosses in the same response, because a panel's figures and
    the endpoint that owns them must be one computation (`DSH-R04`, `FCT-R31`, `SPD-R36`) — so the
    dashboard's Cash Flow and Running Balance panels read these very numbers rather than a second
    arithmetic of their own.
    """
    return CashFlowFacts(
        has_a_pay_schedule=answer.schedule is not None,
        schedule=None if answer.schedule is None else _schedule_facts(answer.schedule),
        periods=[
            PayPeriodFacts(
                opens_on=one.first_day.isoformat(),
                last_day=one.last_day.isoformat(),
                is_in_progress=one.is_in_progress,
            )
            for one in answer.periods
        ],
        accounts=[_line_facts(one) for one in answer.accounts],
        bills_without_an_account=answer.bills_without_an_account,
        starts_on=answer.starts_on.isoformat(),
        ends_on=answer.ends_on.isoformat(),
    )


def forecast_facts(
    answer: Forecast, *, time_zone: str, cash_flow: CashFlow | None = None
) -> ForecastFacts:
    """`FCT-R26` to `FCT-R31`: one read of a forecast, as a client is told about it.

    `time_zone` is the viewer's own, which is the household's (`SPD-R07`), and it is the one fact
    here the answer does not carry: the horizon was worked out in it (`FCT-R02`) and every figure is
    in it, but a period is a month rather than an instant, so the zone a client is told about is the
    one the request was answered in.

    `cash_flow` is section 3.7's records, carried whole when a caller has them (`FCT-R32` to `R38`)
    and left out when it has not: the route that serves the answer reads them, because
    `DSH-R04` makes a panel's figure equal what the endpoint that owns it returns.
    """
    return ForecastFacts(
        reference_month=str(answer.horizon.reference_month),
        months=[str(one) for one in answer.months],
        time_zone=time_zone,
        currency=answer.current.projected.spending.currency.value,
        periods=[_period_facts(one) for one in answer.periods],
        basis=_basis_facts(answer.basis),
        freshness=_freshness_facts(answer.freshness),
        cash_flow=None if cash_flow is None else cash_flow_facts(cash_flow),
    )
