"""What each period of the horizon commits, as a read: `FCT-S07` to `FCT-S14`.

The rules are `spendle.forecast.domain.committed`; what is here is the two things a read has to
decide for itself — *which* periods, and what "today" means to the overdue rule — and the call to
the bills area that answers with the dates.

**The horizon and the day both come from the clock** (`FCT-R02`, `FCT-R03`), read in the
household's own zone (`SPD-R06`): an evening in New York is the household's day rather than UTC's,
so the date a bill is past as, and the month a forecast calls current, are read together rather than
a day apart. That is the same instant-and-zone fact slice 6.1's horizon is built from (`FCT-S02`),
read once more here because the overdue rule needs a day rather than a month.

**No role is asked.** Reading a forecast is a Viewer's as much as a Member's (`FCT-R27`), and the
accounts the figures cover are the viewer's own (`FCT-R14`), which is the scope the port is answered
in rather than something this module passes ids for.
"""

from __future__ import annotations

from spendle.forecast.application.ports import CommittedOccurrencesReader
from spendle.forecast.domain.committed import CommittedAmount, the_committed_amounts
from spendle.forecast.domain.horizon import the_horizon_for
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.timezone import to_local
from spendle.shared.domain.viewer import Viewer


class ReadCommittedAmounts:
    """`FCT-S07` to `FCT-S14`: what the horizon's periods commit, from the bills area's dates."""

    def __init__(self, *, clock: Clock, committed_occurrences: CommittedOccurrencesReader) -> None:
        self._clock = clock
        self._committed_occurrences = committed_occurrences

    async def __call__(self, *, viewer: Viewer) -> tuple[CommittedAmount, ...]:
        """`FCT-R08` to `FCT-R13`: one record per period, each with the dates it was summed from.

        The day is read where the household is, which is the day `spendle.bills.application.states`
        reads the state of a date against — so a bill the bills screen draws as overdue is the same
        bill this read counts in the current month (`FCT-R11`).
        """
        horizon = the_horizon_for(clock=self._clock, zone=viewer.time_zone)
        today = to_local(self._clock.now(), viewer.time_zone).date()
        return the_committed_amounts(
            occurrences=await self._committed_occurrences.committed_occurrences(viewer=viewer),
            horizon=horizon,
            today=today,
        )
