"""The seven panels, and the one wrapper each of their routes answers in: `DSH-R04`, `R05`, `R12`.

`DSH-R04` makes every figure a panel shows come from the endpoint that owns it, and decision **D17**
makes that one route per panel — `income`, `spend`, `cashflow`, `balance`, `chart`, `bills`,
`categories` — each answering the same wrapper: the panel's figures, the endpoint they came from,
the
freshness of the synced input, whether it is stale and, when it is, why it is partial. Seven rather
than one combined answer because `DSH-S06` and `S07` speak of *a panel whose endpoint* fails or
answers
late, and one route each is the only shape in which a panel really loads, fails and times out alone.

**The sources are named as the addresses a client already reads** (`DSH-R04`): the categories area's
`GET /api/categories/totals` is `CAT-R34`'s one computation of a month, `GET /api/forecast` is the
forecast's one answer (`FCT-R26`, `FCT-R31`) with the running balance this phase added to it (`R32`
to
`R38`), and `GET /api/bills/upcoming` is `BIL-R33`'s next thirty days. The chart is the one panel
whose
figures come from two of them, which is why the field is a list and not a single address: its
history is
the categories area's monthly totals (`CAT-R34`) and its forecast months are the forecast's own
(`FCT-R26`).

**Every panel but one rests on synced data.** A bill's due dates are the household's own rows and a
sync
cannot age them, so the Upcoming Bills panel has nothing to be stale about (`DSH-R22`); the other
six
draw money a bank reported and go stale with it.

**And the wrapper is careful about a month.** `DSH-R01` makes the screen open on the current month
in
the household's own zone, so a route that is asked for no month answers about that one — while the
panels that are about *now* whatever month is shown (the balance line and the next thirty days)
carry no
month at all rather than one they ignored.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from spendle.dashboard.domain.comparison import Comparison
from spendle.dashboard.domain.freshness import Freshness, StaleReason
from spendle.shared.domain.above_usual import AboveItsUsual
from spendle.shared.domain.forecast_figures import (
    BalanceFigures,
    CashFlowFigures,
    MonthFigures,
)
from spendle.shared.domain.syncing import StoppedReporting
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import MonthCategories, MonthTotals
from spendle.shared.domain.upcoming import UpcomingBill

#: `D17`, `DSH-R04`: the addresses every panel's figures come from, named once.
CATEGORY_TOTALS_PATH = "/api/categories/totals"
FORECAST_PATH = "/api/forecast"
UPCOMING_BILLS_PATH = "/api/bills/upcoming"
#: `DSH-R10`, `INS-R17`: the address of the area that owns the one fact a panel is *told* rather
#: than computing — whether a category is above the household's own usual. Written here, not
#: imported, because an area does not reach into another's layers (`PLAN.md` section 3), which is
#: why the three above are written here too.
INSIGHTS_PATH = "/api/insights"
#: `D17`: the address each panel hangs under, one route per panel.
PANELS_PATH = "/api/dashboard/panels"


class PanelName(StrEnum):
    """`DSH-R13` to `DSH-R20`, `D17`: the seven panels, named as their routes are."""

    INCOME = "income"
    SPEND = "spend"
    CASH_FLOW = "cashflow"
    BALANCE = "balance"
    CHART = "chart"
    BILLS = "bills"
    CATEGORIES = "categories"

    @property
    def path(self) -> str:
        """`D17`: this panel's own route, which no other panel's failure can blank."""
        return f"{PANELS_PATH}/{self.value}"

    @property
    def sources(self) -> tuple[str, ...]:
        """`DSH-R04`: the endpoint the figures came from, named as a client can read it.

        The chart reads two, because six months of actual spending are the categories area's and the
        forecast months are the forecast's (`DSH-R16`); every other panel reads one.
        """
        if self is PanelName.CHART:
            return (CATEGORY_TOTALS_PATH, FORECAST_PATH)
        if self is PanelName.BILLS:
            return (UPCOMING_BILLS_PATH,)
        if self in (PanelName.SPEND, PanelName.CASH_FLOW, PanelName.BALANCE):
            return (FORECAST_PATH,)
        if self is PanelName.CATEGORIES:
            # `DSH-R10`, `INS-R17`: the one panel that draws a fact its own rows do not carry — the
            # mark on a category past the household's usual — names the area that owns it beside the
            # area the rows came from, so a reader can find both.
            return (CATEGORY_TOTALS_PATH, INSIGHTS_PATH)
        return (CATEGORY_TOTALS_PATH,)

    @property
    def rests_on_synced_data(self) -> bool:
        """`DSH-R22`: whether a stale sync makes this panel's figures stale.

        A bill's own due dates are not synced data, so the panel that draws them is never stale; the
        other six are made of what a bank reported.
        """
        return self is not PanelName.BILLS

    @property
    def takes_a_month(self) -> bool:
        """`DSH-R01`: whether a request may name a month for this panel.

        Five of the seven panels can be about a month — the two the month's figures come from, the
        chart, the categories and the per-pay-period cash flow, which answers a past month with that
        month's own net (`DSH-R02`). The running balance and the next thirty days take no month at
        all (`DSH-R27`, `BIL-R33`).
        """
        return self in (
            PanelName.INCOME,
            PanelName.SPEND,
            PanelName.CASH_FLOW,
            PanelName.CHART,
            PanelName.CATEGORIES,
        )

    @property
    def shows_a_projection(self) -> bool:
        """`DSH-R12`, `FCT-R18`: whether the panel can be short of the history a projection
        needs."""
        return self in (PanelName.SPEND, PanelName.CASH_FLOW, PanelName.BALANCE, PanelName.CHART)

    def the_kind_of_figure_it_shows(self, *, for_a_month_already_lived: bool) -> FigureKind | None:
        """`DSH-R02`, `DSH-S03`: what kind of figure this panel's tile carries, if it is a tile.

        Three panels are the approved screen's three tiles, and the drawing tags each of them with
        the kind of figure it holds: an **actual** month's income (`DSH-R13`), an actual plus
        committed plus projected month of spending (`DSH-R14`, `FCT-R06`, `FCT-R08`, `FCT-R15`), and
        the pay period in progress, which is a **projection** (`DSH-R24`, `DSH-S25`). A month that
        has already been lived has no forecast part at all (`DSH-R02`, `SPD-R22`), so all three
        tiles become that month's actuals — the third of them its net rather than a running balance
        that begins today (`DSH-R27`).

        The four panels that are no tile carry nothing, which is the drawing's own answer rather
        than an omission: the chart labels the two halves of its series in its own legend
        (`DSH-R17`, `DSH-R18`), the running balance is a line, and the bills and categories panels
        hold dates and rows.
        """
        if self is PanelName.INCOME:
            return FigureKind.ACTUAL
        if self is PanelName.SPEND:
            if for_a_month_already_lived:
                return FigureKind.ACTUAL
            return FigureKind.ACTUAL_COMMITTED_PROJECTED
        if self is PanelName.CASH_FLOW:
            if for_a_month_already_lived:
                return FigureKind.ACTUAL
            return FigureKind.PROJECTION
        return None


class FigureKind(StrEnum):
    """`DSH-R02`, `DSH-S03`, `DSH-S25`: what kind of figure a tile carries, as a word a client
    reads.

    The three kinds the approved screen tags its tiles with, and no arithmetic rides on them: a
    figure is the kind it is because of which figures it is made of, which the areas that computed
    them already decided — an `ACTUAL` is the month's own rows (`FCT-R06`), an
    `ACTUAL_COMMITTED_PROJECTED` is those rows plus what its bills commit plus what the household's
    history suggests (`FCT-R08`, `FCT-R15`), and a `PROJECTION` is a running balance nobody has
    lived yet (`FCT-R34`, `DSH-R27`).

    A word rather than a sentence, for the reason `DSH-R22`'s stale reasons are words: the sentence
    a tile says under it — "actual", "actual + committed + projected", "projection" — is the
    screen's own (`SPD-R08`).
    """

    ACTUAL = "ACTUAL"
    ACTUAL_COMMITTED_PROJECTED = "ACTUAL_COMMITTED_PROJECTED"
    PROJECTION = "PROJECTION"


class PartialReason(StrEnum):
    """`DSH-R12`: why a panel's figures are incomplete for this viewer, as a word a client reads.

    `TOO_LITTLE_HISTORY` is `FCT-R18`'s own fact — the projection had fewer than the three complete
    months `FCT-R15` models from — decided by the forecast area and reported here rather than
    derived a second time.

    **And the third of the mock's four reasons is `A_SOURCE_STOPPED_REPORTING`** (`SYN-R45`), which
    slice 8.5 added: an account a later answer that worked left out is not a state anybody stored,
    but the comparison of the source's last word with its last successful answer
    (`spendle.sync.domain.mapping`), so the sync area decides it — in the *viewer's* own scope, so
    the mark can never be about an account the viewer may not read (`DSH-R12`, `SPD-R12`). The word
    travels here and the account and the instant the sentence needs travel beside the panel in
    `Panel.stopped_reporting`, exactly as `stale`'s word travels with `Freshness`'s instants.
    """

    TOO_LITTLE_HISTORY = "TOO_LITTLE_HISTORY"
    A_SOURCE_STOPPED_REPORTING = "A_SOURCE_STOPPED_REPORTING"


@dataclass(frozen=True)
class ChartFigures:
    """`DSH-R16`: the months of actual spending behind the shown month, and the forecast's own.

    `history` is the six months before the shown month, each as the categories area answered it
    (`CAT-R34`), and `forecast` is the horizon's own months (`FCT-R26`) — the two halves of one
    chart,
    kept as the areas answered them rather than drawn into a series here.
    """

    month: YearMonth
    history: tuple[MonthTotals, ...]
    forecast: tuple[MonthFigures, ...]


@dataclass(frozen=True)
class UpcomingFigures:
    """`DSH-R19`, `BIL-R33`: the next thirty days, each date with the bill that holds it."""

    bills: tuple[UpcomingBill, ...]


#: `D17`: the figures a panel serves — always the owning area's own record, never a shape invented
#: here.
PanelFigures = (
    MonthTotals
    | MonthCategories
    | MonthFigures
    | CashFlowFigures
    | BalanceFigures
    | ChartFigures
    | UpcomingFigures
)


@dataclass(frozen=True)
class Panel:
    """`DSH-R04`, `R05`, `R12`: one panel's answer — its figures, their source and its state."""

    name: PanelName
    #: `DSH-R01`: the month the figures are about, or nothing for a panel that is about now.
    month: YearMonth | None
    figures: PanelFigures
    freshness: Freshness
    #: `DSH-R22`, `DSH-R12`: why the figures are stale, or nothing when they are not.
    stale: StaleReason | None
    #: `DSH-R12`: why they are incomplete, which a panel says out loud.
    partial: tuple[PartialReason, ...]
    #: `DSH-R02`, `DSH-S03`: what kind of figure the panel is, or nothing when it is no tile.
    kind: FigureKind | None
    #: `DSH-R13`: the month before and this month's change from it, on the income panel alone — the
    #: six other panels answer with nothing here, because `DSH-R13` asks for no comparison of them.
    comparison: Comparison | None = None
    #: `DSH-R12`, `SYN-R45`: which accounts a stopped source left out and when it last named each —
    #: the facts the `stale.html` sentence is written from, and empty on a whole panel.
    stopped_reporting: tuple[StoppedReporting, ...] = ()
    #: `DSH-R10`, `DSH-R20`: the rows of this panel that are past the household's own usual, each
    #: with the baseline it is above — the one fact a panel is *told* rather than computing, since
    #: `INS-R17` owns the rule. Empty on the six panels that draw no category row, on a month the
    #: household has already lived, and wherever no row is above its usual.
    over_usual: tuple[AboveItsUsual, ...] = ()


