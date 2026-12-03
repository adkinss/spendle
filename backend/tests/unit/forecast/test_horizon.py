"""The horizon and the clock: slice 6.1 of `PLAN.md`, `FCT-S01` to `S04`.

A forecast covers the current month and the three after it and no more (`FCT-R01`), the month
running carries its days elapsed and its days remaining in the household's own zone (`FCT-R02`),
the reference date comes from the clock rather than a stored value (`FCT-R03`), the whole horizon
is worked out again on every read (`FCT-R04`), and a past month never appears in one (`FCT-R05`).

**Why the clock is midnight UTC.** `FCT-S02` reads a forecast at the clock of `FCT-S01` in
`America/New_York` and expects 14 days elapsed and 16 remaining, and November has 30 days — so the
household's own date is the 14th, not the 15th. Midnight UTC on 15 November is 19:00 on the 14th in
New York, which is precisely the case `FCT-R02` and `SPD-R06` exist for: one instant is a different
date in the household's calendar, and every figure a forecast returns is read in the household's.
"""

from __future__ import annotations

import inspect
from datetime import timedelta

from spendle.forecast.domain.horizon import (
    MONTHS_A_FORECAST_COVERS,
    Horizon,
    Period,
    the_horizon_for,
    the_period_for,
)
from spendle.shared.domain.timezone import YearMonth
from tests.support.fixed_clock import FixedClock

HOUSEHOLD_ZONE = "America/New_York"
#: `FCT-S01`: the clock this phase reads at — midnight UTC on 15 November 2026, which is the evening
#: of the 14th where the household is.
THE_CLOCK = FixedClock.at(2026, 11, 15, 0, time_zone="UTC")
NOVEMBER = YearMonth(2026, 11)
OCTOBER = YearMonth(2026, 10)


def the_horizon(clock: FixedClock = THE_CLOCK, *, zone: str = HOUSEHOLD_ZONE) -> Horizon:
    """The horizon the household is given at `clock`, which is how every test here reads one."""
    return the_horizon_for(clock=clock, zone=zone)


def test_FCT_S01_the_horizon_is_the_current_month_and_the_three_after_it() -> None:
    """`FCT-S01`, `FCT-R01`: November 2026, December 2026, January 2027 and February 2027.

    Four periods, in that order, and no other month: the current one is the first, and the fourth is
    the last the horizon reaches.
    """
    horizon = the_horizon()

    assert horizon.months == (
        YearMonth(2026, 11),
        YearMonth(2026, 12),
        YearMonth(2027, 1),
        YearMonth(2027, 2),
    )
    assert horizon.reference_month == NOVEMBER
    assert len(horizon.periods) == 4
    assert [period.month for period in horizon.periods] == list(horizon.months)


def test_FCT_S02_the_current_period_is_in_progress_and_carries_its_days() -> None:
    """`FCT-S02`, `FCT-R02`: marked in progress, 14 days elapsed and 16 remaining.

    The two halves are the month's own length, so nothing is lost between them: 14 and 16 are the 30
    days of November, read where the household is.
    """
    current = the_horizon().current

    assert current.month == NOVEMBER
    assert current.is_in_progress
    assert (current.days_elapsed, current.days_remaining) == (14, 16)
    assert current.days_elapsed + current.days_remaining == current.days_in_month == 30


def test_FCT_S03_october_and_every_earlier_month_are_absent() -> None:
    """`FCT-S03`, `FCT-R05`: a month that is over is history, and a forecast does not carry it."""
    horizon = the_horizon()

    assert not horizon.covers(OCTOBER)
    assert not horizon.covers(YearMonth(2026, 9))
    assert not horizon.covers(YearMonth(2025, 11))
    assert OCTOBER not in horizon.months
    assert horizon.covers(NOVEMBER), "the month in progress is the one the horizon starts at"


def test_FCT_S04_two_reads_at_one_clock_are_identical_in_every_part() -> None:
    """`FCT-S04`, `FCT-R22`: the same stored data and the same reference date, the same answer.

    Every amount, every label and the ordering included — the two horizons are equal as values and
    hash as one, so nothing about a read depends on when it was taken.
    """
    first = the_horizon()
    second = the_horizon()

    assert first == second
    assert hash(first) == hash(second)
    assert first.periods == second.periods
    assert first.months == second.months
    assert [period.is_in_progress for period in first.periods] == [True, False, False, False]


