"""The clock and the household time zone: `SPD-R04` to `SPD-R07` (PLAN.md section 6, slice 0.3).

The fixed clock is the seam `FCT-R03` and `SPD-R05` name, and every month boundary is computed in
the household's zone, so a late-night transaction stays in its month.
"""

from __future__ import annotations

import ast
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from spendle.shared.domain.clock import SystemClock
from spendle.shared.domain.errors import InvalidDate, InvalidInstant, InvalidTimeZone
from spendle.shared.domain.timezone import (
    YearMonth,
    as_local_iso,
    current_year_month,
    days_elapsed,
    days_remaining,
    month_bounds,
    parse_zone,
    to_local,
)
from tests.support.fixed_clock import FixedClock

NEW_YORK = "America/New_York"
SRC = Path(__file__).resolve().parents[2] / "src" / "spendle"


def test_fixed_clock_stands_still_and_can_be_moved() -> None:
    """The test clock returns the instant it was given, in UTC, and moves only when told."""
    clock = FixedClock.at(2026, 11, 15, 12, time_zone="UTC")
    assert clock.now() == datetime(2026, 11, 15, 12, tzinfo=UTC)
    clock.advance(timedelta(days=1))
    assert clock.now() == datetime(2026, 11, 16, 12, tzinfo=UTC)


def test_fixed_clock_refuses_an_instant_with_no_zone() -> None:
    """An instant with no zone is refused, because an instant is stored in UTC (`SPD-R05`)."""
    with pytest.raises(ValueError, match="zone"):
        FixedClock(datetime(2026, 11, 15, 12))


def test_system_clock_answers_in_utc() -> None:
    """The real clock hands out an instant in UTC, which is what gets stored (`SPD-R05`)."""
    now = SystemClock().now()
    assert now.tzinfo is not None
    assert now.utcoffset() == timedelta(0)


def test_parse_zone_accepts_a_real_zone_and_refuses_an_invented_one() -> None:
    """`SPD-R07`: the household's zone is a real zone name, and a typo is refused by name."""
    zone = parse_zone(NEW_YORK)
    assert isinstance(zone, ZoneInfo)
    assert zone.key == NEW_YORK
    with pytest.raises(InvalidTimeZone):
        parse_zone("Mars/Olympus_Mons")
    with pytest.raises(InvalidTimeZone):
        parse_zone("")


def test_to_local_renders_an_instant_in_the_households_zone() -> None:
    """`SPD-R05`: an instant is stored in UTC and shown in the household's zone, across DST."""
    winter = datetime(2026, 11, 15, 17, 30, tzinfo=UTC)
    summer = datetime(2026, 7, 15, 17, 30, tzinfo=UTC)
    assert to_local(winter, NEW_YORK).strftime("%Y-%m-%d %H:%M %z") == "2026-11-15 12:30 -0500"
    assert to_local(summer, NEW_YORK).strftime("%Y-%m-%d %H:%M %z") == "2026-07-15 13:30 -0400"


def test_to_local_refuses_an_instant_with_no_zone() -> None:
    """A naive instant cannot be converted, and saying so beats guessing a zone."""
    with pytest.raises(InvalidInstant):
        to_local(datetime(2026, 11, 15, 17, 30), NEW_YORK)


def test_as_local_iso_renders_the_household_zone() -> None:
    """`SPD-R05`: the rendering names the offset the household sees, not the one UTC has."""
    assert (
        as_local_iso(datetime(2026, 11, 15, 17, 30, tzinfo=UTC), NEW_YORK)
        == "2026-11-15T12:30:00-05:00"
    )


def test_year_month_walks_the_calendar() -> None:
    """A month is a pair of numbers, and stepping over a year boundary is exact."""
    month = YearMonth(2026, 11)
    assert str(month) == "2026-11"
    assert month.next() == YearMonth(2026, 12)
    assert month.next().next() == YearMonth(2027, 1)
    assert month.previous() == YearMonth(2026, 10)
    assert YearMonth(2026, 1).previous() == YearMonth(2025, 12)
    assert YearMonth.from_date(datetime(2026, 11, 30).date()) == month


def test_year_month_knows_its_days() -> None:
    """`FCT-R02`: a month knows its length, including a leap February."""
    assert YearMonth(2026, 2).days_in_month == 28
    assert YearMonth(2024, 2).days_in_month == 29
    assert YearMonth(2026, 11).days_in_month == 30
    assert YearMonth(2026, 11).contains(datetime(2026, 11, 1).date())
    assert not YearMonth(2026, 11).contains(datetime(2026, 12, 1).date())
    with pytest.raises(InvalidDate):
        YearMonth(2026, 13)


def test_current_month_is_the_month_in_the_households_zone() -> None:
    """`SPD-R06`: "this month" is the month where the household is, not where UTC is."""
    # 02:00 UTC on the 1st is still 22:00 on the last day of October in New York.
    clock = FixedClock.at(2026, 11, 1, 2, time_zone="UTC")
    assert current_year_month(clock, NEW_YORK) == YearMonth(2026, 10)
    assert current_year_month(clock, "UTC") == YearMonth(2026, 11)


def test_month_bounds_are_the_households_midnights() -> None:
    """`SPD-R06`: a period boundary is midnight in the household's zone, DST included."""
    start, end = month_bounds(YearMonth(2026, 11), NEW_YORK)
    assert start == datetime(2026, 11, 1, 4, 0, tzinfo=UTC)  # 00:00 EDT
    assert end == datetime(2026, 12, 1, 5, 0, tzinfo=UTC)  # 00:00 EST
    assert (end - start).days == 30


def test_days_elapsed_and_remaining_in_the_households_zone() -> None:
    """`FCT-R02`: the current month carries its days elapsed and its days remaining."""
    clock = FixedClock.at(2026, 11, 15, 12, time_zone=NEW_YORK)
    month = YearMonth(2026, 11)
    assert days_elapsed(month, clock, NEW_YORK) == 15
    assert days_remaining(month, clock, NEW_YORK) == 15


def test_days_are_clamped_to_the_month_they_are_asked_about() -> None:
    """A month that is over reads as full, and one that has not begun reads as empty."""
    clock = FixedClock.at(2026, 11, 15, 12, time_zone=NEW_YORK)
    assert days_elapsed(YearMonth(2026, 10), clock, NEW_YORK) == 31
    assert days_remaining(YearMonth(2026, 10), clock, NEW_YORK) == 0
    assert days_elapsed(YearMonth(2027, 1), clock, NEW_YORK) == 0
    assert days_remaining(YearMonth(2027, 1), clock, NEW_YORK) == 31


def test_nothing_reads_the_system_time_outside_the_clock() -> None:
    """`FCT-R03`, `SPD-R05`: only the clock itself asks the system for the time."""
    offenders: list[str] = []
    for path in sorted(SRC.rglob("*.py")):
        if path.name == "clock.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = ast.unparse(node.func)
            if name in {
                "datetime.now",
                "datetime.utcnow",
                "datetime.today",
                "date.today",
                "time.time",
                "time.monotonic",
                "time.localtime",
            }:
                offenders.append(f"{path.relative_to(SRC)}:{node.lineno}: {name}()")
    assert offenders == [], f"the system time is read outside the clock: {offenders}"
