"""The dashboard's reads: one act that answers any panel, from the area that owns its figures.

A panel is assembled rather than computed (`DSH-R04`, `SPD-R36`): each read below asks the owning
area's own act for its own answer, in the viewer's own scope, and adds the two things that are the
dashboard's — how fresh the synced input behind the panel is (`DSH-R22`) and whether the figures are
incomplete for this viewer because a projection lacked the history to model from (`DSH-R12`,
`FCT-R18`). Nothing is added up here, and no figure is invented to fill a panel that has none.

**A month behind the horizon is answered with actuals, never with a projection.** `DSH-R02` makes a
past month show its actual figures and `SPD-R22` forbids presenting one as a forecast, so the Spend
panel asked for a past month reads the categories area's own figures for it rather than looking for
a
projection no rule would draw. Which heading and which words that figure is drawn under is the
panel's
(`DSH-R02`, slice 8.5); what crosses here is the figure itself.
"""

from __future__ import annotations

from spendle.dashboard.application.ports import (
    AboveUsualReader,
    BalanceReader,
    CashFlowReader,
    CategoryMonthTotalsReader,
    MonthFiguresReader,
    MonthTotalsReader,
    SyncedDataReader,
    UpcomingReader,
)
from spendle.dashboard.domain.comparison import Comparison, the_comparison_of
from spendle.dashboard.domain.freshness import the_freshness_of, the_staleness_of
from spendle.dashboard.domain.panels import (
    ChartFigures,
    Panel,
    PanelFigures,
    PanelName,
    PartialReason,
    UpcomingFigures,
    the_months_behind_the_chart,
    with_a_usual_to_be_over,
    with_the_spending_largest_first,
)
from spendle.shared.domain.above_usual import AboveItsUsual
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.forecast_figures import MonthFigures
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth, current_year_month
from spendle.shared.domain.totals import MonthCategories, MonthTotals
from spendle.shared.domain.viewer import Viewer


def the_month_the_figures_are_about(figures: PanelFigures) -> YearMonth | None:
    """`DSH-R01`: the month a panel's figures are about, where the record itself carries one.

    Four of the shapes a panel answers in name the month they are about and three do not, so the
    wrapper's month is read off the record rather than kept as a second list of which panels are
    about a month: a past month's cash-flow panel answers with the categories area's own month
    (`DSH-R02`) and is about it, while the period in progress, a running balance and the next thirty
    days are about *now* whatever month is shown (`DSH-R27`, `BIL-R33`).
    """
    if isinstance(figures, MonthTotals | MonthCategories | MonthFigures | ChartFigures):
        return figures.month
    return None