def test_FCT_R01_three_months_follow_the_current_one_whatever_month_it_is() -> None:
    """`FCT-R01`: the horizon steps over a year boundary and lands four months along, every time."""
    december = the_horizon(FixedClock.at(2026, 12, 10, 12, time_zone="UTC"), zone="UTC")
    february = the_horizon(FixedClock.at(2028, 2, 10, 12, time_zone="UTC"), zone="UTC")

    assert december.months == (
        YearMonth(2026, 12),
        YearMonth(2027, 1),
        YearMonth(2027, 2),
        YearMonth(2027, 3),
    )
    assert february.months == (
        YearMonth(2028, 2),
        YearMonth(2028, 3),
        YearMonth(2028, 4),
        YearMonth(2028, 5),
    )
    assert MONTHS_A_FORECAST_COVERS == 3, "three months follow the current one, and no more"


def test_FCT_R02_a_month_that_has_not_begun_has_none_of_its_days_elapsed() -> None:
    """`FCT-R02` with `FCT-R16`: the three months after this one are whole, so nothing is scaled.

    `FCT-R16` scales the month running by the days left in it and leaves a future month whole, so
    a future period has to be able to say that none of it has gone: no days elapsed and all of them
    remaining.
    """
    for period in the_horizon().periods[1:]:
        assert not period.is_in_progress
        assert period.days_elapsed == 0
        assert period.days_remaining == period.days_in_month


def test_FCT_R02_the_horizon_starts_at_the_month_the_household_is_in() -> None:
    """`FCT-R02`, `SPD-R06`: late in UTC on the last day is still the household's own month.

    This is the rule behind the clock's own `FCT-S02` number, read the other way round: half past
    midnight UTC on 1 December is half past seven in the evening on 30 November in New York, so the
    household is still in November — and that month is over.
    """
    late = FixedClock.at(2026, 12, 1, 0, 30, time_zone="UTC")
    here = the_horizon(late)
    there = the_horizon(late, zone="UTC")

    assert here.reference_month == NOVEMBER
    assert (here.current.days_elapsed, here.current.days_remaining) == (30, 0)
    assert there.reference_month == YearMonth(2026, 12)
    assert there.months[-1] == YearMonth(2027, 3)


def test_FCT_R02_a_month_knows_its_own_length_a_leap_february_included() -> None:
    """`FCT-R02`: elapsed and remaining are the month's own days, and 2028's February has 29."""
    leap = the_horizon(FixedClock.at(2028, 2, 15, 12, time_zone="UTC"), zone="UTC")

    assert leap.current.month == YearMonth(2028, 2)
    assert leap.current.days_in_month == 29
    assert (leap.current.days_elapsed, leap.current.days_remaining) == (15, 14)


def test_FCT_R02_one_period_reads_the_same_alone_as_it_does_inside_a_horizon() -> None:
    """`FCT-R02`: a period is one month with its place in the calendar, read on its own or not."""
    inside = the_horizon().current
    alone = the_period_for(NOVEMBER, reference_month=NOVEMBER, clock=THE_CLOCK, zone=HOUSEHOLD_ZONE)
    ahead = the_period_for(
        YearMonth(2027, 2), reference_month=NOVEMBER, clock=THE_CLOCK, zone=HOUSEHOLD_ZONE
    )

    assert isinstance(alone, Period)
    assert alone == inside
    assert not ahead.is_in_progress
    assert (ahead.days_elapsed, ahead.days_remaining) == (0, 28)
    assert ahead.days_in_month == 28


def test_FCT_R03_the_horizon_follows_the_clock_rather_than_a_stored_value() -> None:
    """`FCT-R03`: moving the clock moves the horizon, so a value read once cannot be relied on."""
    clock = FixedClock.at(2026, 11, 15, 0, time_zone="UTC")
    before = the_horizon(clock)
    clock.advance(timedelta(days=20))
    after = the_horizon(clock)

    assert before.reference_month == NOVEMBER
    assert after.reference_month == YearMonth(2026, 12)
    assert after.months[-1] == YearMonth(2027, 3)
    assert before != after


def test_FCT_R04_a_horizon_is_worked_out_from_a_clock_and_a_zone_and_stored_nowhere() -> None:
    """`FCT-R04`, `SPD-R21`: there is nowhere for a stored forecast point to come from.

    The whole horizon is a function of the clock and the household's zone and of nothing else, so a
    read cannot be answered out of rows written earlier — which is what makes a stale forecast
    impossible rather than merely unlikely.
    """
    parameters = list(inspect.signature(the_horizon_for).parameters)

    assert parameters == ["clock", "zone"], "a horizon is worked out from the clock and the zone"
    assert isinstance(the_horizon(), Horizon)


def test_FCT_R05_the_horizon_stops_four_months_along() -> None:
    """`FCT-R05`: a month outside the four — before this one or past the fourth — is not in it."""
    horizon = the_horizon()

    assert not horizon.covers(YearMonth(2027, 3))
    assert not horizon.covers(YearMonth(2028, 2))
    assert horizon.covers(YearMonth(2027, 2)), "the fourth month is the last one covered"
