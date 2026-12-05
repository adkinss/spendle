"""The control's one read: the month shown and the months offered — `DSH-R01`, `DSH-R02`.

One act, and it decides two things rather than one: the month a request named, or the month the
household is in when it named none (`DSH-R01`), and the thirteen months the control draws, counted
back from *that* current month rather than from the month shown (`DSH-R02`, `DSH-S02`).

Nothing here reads a database and nothing here reads a panel's figures: a month of the household's
own calendar is the clock's and the zone's (`SPD-R06`), so what a control offers is the same answer
for every member, Viewer or Owner alike (`DSH-R11`).
"""

from __future__ import annotations

from spendle.dashboard.domain.months import (
    MonthControl,
    the_months_the_control_offers,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.timezone import YearMonth, current_year_month
from spendle.shared.domain.viewer import Viewer


class ReadMonthControl:
    """`DSH-R01`, `DSH-R02`: which month the screen is showing, and the thirteen it may show."""

    def __init__(self, *, clock: Clock) -> None:
        self._clock = clock

    def __call__(self, *, viewer: Viewer, month: YearMonth | None = None) -> MonthControl:
        """`DSH-R01`, `DSH-S01`: the month asked for, or the one the household is in, and its
        window.

        Read where the household is and not where UTC is: a read taken half an hour into 1 December
        in UTC is a read in November for a household in `America/New_York`, which is the whole of
        what `SPD-R06` asks of a dashboard's default.
        """
        current = current_year_month(self._clock, viewer.time_zone)
        return MonthControl(
            selected=month if month is not None else current,
            current=current,
            offered=the_months_the_control_offers(current),
        )
