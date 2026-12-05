"""What the dashboard's reads need from outside itself: `DSH-R04`, `DSH-R13` to `R22`.

The dashboard owns no figure (`DSH-R04`), so every one of them arrives over a port declared here and
satisfied by the area that owns the reading — the arrangement every area of this application uses,
and
the thing `tests/unit/test_layering.py` fails the build over. Nothing crosses but records both areas
can
name: a month's two sides and a month taken apart (`spendle.shared.domain.totals`), a period of a
forecast and a running balance (`spendle.shared.domain.forecast_figures`), one upcoming date
(`spendle.shared.domain.upcoming`) and the freshness of the synced input
(`spendle.shared.domain.syncing`).

**Every read is answered in the viewer's own scope and never given ids to filter by.** `DSH-R11` and
`SPD-R12` make a panel show the accounts its reader may read and say nothing about any other — which
is
`ACC-R09`'s and `ACC-R11`'s rule, made where those rules live, so the viewer is part of each
question
rather than something this area narrows afterwards (`FCT-R14`, `FCT-R37`, `BIL-R36`).

**The two crossing names that look like another area's ports are the same shape on purpose.** A
month's
totals are read by `for_month` and a month taken apart by `per_category_for_month`, because
`spendle.categories.adapters.forecast` is already the one adapter that answers those two questions
for
the one computation of `CAT-R34` — the composition root hands the dashboard the very objects it
hands
the forecast route, so a panel's figure and the endpoint's figure cannot be two readings of a month
(`SPD-R36`).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from spendle.shared.domain.above_usual import AboveItsUsual
from spendle.shared.domain.forecast_figures import (
    BalanceFigures,
    CashFlowFigures,
    MonthFigures,
)
from spendle.shared.domain.syncing import SyncedData
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import MonthCategories, MonthTotals
from spendle.shared.domain.upcoming import UpcomingBill
from spendle.shared.domain.viewer import Viewer


@runtime_checkable
class MonthTotalsReader(Protocol):
    """`CAT-R29`, `CAT-R31`, `DSH-R13`: one month's two sides, which the categories area
    computes."""

    async def for_month(self, *, viewer: Viewer, month: YearMonth) -> MonthTotals:
        """`CAT-R29`, `CAT-R31`: the month's spending and income, in this viewer's own scope."""
        ...


@runtime_checkable
class CategoryMonthTotalsReader(Protocol):
    """`CAT-R29`, `CAT-R33`, `DSH-R20`: one month category by category, from the same
    computation."""

    async def per_category_for_month(self, *, viewer: Viewer, month: YearMonth) -> MonthCategories:
        """`CAT-R29`, `CAT-R33`: the month's figures per category, and the money no category
        holds."""
        ...


@runtime_checkable
class MonthFiguresReader(Protocol):
    """`FCT-R26`, `DSH-R14`, `DSH-R16`: the horizon's months, from the forecast area's own
    answer."""

    async def month_figures(self, *, viewer: Viewer) -> tuple[MonthFigures, ...]:
        """`FCT-R26`: every month of the horizon, each with the five figures it is made of."""
        ...


@runtime_checkable
class CashFlowReader(Protocol):
    """`FCT-R33`, `FCT-R35`, `DSH-R24`: the pay period in progress and its low point."""

    async def cash_flow_figures(self, *, viewer: Viewer) -> CashFlowFigures:
        """`DSH-R25`: the period, the low point and the account the panel names."""
        ...


@runtime_checkable
class BalanceReader(Protocol):
    """`FCT-R34`, `DSH-R27`: one account's running balance, day by day."""

    async def balance_figures(self, *, viewer: Viewer) -> BalanceFigures:
        """`DSH-R27`: the days of one line, in the forecast's own order and figures."""
        ...


@runtime_checkable
class UpcomingReader(Protocol):
    """`BIL-R33`, `DSH-R19`: the next thirty days, which the bills area answers."""

    async def upcoming(self, *, viewer: Viewer) -> tuple[UpcomingBill, ...]:
        """`BIL-R33`: the dates nobody has settled in the next thirty days, in date order."""
        ...


@runtime_checkable
class AboveUsualReader(Protocol):
    """`INS-R17`, `DSH-R20`, `DSH-R10`: the one fact a panel is told rather than computing.

    `spendle.insights.adapters.above_usual.AboveUsualForTheDashboard` is what the composition root
    hands in: this area's port, satisfied by the area that owns the rule (`INS-R17`), because the
    categories area's month carries no baseline and a panel that invented one would be a second copy
    of a rule (`SPD-R36`). What crosses is `spendle.shared.domain.above_usual`'s record.

    **No month is asked for, and that is the rule's own reading.** `INS-R17` decides whether a
    category's month is past the household's usual by reading *this month to the day* and the three
    complete months behind it, so the answer is about the month in progress — which is why this is
    asked only when the month a panel is about is that one, and a month already lived is left to the
    rule's silence rather than given a reading it does not make (`DSH-R02`, `SPD-R22`).
    """

    async def __call__(self, *, viewer: Viewer) -> tuple[AboveItsUsual, ...]:
        """`INS-R17`: every category of this month past the usual, in this viewer's own scope."""
        ...


@runtime_checkable
class SyncedDataReader(Protocol):
    """`FCT-R30`, `SYN-R26`, `DSH-R03`: how fresh the synced input is, which the sync area
    answers."""

    async def synced_data(self, *, viewer: Viewer) -> SyncedData:
        """`SYN-R07`: the last successful sync, and the states holding a refresh back."""
        ...