#: `DSH-R16`: how many months of actual spending the chart draws behind the month shown.
MONTHS_OF_HISTORY_ON_THE_CHART = 6


def the_months_behind_the_chart(month: YearMonth) -> tuple[YearMonth, ...]:
    """`DSH-R16`: the six complete months before the shown month, oldest first.

    "6 months before the selected month" is the requirement's own window, read as the six complete
    months that end the month before it — so a shown month is never counted twice, once as history
    and
    once as a forecast, which is what the approved folder draws for November and for a past month
    alike. Whether the shown month is then drawn as an actual or as the forecast's first month is
    the
    panel's decision (`DSH-R02`), and it has the month itself for it.
    """
    months: list[YearMonth] = []
    month = month
    for _ in range(MONTHS_OF_HISTORY_ON_THE_CHART):
        month = month.previous()
        months.append(month)
    return tuple(reversed(months))


def with_a_usual_to_be_over(marks: tuple[AboveItsUsual, ...]) -> tuple[AboveItsUsual, ...]:
    """`DSH-R20`, `DSH-S30`: the over-usual marks the panel draws, which are those with a usual.

    `INS-R17` reads a category with nothing in the months behind this one as 100 per cent above a
    usual of nothing, and the Insights page still lists it that way. The dashboard's panel says how
    much more a category has spent than usual, and against a usual of nothing there is no usual to
    be over, so the mark is left off (the amendment of 2026-12-07). The rule itself is unchanged;
    this keeps only the marks the panel can say something true about.
    """
    return tuple(one for one in marks if not one.usual.is_zero)


def with_the_spending_largest_first(held: MonthCategories) -> MonthCategories:
    """`DSH-R20`: one month taken apart, with its spending rows ordered largest first.

    The categories area answers a month's figures in the category set's own order (`CAT-R31`), which
    is the order a member's set is read in and the order that area's own endpoint returns — while
    `DSH-R20` draws the panel's rows largest first. Ordering the rows the area computed is not an
    arithmetic and invents no figure: the same rows cross, one for one and figure for figure, and
    only their order is the panel's own. It is decided here rather than in the screen so a client
    draws the answer as it arrives, which is the same reason `Panel.kind` is a word the screen does
    not work out for itself.

    The order is by the magnitude of each row's amount, descending, and it is a stable sort, so two
    categories that spent the same keep the set's own order between them rather than swapping from
    one read to the next. The income rows are left exactly as the area answered them: `DSH-R20` is
    about the month's *spending* per category, and a panel that ordered a side nobody draws would be
    arranging a figure for no reader.
    """
    return replace(
        held,
        spending=tuple(
            sorted(held.spending, key=lambda one: abs(one.amount.minor_units), reverse=True)
        ),
    )
