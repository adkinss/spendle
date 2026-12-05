"""The control's window, the tiles' kinds and a month's net: `DSH-R01`, `R02`, `DSH-S02`, `S03`.

Three of this slice's rules are rules rather than reads, so they are decided here without a
database. Which months a control offers when the household is in a given one is `DSH-R02`'s "the
current month and up to the 12 months before it", and no future month; what kind of figure each of
the three tiles is — an actual, an actual plus committed plus projected, or a projection — is the
approved `dashboard.html`'s own tagging (`DSH-R02`, `DSH-S03`); and a past month's net is
`DSH-R02`'s "actual income less actual spending", which over `SPD-R03`'s signed figures is one
addition.

The last of those belongs to the record both areas name rather than to the dashboard: the
categories area computed the two sides and `MonthTotals.net` adds them once, so a screen that draws
the Net tile re-signs nothing (`SPD-R08`, `SPD-R36`).
"""

from __future__ import annotations

from spendle.dashboard.domain.months import (
    MONTHS_BEFORE_THE_CURRENT_ONE,
    the_months_the_control_offers,
)
from spendle.dashboard.domain.panels import FigureKind, PanelName
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import MonthTotals

#: `DSH-S01`, `DSH-S02`: the month the phase's fixed clock puts the household in.
NOVEMBER_2026 = YearMonth(2026, 11)
#: `DSH-R02`: the thirteen months the control offers a household in November 2026, oldest first.
THE_THIRTEEN = [
    "2025-11",
    "2025-12",
    "2026-01",
    "2026-02",
    "2026-03",
    "2026-04",
    "2026-05",
    "2026-06",
    "2026-07",
    "2026-08",
    "2026-09",
    "2026-10",
    "2026-11",
]


def test_DSH_R02_the_control_offers_this_month_and_the_twelve_before_it() -> None:
    """`DSH-R02`, `DSH-S02`: thirteen months, oldest first, and nothing later than this one."""
    offered = the_months_the_control_offers(NOVEMBER_2026)

    assert MONTHS_BEFORE_THE_CURRENT_ONE == 12
    assert len(offered) == MONTHS_BEFORE_THE_CURRENT_ONE + 1
    assert [str(one) for one in offered] == THE_THIRTEEN
    assert offered[0] == YearMonth(2025, 11), "the oldest offered month is the twelfth before"
    assert YearMonth(2026, 12) not in offered, "a future month is offered"


def test_DSH_R02_the_window_crosses_a_year_end_without_a_gap_or_a_repeat() -> None:
    """`DSH-R02`: January's twelve months back reach the January before, and February's February."""
    january = the_months_the_control_offers(YearMonth(2027, 1))

    assert len(set(january)) == len(january), "a month is offered twice"
    assert january[0] == YearMonth(2026, 1)
    assert the_months_the_control_offers(YearMonth(2027, 2))[0] == YearMonth(2026, 2)


def test_DSH_R02_the_three_tiles_say_what_kind_of_figure_they_are() -> None:
    """`DSH-R02`, `DSH-S03`: the three kinds the approved tiles are tagged with, and only on a tile.

    The four panels that are not tiles carry no kind at all, because the approved screen tags none
    of them: the chart labels its two halves in its own legend (`DSH-R17`, `DSH-R18`), the running
    balance is a line rather than a figure of a kind, and the bills and categories panels hold dates
    and rows a client draws as they are.
    """
    kinds = {
        one: one.the_kind_of_figure_it_shows(for_a_month_already_lived=False) for one in PanelName
    }

    assert [one.value for one, kind in kinds.items() if kind is not None] == [
        "income",
        "spend",
        "cashflow",
    ]
    assert kinds[PanelName.INCOME] is FigureKind.ACTUAL
    assert kinds[PanelName.SPEND] is FigureKind.ACTUAL_COMMITTED_PROJECTED
    assert kinds[PanelName.CASH_FLOW] is FigureKind.PROJECTION


def test_DSH_R02_a_month_already_lived_leaves_every_tile_an_actual() -> None:
    """`DSH-R02`, `SPD-R22`: a past month has no forecast part, so no tile claims a projection."""
    for name in (PanelName.INCOME, PanelName.SPEND, PanelName.CASH_FLOW):
        kind = name.the_kind_of_figure_it_shows(for_a_month_already_lived=True)
        assert kind is FigureKind.ACTUAL, name


def test_DSH_R02_a_months_net_is_its_income_added_to_its_signed_spending() -> None:
    """`DSH-R02`, `SPD-R03`: October as the approved screen draws it — income +$4,200.00, spending
    -$3,180.00, net +$1,020.00."""
    october = MonthTotals(
        month=YearMonth(2026, 10),
        counted=3,
        spending=Money.from_minor(-318_000),
        income=Money.from_minor(420_000),
    )

    assert october.net == Money.from_minor(102_000)
