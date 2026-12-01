"""The window a sync asks for, as a rule: `SYN-R23` with `SPD-R05` and `SPD-R06` (slice 3.6).

No route, no socket and no database. What a test holds is the pair of instants the protocol's
`start-date` and `end-date` are made of, and every boundary is midnight where the household is — not
midnight in UTC, which is the same instant only by accident. `SYN-S22` and `SYN-S23` are this rule
as the bank sees it, in the query of one request, and they live in
`tests/integration/sync/test_syncing.py`: a request has to be sent to exist.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time

import pytest

from spendle.shared.domain.errors import InvalidInstant
from spendle.shared.domain.timezone import start_of_day, to_local
from spendle.sync.domain.window import FIRST_SYNC_DAYS, OVERLAP_DAYS, window_for

#: The zone the household of the tests is set up in (`tests.support.api.SETUP_FIELDS`), which is not
#: UTC on purpose: a boundary read in UTC would be another day for part of the year.
NEW_YORK = "America/New_York"
#: A zone east of UTC, so a boundary's offset is not always negative and a test cannot pass by
#: keeping the sign of the other one.
AUCKLAND = "Pacific/Auckland"
#: `SYN-S22` and `SYN-S23`'s own day, and the last successful sync `S23` names.
SYNC_DAY = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
LAST_SUCCESS = datetime(2026, 11, 27, 11, 14, tzinfo=UTC)


def test_SYN_R23_the_two_spans_the_rule_names() -> None:
    """`SYN-R23`: seven days of overlap, and ninety days for a connection that has never synced."""
    assert (OVERLAP_DAYS, FIRST_SYNC_DAYS) == (7, 90)


def test_SYN_R23_a_first_sync_asks_for_the_last_ninety_days() -> None:
    """`SYN-R23`: no last success, so the window starts ninety days before today's household date.

    The instants are `SYN-S22`'s: a sync on 28 November 2026 asks from 30 August, both at midnight
    in New York, which is 04:00 UTC in August and 05:00 UTC in November — the same local midnight,
    two different offsets, because the zone is what the boundary is measured in.
    """
    window = window_for(now=SYNC_DAY, last_successful_sync_at=None, zone=NEW_YORK)

    assert window.since == start_of_day(date(2026, 8, 30), NEW_YORK)
    assert window.until == start_of_day(date(2026, 11, 28), NEW_YORK)
    assert window.since == datetime(2026, 8, 30, 4, 0, tzinfo=UTC)
    assert window.until == datetime(2026, 11, 28, 5, 0, tzinfo=UTC)


def test_SYN_R23_a_later_sync_overlaps_the_last_one_by_seven_days() -> None:
    """`SYN-R23`, `SYN-S23`: start-date is the start of the day seven days before the last success.

    A transaction that posted late is still caught, which is the whole of the overlap: the
    connection synced on the 27th and asks again from the 20th.
    """
    window = window_for(now=SYNC_DAY, last_successful_sync_at=LAST_SUCCESS, zone=NEW_YORK)

    assert window.since == start_of_day(date(2026, 11, 20), NEW_YORK)
    assert window.until == start_of_day(date(2026, 11, 28), NEW_YORK)


def test_SYN_R23_the_last_success_is_read_as_a_household_date_and_not_as_a_utc_one() -> None:
    """`SYN-R23` with `SPD-R06`: which day the last sync was on is the household's day, not UTC's.

    The instant is 02:00 UTC on the 28th, which is 21:00 on the 27th in New York: the overlap starts
    on the 20th, and a window measured in UTC would have started on the 21st. An hour of the day is
    all it takes for the two readings to differ, which is what the rule is for.
    """
    just_after_midnight_utc = datetime(2026, 11, 28, 2, 0, tzinfo=UTC)

    window = window_for(
        now=SYNC_DAY, last_successful_sync_at=just_after_midnight_utc, zone=NEW_YORK
    )

    assert to_local(just_after_midnight_utc, NEW_YORK).date() == date(2026, 11, 27)
    assert window.since == start_of_day(date(2026, 11, 20), NEW_YORK)
    assert window.since != start_of_day(date(2026, 11, 21), NEW_YORK)


@pytest.mark.parametrize(
    ("zone", "since", "until"),
    [
        (NEW_YORK, "2026-11-20T05:00+00:00", "2026-11-28T05:00+00:00"),
        (AUCKLAND, "2026-11-20T11:00+00:00", "2026-11-28T11:00+00:00"),
        ("UTC", "2026-11-20T00:00+00:00", "2026-11-28T00:00+00:00"),
    ],
)
def test_SYN_R23_every_boundary_is_midnight_where_the_household_is(
    zone: str, since: str, until: str
) -> None:
    """`SYN-R23` with `SPD-R06`: both ends of the window are the household's own midnight.

    Read back in the household's zone — whichever side of UTC it is on — each instant is midnight on
    the day the rule names *for that household*, and the three zones here do not give the same UTC
    instants: the last success of 27 November 11:14 UTC is the 27th in New York and the 28th in
    Auckland, so one connection's seven days begin a day apart. That is the rule, and it is why the
    boundary is a household midnight rather than a UTC one.
    """
    window = window_for(now=SYNC_DAY, last_successful_sync_at=LAST_SUCCESS, zone=zone)

    assert (window.since, window.until) == (
        datetime.fromisoformat(since),
        datetime.fromisoformat(until),
    )
    assert to_local(window.since, zone).time() == time(0, 0)
    assert to_local(window.until, zone).time() == time(0, 0)
    assert to_local(window.until, zone).date() == to_local(SYNC_DAY, zone).date()


def test_SYN_R23_an_instant_with_no_zone_is_refused() -> None:
    """`SPD-R05`: an instant is stored in UTC, so a window cannot be measured from a naive one.

    The clock of `FCT-R03` always hands over an aware instant, so this is the net under a caller
    that built its own rather than the application's own way of reading the time.
    """
    with pytest.raises(InvalidInstant):
        window_for(now=datetime(2026, 11, 28, 12, 0), last_successful_sync_at=None, zone=NEW_YORK)
