"""What each period of the horizon projects, as a read: `FCT-S15` to `FCT-S20`.

The rules are `spendle.forecast.domain.projected`; what is here is the two things a read has to
decide for itself — which months of history to ask for, and which zone the household's own clock is
read in — and the calls to the two areas that answer with the figures and the dates.

**The months are the three complete ones behind the horizon** (`FCT-R15`), read in the household's
own zone (`SPD-R06`): the same reference month `FCT-R02` gives every other part of a forecast, read
one step back. One read of the categories area per month, because a figure is per month and the
months the projection uses are `FCT-R18`'s decision, taken once the figures are in.

**No role is asked.** Reading a forecast is a Viewer's as much as a Member's (`FCT-R27`), and the
accounts the figures cover are the viewer's own (`FCT-R14`), which is the scope both ports are
answered in rather than something this module passes ids for.
"""

from __future__ import annotations

from spendle.forecast.application.ports import (
    CategoryMonthTotalsReader,
    ExpectedOccurrencesReader,
)
from spendle.forecast.domain.horizon import the_horizon_for
from spendle.forecast.domain.projected import (
    ProjectedAmount,
    the_months_a_projection_is_modelled_from,
    the_projections,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.viewer import Viewer


class ReadProjectedAmounts:
    """`FCT-S15` to `FCT-S20`: what the horizon's periods project, from the months behind them."""

    def __init__(
        self,
        *,
        clock: Clock,
        category_totals: CategoryMonthTotalsReader,
        expected_occurrences: ExpectedOccurrencesReader,
    ) -> None:
        self._clock = clock
        self._category_totals = category_totals
        self._expected_occurrences = expected_occurrences

    async def __call__(self, *, viewer: Viewer) -> tuple[ProjectedAmount, ...]:
        """`FCT-R15` to `FCT-R21`: one record per period, each carrying what it was built from.

        The figures of the months behind the horizon are read first and the dates second, so the
        subtraction and the average are over one month's own rows rather than over whatever a
        transaction written in between would have been in.
        """
        horizon = the_horizon_for(clock=self._clock, zone=viewer.time_zone)
        history = [
            await self._category_totals.per_category_for_month(viewer=viewer, month=month)
            for month in the_months_a_projection_is_modelled_from(horizon)
        ]
        return the_projections(
            history=history,
            occurrences=await self._expected_occurrences.expected_occurrences(viewer=viewer),
            horizon=horizon,
        )
