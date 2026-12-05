"""The dashboard's rules, decided without a database: `DSH-R12`, `DSH-R22`, and decision **D17**.

What is here is the part of the dashboard that is a rule rather than a read: the 48 hours `DSH-R22`
puts
on a panel's synced input, the three reasons `DSH-R12` lets a panel say its figures are stale, the
seven
panels as names with the sources their figures come from (`DSH-R04`), and the window `DSH-R16` draws
its
history over. Everything else about a panel is a reading of another area's figures, and is proven
where
that reading is (`tests/integration/dashboard/test_panels.py`).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from spendle.dashboard.domain.freshness import (
    HOURS_BEFORE_SYNCED_FIGURES_ARE_STALE,
    Freshness,
    StaleReason,
    the_freshness_of,
    the_staleness_of,
)
from spendle.dashboard.domain.panels import (
    CATEGORY_TOTALS_PATH,
    FORECAST_PATH,
    INSIGHTS_PATH,
    MONTHS_OF_HISTORY_ON_THE_CHART,
    PANELS_PATH,
    UPCOMING_BILLS_PATH,
    PanelName,
    the_months_behind_the_chart,
)
from spendle.shared.domain.syncing import SyncedData
from spendle.shared.domain.timezone import YearMonth

NOW = datetime(2026, 11, 15, 15, 0, tzinfo=UTC)
TWENTY_HOURS = timedelta(hours=20)
THREE_DAYS = timedelta(hours=72)


def a_freshness(*, last_sync: datetime | None, states: tuple[str, ...] = ()) -> Freshness:
    """One read's freshness, as the sync area's answer becomes it."""
    return the_freshness_of(
        SyncedData(last_successful_sync_at=last_sync, states_that_cannot_refresh=states),
        read_at=NOW,
    )


def test_DSH_R22_a_sync_under_48_hours_leaves_a_panel_with_figures_that_are_not_stale() -> None:
    """`DSH-R22`: the threshold is 48 hours, and a panel inside it says nothing.

    The boundary itself is read the way the requirement writes it — *older than* 48 hours — so a
    sync
    exactly 48 hours before the read is not stale and one a second more is.
    """
    freshness = a_freshness(last_sync=NOW - timedelta(hours=48))
    assert freshness.age == timedelta(hours=48)
    assert the_staleness_of(freshness, rests_on_synced_data=True) is None

    one_second_more = a_freshness(last_sync=NOW - timedelta(hours=48, seconds=1))
    assert the_staleness_of(one_second_more, rests_on_synced_data=True) is StaleReason.SYNC_IS_OLD
    assert HOURS_BEFORE_SYNCED_FIGURES_ARE_STALE == 48


def test_DSH_R12_a_household_that_has_never_synced_says_so_rather_than_naming_an_age() -> None:
    """`DSH-R12`, `FCT-R25`: no sync is not an age of nought, it is a different fact."""
    freshness = a_freshness(last_sync=None)
    assert freshness.age is None
    assert freshness.has_never_succeeded is True
    assert the_staleness_of(freshness, rests_on_synced_data=True) is StaleReason.NEVER_SYNCED


def test_DSH_S24_a_connection_a_run_cannot_refresh_makes_a_fresh_panel_stale() -> None:
    """`SYN-R26`, `DSH-S24`: figures that cannot refresh are stale even while they are recent.

    The sync is twenty hours old and well inside `DSH-R22`'s window, so the only reason a panel says
    anything is the connection waiting on its owner — which is what `DSH-S24` puts the household in.
    """
    waiting = a_freshness(last_sync=NOW - TWENTY_HOURS, states=("PAYMENT_DUE",))
    assert waiting.age == TWENTY_HOURS
    assert the_staleness_of(waiting, rests_on_synced_data=True) is StaleReason.WAITING_FOR_THE_OWNER


def test_DSH_R22_a_panel_that_does_not_rest_on_synced_data_is_never_stale() -> None:
    """`DSH-R22`: a bill's own dates cannot be aged by a sync, so the bills panel says nothing.

    The same staleness that makes six panels stale leaves the seventh alone, which is what the
    approved
    `stale.html` draws: a warning on every panel would say nothing about any of them (`DSH-R12`).
    """
    ancient = a_freshness(last_sync=NOW - THREE_DAYS)
    assert the_staleness_of(ancient, rests_on_synced_data=True) is StaleReason.SYNC_IS_OLD
    assert the_staleness_of(ancient, rests_on_synced_data=False) is None


def test_D17_the_seven_panels_have_a_route_and_a_source_each() -> None:
    """`D17`, `DSH-R04`: seven addresses, and the endpoints the figures come from.

    The chart is the one panel that reads two, which is what `DSH-R16` makes it: six months of
    actual
    spending are the categories area's and the forecast months are the forecast's.
    """
    assert [one.value for one in PanelName] == [
        "income",
        "spend",
        "cashflow",
        "balance",
        "chart",
        "bills",
        "categories",
    ]
    assert [one.path for one in PanelName] == [f"{PANELS_PATH}/{one.value}" for one in PanelName]
    assert PanelName.INCOME.sources == (CATEGORY_TOTALS_PATH,)
    assert PanelName.SPEND.sources == (FORECAST_PATH,)
    assert PanelName.CASH_FLOW.sources == (FORECAST_PATH,)
    assert PanelName.BALANCE.sources == (FORECAST_PATH,)
    assert PanelName.CHART.sources == (CATEGORY_TOTALS_PATH, FORECAST_PATH)
    assert PanelName.BILLS.sources == (UPCOMING_BILLS_PATH,)
    # Slice 8.6 grew this one, and the growth is the requirement's: `DSH-R10` and `DSH-R20` draw a
    # mark against a category past the household's own usual, `INS-R17` owns the rule that decides
    # it, and the categories area's month carries no baseline at all — so the panel that draws the
    # mark names the area it was told about, beside the area its rows came from.
    assert PanelName.CATEGORIES.sources == (CATEGORY_TOTALS_PATH, INSIGHTS_PATH)


def test_DSH_R22_only_the_bills_panel_is_free_of_a_synced_input() -> None:
    """`DSH-R22`, `DSH-R01`: which panels rest on synced data, and which a request may name a month
    for."""
    assert [one.value for one in PanelName if not one.rests_on_synced_data] == ["bills"]
    assert [one.value for one in PanelName if one.takes_a_month] == [
        "income",
        "spend",
        "cashflow",
        "chart",
        "categories",
    ]
    assert [one.value for one in PanelName if one.shows_a_projection] == [
        "spend",
        "cashflow",
        "balance",
        "chart",
    ]


def test_DSH_R16_the_chart_history_is_the_six_months_before_the_month_shown() -> None:
    """`DSH-R16`: six complete months behind the shown month, oldest first, the month not twice."""
    assert MONTHS_OF_HISTORY_ON_THE_CHART == 6
    assert the_months_behind_the_chart(YearMonth(2026, 11)) == (
        YearMonth(2026, 5),
        YearMonth(2026, 6),
        YearMonth(2026, 7),
        YearMonth(2026, 8),
        YearMonth(2026, 9),
        YearMonth(2026, 10),
    )
    assert the_months_behind_the_chart(YearMonth(2027, 1))[0] == YearMonth(2026, 7)
