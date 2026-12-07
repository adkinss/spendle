"""What a response tells a client about a panel, and about the month control: the wrapper of `D17`.

The conventions are the parent spec's and the same ones every other area's facts follow: money
crosses
the wire in minor units with the currency it is in (`SPD-R01`, `SPD-R07`), a day is written as a
date
and a month as the month it is (`SPD-R04`), an instant as the instant it was stored (`SPD-R05`), and
no
amount is sent already formatted, because the symbol, the separators and the explicit sign belong to
the
screen (`SPD-R08`).

**One wrapper, seven sets of figures, and the figures are the owning area's own.** Every panel
answers
`{panel, month, kind, sources, figures, freshness, stale, partial, comparison, stopped_reporting}`:
the panel's name, the month its figures
are about (nothing for the two panels that are about now), the endpoint the figures came from
(`DSH-R04`), the figures themselves, the freshness of the synced input with the states that are
holding
a refresh back (`DSH-R03`, `SPD-R24`), why they are stale if they are (`DSH-R22`, `DSH-R12`) and why
they are incomplete for this viewer (`DSH-R12`). What is *inside* `figures` is that panel's own
shape,
because it is the record the owning area answered with — a month's two sides, a month category by
category, the five figures of one month of the forecast, the pay period's low point, the days of one
running balance, the two halves of the chart, or the next thirty days.

**`stale` and `partial` are words rather than prose, and the sentences are the screen's.** A client
draws "These figures are stale. The last successful sync was …" from `stale`, the two instants and
the age (`DSH-R22`), and the sentences of the approved `stale.html` from `partial` — which keeps a
panel's wording in one place rather than two areas inventing a sentence each.

**And a tile says what kind of figure it is, in the same voice** (`DSH-R02`, `DSH-S03`): `kind` is
`ACTUAL`, `ACTUAL_COMMITTED_PROJECTED` or `PROJECTION` on the three tiles and nothing on the four
panels that are no tile, and the words under a tile are the screen's own (`spendle.dashboard.domain
.panels.FigureKind`). The control is told the same way: which month is shown and the thirteen months
it offers, as months rather than as a sentence about them.
"""

from __future__ import annotations

from pydantic import BaseModel

from spendle.dashboard.domain.comparison import Comparison
from spendle.dashboard.domain.freshness import Freshness
from spendle.dashboard.domain.months import MonthControl
from spendle.dashboard.domain.panels import (
    ChartFigures,
    Panel,
    PanelFigures,
    UpcomingFigures,
)
from spendle.shared.domain.above_usual import AboveItsUsual
from spendle.shared.domain.forecast_figures import (
    BalanceFigures,
    CashFlowFigures,
    MonthFigures,
)
from spendle.shared.domain.syncing import StoppedReporting
from spendle.shared.domain.totals import CategoryAmount, MonthCategories, MonthTotals


class FreshnessFacts(BaseModel):
    """`DSH-R03`, `SPD-R24`: when the household's synced data was last written, and how long ago.

    `last_successful_sync_at` and `age_seconds` are both nothing exactly when a household has never
    synced successfully (`DSH-R12`), and `states_that_cannot_refresh` names why a household that
    *has*
    synced is not being refreshed — the state words of `SYN-R26`, never a connection's name
    (`DSH-S24`).
    """

    last_successful_sync_at: str | None
    read_at: str
    age_seconds: int | None
    has_never_succeeded: bool
    states_that_cannot_refresh: list[str]


class MonthTotalsFacts(BaseModel):
    """`CAT-R29`, `CAT-R31`: one month's spending and income, in minor units.

    `spending_minor` is negative and `net_minor` is that figure added to the income, so the three
    are one answer rather than a screen doing the subtraction (`SPD-R03`, `DSH-R02`) — and it is the
    same reading as the accounts area's own month (`ACC-R38`). `counted` is `CAT-R32`'s count of the
    rows the figures cover, which is how a screen tells a month nothing happened in from a month
    that really came to nothing (`SPD-R25`, `DSH-R21`).
    """

    month: str
    counted: int
    spending_minor: int
    income_minor: int
    net_minor: int
    #: `CAT-R33`, `DSH-R13`: money in with no category, which is in neither side and not in the net.
    uncategorized_income_minor: int


class CategoryAmountFacts(BaseModel):
    """`CAT-R29`, `CAT-R31`: one category's figure for a month."""

    category_id: str
    name: str
    amount_minor: int


class MonthCategoriesFacts(BaseModel):
    """`CAT-R29`, `CAT-R33`: one month taken apart, with the money no category holds beside it."""

    month: str
    counted: int
    spending: list[CategoryAmountFacts]
    income: list[CategoryAmountFacts]
    uncategorized_minor: int