class ReadPanel:
    """`DSH-R04` to `DSH-R22`: one panel's answer, from one read of the areas that hold its
    figures."""

    def __init__(
        self,
        *,
        clock: Clock,
        month_totals: MonthTotalsReader,
        category_totals: CategoryMonthTotalsReader,
        month_figures: MonthFiguresReader,
        cash_flow: CashFlowReader,
        balance: BalanceReader,
        upcoming: UpcomingReader,
        synced_data: SyncedDataReader,
        above_usual: AboveUsualReader,
    ) -> None:
        self._clock = clock
        self._month_totals = month_totals
        self._category_totals = category_totals
        self._month_figures = month_figures
        self._cash_flow = cash_flow
        self._balance = balance
        self._upcoming = upcoming
        self._synced_data = synced_data
        self._above_usual = above_usual

    async def __call__(
        self, *, viewer: Viewer, name: PanelName, month: YearMonth | None = None
    ) -> Panel:
        """`DSH-R01`, `DSH-R04`: one panel, for one viewer, about one month.

        The month a request did not name is the one the household is in, read where the household is
        (`DSH-R01`, `SPD-R06`); a month *behind* that one has already been lived, which is what
        makes the cash-flow panel answer with that month's net and every tile an actual (`DSH-R02`,
        `DSH-S03`). The freshness is measured at the instant this read is taken, so a panel's age is
        the age it had when the read was taken and not a second reading of a clock; and the
        staleness is the panel's own, because a panel that draws the household's own dates cannot be
        stale (`DSH-R22`).
        """
        current = current_year_month(self._clock, viewer.time_zone)
        selected = month if month is not None else current
        already_lived = selected < current
        synced = await self._synced_data.synced_data(viewer=viewer)
        freshness = the_freshness_of(synced, read_at=self._clock.now())
        figures, partial = await self._the_figures_for(
            name=name, viewer=viewer, month=selected, already_lived=already_lived
        )
        # `DSH-R12`, `SYN-R45`: a panel whose figures are missing an account a source stopped naming
        # says so on itself, and carries the account and the instant the sentence needs. Only a
        # panel that rests on synced data can be short of a synced account, which is why the bills
        # panel — drawing the household's own dates — says nothing about one (`DSH-R22`).
        stopped = synced.stopped_reporting if name.rests_on_synced_data else ()
        if stopped:
            partial = (PartialReason.A_SOURCE_STOPPED_REPORTING, *partial)
        comparison = None
        if name is PanelName.INCOME and isinstance(figures, MonthTotals):
            comparison = await self._the_comparison(
                viewer=viewer, income=figures.income, month=selected
            )
        # `DSH-R10`, `INS-R17`: the one fact a panel is told rather than computing. It is asked for
        # only where it means something: the categories panel draws category rows, and `INS-R17`
        # reads *this month to the day*, so a month the household has already lived — or one it has
        # not reached — is left to the rule's silence rather than given a reading it does not make
        # (`DSH-R02`, `SPD-R22`).
        over_usual: tuple[AboveItsUsual, ...] = ()
        if name is PanelName.CATEGORIES and selected == current:
            # `DSH-R20`, `DSH-S30`: and only the marks that have a usual to be over.
            over_usual = with_a_usual_to_be_over(await self._above_usual(viewer=viewer))
        return Panel(
            name=name,
            month=the_month_the_figures_are_about(figures),
            figures=figures,
            freshness=freshness,
            stale=the_staleness_of(freshness, rests_on_synced_data=name.rests_on_synced_data),
            partial=partial,
            kind=name.the_kind_of_figure_it_shows(for_a_month_already_lived=already_lived),
            comparison=comparison,
            stopped_reporting=stopped,
            over_usual=over_usual,
        )

    async def _the_comparison(
        self, *, viewer: Viewer, income: Money, month: YearMonth
    ) -> Comparison | None:
        """`DSH-R13`: the month's income against the month before it, or nothing to compare with.

        One read of the categories area's own month, one month back (`CAT-R34`), which carries both
        the income the line names and the count `CAT-R32` makes every answer name — so whether there
        is a month to compare with is that month's own fact (`CAT-R29`) rather than a nought read as
        one (`SPD-R25`). The month before the shown one is the previous *complete* month whichever
        month is shown, because no month later than the current one is ever offered (`DSH-R02`).
        """
        the_month_before = await self._month_totals.for_month(viewer=viewer, month=month.previous())
        return the_comparison_of(income=income, the_month_before=the_month_before)

    async def _the_figures_for(
        self, *, name: PanelName, viewer: Viewer, month: YearMonth, already_lived: bool
    ) -> tuple[PanelFigures, tuple[PartialReason, ...]]:
        """`DSH-R13` to `R20`: the figures one panel is drawn from, and why they may be incomplete.

        Each branch asks the area that owns the figure, and no branch reads a figure another branch
        needed: a panel that shows a bill's own dates never reads a balance, so a failure in the
        forecast's read cannot reach it (`DSH-R05`).
        """
        if name is PanelName.INCOME:
            return await self._month_totals.for_month(viewer=viewer, month=month), ()
        if name is PanelName.CATEGORIES:
            # `DSH-R20`: the rows the categories area computed, ordered largest first as the
            # approved panel draws them — the same rows, figure for figure, and only their order is
            # the panel's own.
            held = await self._category_totals.per_category_for_month(viewer=viewer, month=month)
            return with_the_spending_largest_first(held), ()
        if name is PanelName.BILLS:
            return UpcomingFigures(bills=await self._upcoming.upcoming(viewer=viewer)), ()
        if name is PanelName.SPEND:
            return await self._the_months_spending(viewer=viewer, month=month)
        if name is PanelName.CASH_FLOW:
            # A month already lived is a month's actuals (`DSH-R02`), read from the categories area
            # like the two tiles beside it and never from a projection into a month nobody is in.
            if already_lived:
                return await self._month_totals.for_month(viewer=viewer, month=month), ()
            cash_flow = await self._cash_flow.cash_flow_figures(viewer=viewer)
            return cash_flow, self._the_history_partial(
                cash_flow.has_enough_history_to_project_from
            )
        if name is PanelName.BALANCE:
            balance = await self._balance.balance_figures(viewer=viewer)
            return balance, self._the_history_partial(balance.has_enough_history_to_project_from)
        return await self._the_chart(viewer=viewer, month=month)

    async def _the_months_spending(
        self, *, viewer: Viewer, month: YearMonth
    ) -> tuple[PanelFigures, tuple[PartialReason, ...]]:
        """`DSH-R14`, `DSH-R02`: one month's spending, as the forecast has it or as its own actuals.

        A month of the horizon answers with the five figures `FCT-R26` returned for it, and the
        projection's own history decides whether the panel is incomplete (`FCT-R18`). A month behind
        the horizon is not a forecast at all (`FCT-R05`, `SPD-R22`), so it is answered with the
        categories area's figures for that month — the actual spending `DSH-R02` puts under the
        heading Spend — and never with a figure projected into a month already lived.
        """
        for one in await self._month_figures.month_figures(viewer=viewer):
            if one.month == month:
                return one, self._the_history_partial(one.has_enough_history_to_project_from)
        return await self._month_totals.for_month(viewer=viewer, month=month), ()

    async def _the_chart(
        self, *, viewer: Viewer, month: YearMonth
    ) -> tuple[PanelFigures, tuple[PartialReason, ...]]:
        """`DSH-R16`: six months of actual spending, and the forecast's own months beside them.

        The history months are read one by one from the categories area's one computation of a month
        (`CAT-R34`), in the window `the_months_behind_the_chart` names, and the forecast months are
        the horizon's own — the two halves `DSH-R16` asks for, neither drawn into a series here. The
        chart's projected half is incomplete when the projection lacked its three months, whichever
        month of the horizon a client draws.
        """
        history = tuple(
            [
                await self._month_totals.for_month(viewer=viewer, month=one)
                for one in the_months_behind_the_chart(month)
            ]
        )
        forecast = await self._month_figures.month_figures(viewer=viewer)
        return (
            ChartFigures(month=month, history=history, forecast=forecast),
            self._the_history_partial(
                all(one.has_enough_history_to_project_from for one in forecast)
            ),
        )

    def _the_history_partial(self, is_enough: bool) -> tuple[PartialReason, ...]:
        """`DSH-R12`, `FCT-R18`: the one reason a projected panel says it is incomplete.

        The fact is the forecast area's and arrives already decided, so this only names it in the
        vocabulary a client reads.
        """
        if is_enough:
            return ()
        return (PartialReason.TOO_LITTLE_HISTORY,)
