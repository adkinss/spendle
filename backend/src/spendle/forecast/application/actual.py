"""The current month's actual figures, as a read: `FCT-S05`, `FCT-S06`.

One read and no arithmetic. `FCT-R06` makes a forecast's actual spending and income the category
totals of `CAT-R29` and `CAT-R31` for the month, and the categories area computes those
(`spendle.categories.domain.totals`) — one computation the categories endpoint, the dashboard's
panel and this area all read (`CAT-R34`, `SPD-R36`). What this module decides is the one thing left
over: which month an actual is about.

**The month is the horizon's current period, and the clock says which that is** (`FCT-R02`,
`FCT-R06`). A read takes no month of its own, for the reason `FCT-R05` gives — a forecast is about
now and the three months after it — and that means the month a forecast calls current and the month
its period table marks in progress (`FCT-R02`) are the same month by construction, rather than two
readings of one clock that happen to agree.

**No role is asked.** Reading a forecast is a Viewer's as much as a Member's (`FCT-R27`), and the
accounts the figures cover are the viewer's own (`FCT-R14`), which is the scope the port is answered
in rather than something this module passes ids for.
"""

from __future__ import annotations

from spendle.forecast.application.ports import MonthTotalsReader
from spendle.forecast.domain.horizon import the_horizon_for
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.totals import MonthTotals
from spendle.shared.domain.viewer import Viewer


class ReadActualFigures:
    """`FCT-R06`, `FCT-R07`: the current month's actual spending and income, from one read."""

    def __init__(self, *, clock: Clock, month_totals: MonthTotalsReader) -> None:
        self._clock = clock
        self._month_totals = month_totals

    async def __call__(self, *, viewer: Viewer) -> MonthTotals:
        """`FCT-S05`, `FCT-S06`: the figures of the month the household is in at this read.

        The month comes from the horizon this area already works out (`FCT-R01`, `FCT-R02`) and the
        zone is the viewer's own, which is the household's (`SPD-R07`) — so an evening in New York
        is the household's date rather than UTC's, which is the case `FCT-R02` and `SPD-R06` exist
        for.
        """
        month = the_horizon_for(clock=self._clock, zone=viewer.time_zone).reference_month
        return await self._month_totals.for_month(viewer=viewer, month=month)