class MonthFiguresFacts(BaseModel):
    """`FCT-R26`, `DSH-R14`: one month of the horizon, with the five figures it is made of.

    A figure that does not exist is absent rather than nought: a month that has not begun has no
    actual (`FCT-R06`, `SPD-R25`), and nothing commits money into an account (`FCT-R08`).
    """

    month: str
    income_actual_minor: int | None
    income_projected_minor: int
    spending_actual_minor: int | None
    spending_committed_minor: int
    spending_projected_minor: int
    has_enough_history_to_project_from: bool


class DayBalanceFacts(BaseModel):
    """`FCT-R34`: one day of a running balance."""

    on: str
    balance_minor: int


class CashFlowFacts(BaseModel):
    """`DSH-R24`, `DSH-R25`: the pay period in progress, its low point and the account it is
    over."""

    has_a_pay_schedule: bool
    period_first_day: str | None
    period_last_day: str | None
    next_pay_day: str | None
    low_point_on: str | None
    low_point_minor: int | None
    is_shortfall: bool
    account_id: str | None
    account_name: str | None
    balance_it_starts_from_minor: int | None
    has_enough_history_to_project_from: bool
    bills_without_an_account: int


class BalanceFacts(BaseModel):
    """`DSH-R27`, `FCT-R34`: one account's running balance, day by day, with the span it covers."""

    account_id: str | None
    account_name: str | None
    starts_on: str | None
    ends_on: str | None
    days: list[DayBalanceFacts]
    has_no_balance: bool
    has_a_pay_schedule: bool
    has_enough_history_to_project_from: bool


class ChartFacts(BaseModel):
    """`DSH-R16`: the months of actual spending behind the shown month, and the forecast's own."""

    month: str
    history: list[MonthTotalsFacts]
    forecast: list[MonthFiguresFacts]


class UpcomingBillFacts(BaseModel):
    """`BIL-R33`, `DSH-R19`: one date in the next thirty days, with its state and the bill's
    account.

    The account crosses as its id rather than its name, because a bill's account is `BIL-R10`'s own
    optional id and the name belongs to the accounts area — a screen that draws the name reads it
    from
    the accounts endpoint it already reads.
    """

    bill_id: str
    description: str
    occurrence_id: str
    due_date: str
    amount_minor: int
    state: str
    state_text: str
    account_id: str | None


class UpcomingFacts(BaseModel):
    """`DSH-R19`: the next thirty days, in date order, each with the bill that holds it."""

    bills: list[UpcomingBillFacts]


class ComparisonFacts(BaseModel):
    """`DSH-R13`, `DSH-S14`: the month before, its income, the change and the percentage.

    Four facts, so the screen draws its comparison line without working anything out: which month it
    compared with, that month's own income, this month's signed change from it and the change as
    tenths of one per cent — which is nothing where the month before earned nothing to be a share of
    (`SPD-R25`). A panel with nothing to compare with sends nothing here, not noughts.
    """

    month: str
    income_minor: int
    change_minor: int
    in_tenths_of_a_percent: int | None


class StoppedReportingFacts(BaseModel):
    """`DSH-R12`, `SYN-R45`: an account a stopped source left out, and when it last named it.

    The account crosses as its id, because a name belongs to the accounts area and a screen draws it
    from the endpoint it already reads — and only accounts this viewer may read reach the answer at
    all (`ACC-R09`), so nothing here can hint that another account exists (`DSH-R11`, `SPD-R12`).
    The instant is the source's last word on the account, which is what the sentence names.
    """

    account_id: str
    last_reported_at: str


class AboveItsUsualFacts(BaseModel):
    """`INS-R17`, `DSH-R10`, `DSH-R20`: a category row past the household's own usual.

    The category crosses as its id, because that is what a row of this panel is keyed by and what
    the screen marks its own row with — the name is already in that row, and a second one here
    could disagree with it. The three figures are the rule's own: the baseline it averaged, how
    far past it the month has gone and that distance as a whole per cent of the baseline.
    """

    category_id: str
    usual_minor: int
    excess_minor: int
    in_whole_percent: int


