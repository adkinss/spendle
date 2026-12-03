"""How far ahead a forecast looks, and where in the current month it is read: `FCT-R01` to `R05`.

A forecast covers **the current month and the three after it** (`FCT-R01`) — four periods and no
more — and the first of them is the one in progress, carrying its days elapsed and its days
remaining (`FCT-R02`). The reference date is read from the clock (`FCT-R03`), so a test can pin it;
nothing is stored (`FCT-R04`), so no forecast point can go stale; and a month that is over is
history rather than a period of the horizon (`FCT-R05`).

**Everything here is read in the household's own zone.** The month in progress and the days counted
in it both come from the household's calendar rather than UTC's (`FCT-R02`, `SPD-R06`), so one
instant near midnight belongs to different dates in different zones. `FCT-S02` is exactly that case:
its clock is midnight UTC on 15 November, which is the evening of the 14th in `America/New_York`, so
the household is 14 days into November with 16 still to come — which is the whole reason the two
numbers are read where the household is rather than where UTC is.

**A future month carries no elapsed days and all of its remaining ones.** That is not idle
arithmetic: `FCT-R16` scales the month in progress by the share of its days left and leaves a future
month whole, so a period that has not begun has to be able to say that none of it has gone.

**Nothing is stored, and there is nowhere to store it.** `the_horizon_for` is worked out from the
clock and the zone and takes nothing else, so there is no repository a stored forecast point could
come from (`FCT-R04`, `SPD-R21`). The two records below are frozen and comparable, which is what
makes two reads at one instant the same answer in every part (`FCT-R22`).
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.timezone import (
    YearMonth,
    Zone,
    current_year_month,
    days_elapsed,
    days_remaining,
)

#: `FCT-R01`: the months after the current one that a forecast also covers.
MONTHS_A_FORECAST_COVERS = 3


@dataclass(frozen=True)
class Period:
    """One month of the horizon with its place in the household's calendar (`FCT-R01`, `FCT-R02`).

    `is_in_progress` names the month the household is in, which is always the first of the four; the
    other three have not begun. The days are the month's own — `days_elapsed` and `days_remaining`
    always sum to `days_in_month` — and are read in the household's zone (`SPD-R06`).
    """

    month: YearMonth
    is_in_progress: bool
    days_elapsed: int
    days_remaining: int

    @property
    def days_in_month(self) -> int:
        """`FCT-R02`: the length of the month, which its two halves always come to."""
        return self.month.days_in_month


@dataclass(frozen=True)
class Horizon:
    """`FCT-R01`: the current month and the three after it, in order, and nothing else.

    The periods are held as a tuple rather than a list, so the order a forecast is read in is fixed
    and two horizons can be compared as values (`FCT-R22`). `covers` is what `FCT-R05` comes to
    here: a month that is over, and a month past the fourth, are both outside the horizon.
    """

    reference_month: YearMonth
    periods: tuple[Period, ...]

    @property
    def months(self) -> tuple[YearMonth, ...]:
        """The four months, in the order a forecast returns them."""
        return tuple(period.month for period in self.periods)

    @property
    def current(self) -> Period:
        """`FCT-R02`: the month in progress, which is the first of the four."""
        return self.periods[0]

    def covers(self, month: YearMonth) -> bool:
        """`FCT-R05`: whether this forecast has a period for a month."""
        return month in self.months


def the_horizon_for(*, clock: Clock, zone: Zone) -> Horizon:
    """`FCT-R01` to `FCT-R05`: the four months a read at `clock` covers in the household's zone.

    The reference month is the household's own (`FCT-R02`, `SPD-R06`), three months follow it
    (`FCT-R01`), and the whole thing is worked out here and stored nowhere (`FCT-R04`).
    """
    reference = current_year_month(clock, zone)
    months = [reference]
    for _ in range(MONTHS_A_FORECAST_COVERS):
        months.append(months[-1].next())
    return Horizon(
        reference_month=reference,
        periods=tuple(
            the_period_for(month, reference_month=reference, clock=clock, zone=zone)
            for month in months
        ),
    )


def the_period_for(
    month: YearMonth, *, reference_month: YearMonth, clock: Clock, zone: Zone
) -> Period:
    """`FCT-R02`: one month with its place in the household's calendar on the day it is read.

    `is_in_progress` is the month the household is in, and the days are that month's own, computed
    from the clock in the household's zone (`SPD-R06`) — so a read late at night belongs to the date
    the household sees rather than the one UTC has, and a month that has not begun has none of its
    days elapsed.
    """
    return Period(
        month=month,
        is_in_progress=month == reference_month,
        days_elapsed=days_elapsed(month, clock, zone),
        days_remaining=days_remaining(month, clock, zone),
    )
