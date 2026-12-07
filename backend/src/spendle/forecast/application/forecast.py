"""The whole forecast, as one read: `FCT-S21` to `FCT-S28`, and `FCT-R31`.

The rules are `spendle.forecast.domain.forecast`; what is here is the composition of one answer out
of the four reads this area already has — the current month's actual figures (`FCT-R06`), the dates
its bills commit (`FCT-R08`), the months its history projects from (`FCT-R15`) and the freshness of
the synced input (`FCT-R30`) — and the two things a read has to decide for itself: which horizon it
is about, and which instant the freshness is measured at.

**One act, and every caller is handed it.** `FCT-R31` returns a forecast to the dashboard, the
Forecast page and any API caller from *one* computation, so there is one class here rather than one
per screen: the routes of slice 6.6 and the panels of phase 8 read this, and neither assembles an
answer of its own. The parts it is made of are the three acts beside it, called rather than
reimplemented — which is what makes the answer *be* those figures instead of agreeing with them.

**No role is asked.** Reading a forecast is a Viewer's as much as a Member's (`FCT-R27`), and the
accounts the figures cover are the viewer's own (`FCT-R14`), which is the scope every port is
answered in rather than something this module passes ids for.
"""

from __future__ import annotations

from spendle.forecast.application.actual import ReadActualFigures
from spendle.forecast.application.committed import ReadCommittedAmounts
from spendle.forecast.application.ports import SyncedDataReader
from spendle.forecast.application.projected import ReadProjectedAmounts
from spendle.forecast.domain.forecast import Forecast, the_forecast
from spendle.forecast.domain.freshness import the_freshness_of, the_next_sync
from spendle.forecast.domain.horizon import the_horizon_for
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.viewer import Viewer


class ReadForecast:
    """`FCT-R26`, `FCT-R31`: the whole answer to one read of a forecast, from one computation."""

    def __init__(
        self,
        *,
        clock: Clock,
        actual: ReadActualFigures,
        committed: ReadCommittedAmounts,
        projected: ReadProjectedAmounts,
        synced_data: SyncedDataReader,
    ) -> None:
        self._clock = clock
        self._actual = actual
        self._committed = committed
        self._projected = projected
        self._synced_data = synced_data

    async def __call__(self, *, viewer: Viewer) -> Forecast:
        """`FCT-R01` to `FCT-R31`: the four periods, and everything they are made of.

        The horizon is worked out once (`FCT-R01`, `FCT-R02`) and every part answers for it; the
        four reads are the three acts beside this one and the sync area's own read of the last
        successful sync; and the freshness is measured at the instant this read is taken, so an
        answer's age is the age a reader would work out from the clock rather than a second
        reading of it.
        """
        horizon = the_horizon_for(clock=self._clock, zone=viewer.time_zone)
        synced = await self._synced_data.the_last_successful_sync(viewer=viewer)
        read_at = self._clock.now()
        return the_forecast(
            horizon=horizon,
            actual=await self._actual(viewer=viewer),
            committed=await self._committed(viewer=viewer),
            projected=await self._projected(viewer=viewer),
            freshness=the_freshness_of(
                synced,
                read_at=read_at,
                next_sync_at=the_next_sync(synced, after=read_at, zone=viewer.time_zone),
            ),
        )