class PanelFacts(BaseModel):
    """`D17`, `DSH-R04`: the one wrapper every panel answers in."""

    panel: str
    month: str | None
    kind: str | None
    sources: list[str]
    figures: (
        MonthTotalsFacts
        | MonthCategoriesFacts
        | MonthFiguresFacts
        | CashFlowFacts
        | BalanceFacts
        | ChartFacts
        | UpcomingFacts
    )
    freshness: FreshnessFacts
    stale: str | None
    partial: list[str]
    #: `DSH-R13`: the month before and this month's change from it, on the income panel alone, and
    #: nothing on the six panels `DSH-R13` asks no comparison of.
    comparison: ComparisonFacts | None
    #: `DSH-R12`, `SYN-R45`: the accounts a stopped source left out — the facts behind the
    #: `A_SOURCE_STOPPED_REPORTING` word of `partial` — and empty on a panel whose figures are
    #: whole.
    stopped_reporting: list[StoppedReportingFacts]
    #: `DSH-R10`, `DSH-R20`, `INS-R17`: the panel's own rows that are past the household's usual,
    #: each with the baseline it is above — empty on the six panels that draw no category, and on
    #: the seventh whenever no row is above its usual or the month is not the one in progress.
    over_usual: list[AboveItsUsualFacts]


def _freshness_facts(freshness: Freshness) -> FreshnessFacts:
    """`DSH-R03`: the sync and its age, with an age of nothing for a household that never synced."""
    age = freshness.age
    last_sync = freshness.last_successful_sync_at
    return FreshnessFacts(
        last_successful_sync_at=None if last_sync is None else last_sync.isoformat(),
        read_at=freshness.read_at.isoformat(),
        age_seconds=None if age is None else int(age.total_seconds()),
        has_never_succeeded=freshness.has_never_succeeded,
        states_that_cannot_refresh=list(freshness.states_that_cannot_refresh),
    )


def _month_totals_facts(one: MonthTotals) -> MonthTotalsFacts:
    """`CAT-R29`, `CAT-R31`, `DSH-R02`: a month's two sides and the net over them, as answered."""
    return MonthTotalsFacts(
        month=str(one.month),
        counted=one.counted,
        spending_minor=one.spending.minor_units,
        income_minor=one.income.minor_units,
        net_minor=one.net.minor_units,
        uncategorized_income_minor=one.uncategorized_income.minor_units,
    )


def _category_amounts(held: tuple[CategoryAmount, ...]) -> list[CategoryAmountFacts]:
    """`CAT-R29`: one month's per-category figures, in the set's own order."""
    return [
        CategoryAmountFacts(
            category_id=one.category_id,
            name=one.name,
            amount_minor=one.amount.minor_units,
        )
        for one in held
    ]


def _month_categories_facts(one: MonthCategories) -> MonthCategoriesFacts:
    """`CAT-R29`, `CAT-R33`: a month taken apart, with the money no category holds beside the
    rows."""
    return MonthCategoriesFacts(
        month=str(one.month),
        counted=one.counted,
        spending=_category_amounts(one.spending),
        income=_category_amounts(one.income),
        uncategorized_minor=one.uncategorized.minor_units,
    )


def _month_figures_facts(one: MonthFigures) -> MonthFiguresFacts:
    """`FCT-R26`: one month's five figures, each absent exactly where the spec leaves it absent."""
    return MonthFiguresFacts(
        month=str(one.month),
        income_actual_minor=None if one.income_actual is None else one.income_actual.minor_units,
        income_projected_minor=one.income_projected.minor_units,
        spending_actual_minor=(
            None if one.spending_actual is None else one.spending_actual.minor_units
        ),
        spending_committed_minor=one.spending_committed.minor_units,
        spending_projected_minor=one.spending_projected.minor_units,
        has_enough_history_to_project_from=one.has_enough_history_to_project_from,
    )


def _cash_flow_facts(one: CashFlowFigures) -> CashFlowFacts:
    """`DSH-R24`, `DSH-R25`: the period, the low point and the account, each as it was answered."""
    return CashFlowFacts(
        has_a_pay_schedule=one.has_a_pay_schedule,
        period_first_day=None if one.period_first_day is None else one.period_first_day.isoformat(),
        period_last_day=None if one.period_last_day is None else one.period_last_day.isoformat(),
        next_pay_day=None if one.next_pay_day is None else one.next_pay_day.isoformat(),
        low_point_on=None if one.low_point_on is None else one.low_point_on.isoformat(),
        low_point_minor=None if one.low_point is None else one.low_point.minor_units,
        is_shortfall=one.is_shortfall,
        account_id=one.account_id,
        account_name=one.account_name,
        balance_it_starts_from_minor=(
            None if one.balance_it_starts_from is None else one.balance_it_starts_from.minor_units
        ),
        has_enough_history_to_project_from=one.has_enough_history_to_project_from,
        bills_without_an_account=one.bills_without_an_account,
    )


def _balance_facts(one: BalanceFigures) -> BalanceFacts:
    """`DSH-R27`: the days of one line, in the forecast's own order and figures."""
    return BalanceFacts(
        account_id=one.account_id,
        account_name=one.account_name,
        starts_on=None if one.starts_on is None else one.starts_on.isoformat(),
        ends_on=None if one.ends_on is None else one.ends_on.isoformat(),
        days=[
            DayBalanceFacts(on=day.on.isoformat(), balance_minor=day.balance.minor_units)
            for day in one.days
        ],
        has_no_balance=one.has_no_balance,
        has_a_pay_schedule=one.has_a_pay_schedule,
        has_enough_history_to_project_from=one.has_enough_history_to_project_from,
    )


def _chart_facts(one: ChartFigures) -> ChartFacts:
    """`DSH-R16`: the two halves of the chart, each as the area that owns it answered it."""
    return ChartFacts(
        month=str(one.month),
        history=[_month_totals_facts(month) for month in one.history],
        forecast=[_month_figures_facts(month) for month in one.forecast],
    )


def _upcoming_facts(one: UpcomingFigures) -> UpcomingFacts:
    """`DSH-R19`: the next thirty days, each date with the five facts `BIL-R33` asks for."""
    return UpcomingFacts(
        bills=[
            UpcomingBillFacts(
                bill_id=bill.bill_id,
                description=bill.description,
                occurrence_id=bill.occurrence_id,
                due_date=bill.due_date.isoformat(),
                amount_minor=bill.amount.minor_units,
                state=bill.state,
                state_text=bill.state_text,
                account_id=bill.account_id,
            )
            for bill in one.bills
        ]
    )


def _the_figures(
    held: PanelFigures,
) -> (
    MonthTotalsFacts
    | MonthCategoriesFacts
    | MonthFiguresFacts
    | CashFlowFacts
    | BalanceFacts
    | ChartFacts
    | UpcomingFacts
):
    """`DSH-R04`: the record an owning area answered with, told to a client in its own shape."""
    if isinstance(held, MonthTotals):
        return _month_totals_facts(held)
    if isinstance(held, MonthCategories):
        return _month_categories_facts(held)
    if isinstance(held, MonthFigures):
        return _month_figures_facts(held)
    if isinstance(held, CashFlowFigures):
        return _cash_flow_facts(held)
    if isinstance(held, BalanceFigures):
        return _balance_facts(held)
    if isinstance(held, ChartFigures):
        return _chart_facts(held)
    return _upcoming_facts(held)


def panel_facts(panel: Panel) -> PanelFacts:
    """`D17`, `DSH-R04`, `DSH-R22`: one panel, as a client is told about it."""
    return PanelFacts(
        panel=panel.name.value,
        month=None if panel.month is None else str(panel.month),
        kind=None if panel.kind is None else panel.kind.value,
        sources=list(panel.name.sources),
        figures=_the_figures(panel.figures),
        freshness=_freshness_facts(panel.freshness),
        stale=None if panel.stale is None else panel.stale.value,
        partial=[one.value for one in panel.partial],
        comparison=None if panel.comparison is None else _comparison_facts(panel.comparison),
        stopped_reporting=[_stopped_reporting_facts(one) for one in panel.stopped_reporting],
        over_usual=[_above_its_usual_facts(one) for one in panel.over_usual],
    )


def _comparison_facts(one: Comparison) -> ComparisonFacts:
    """`DSH-R13`: the comparison as the approved line draws it, each figure the record's own."""
    return ComparisonFacts(
        month=str(one.month),
        income_minor=one.income.minor_units,
        change_minor=one.change.minor_units,
        in_tenths_of_a_percent=one.in_tenths_of_a_percent,
    )


def _stopped_reporting_facts(one: StoppedReporting) -> StoppedReportingFacts:
    """`DSH-R12`: one account a stopped source left out, as the sentence names it."""
    return StoppedReportingFacts(
        account_id=one.account_id, last_reported_at=one.last_reported_at.isoformat()
    )


def _above_its_usual_facts(one: AboveItsUsual) -> AboveItsUsualFacts:
    """`INS-R17`, `DSH-R10`: one category past its usual, each figure the rule's own."""
    return AboveItsUsualFacts(
        category_id=one.category_id,
        usual_minor=one.usual.minor_units,
        excess_minor=one.excess.minor_units,
        in_whole_percent=one.in_whole_percent,
    )


class MonthControlFacts(BaseModel):
    """`DSH-R01`, `DSH-R02`: the month a screen is showing, and the thirteen months it may show.

    `selected` is the month the request named or the current one, `current` is the month the
    household is in — the two are the same until a member chooses another — and `offered` is the
    control's own thirteen, oldest first, which `DSH-R02` makes the current month's twelve back and
    never a month later than this one.
    """

    selected: str
    current: str
    offered: list[str]


def month_control_facts(control: MonthControl) -> MonthControlFacts:
    """`DSH-S02`: the control as the approved chips are drawn from it."""
    return MonthControlFacts(
        selected=str(control.selected),
        current=str(control.current),
        offered=[str(one) for one in control.offered],
    )
