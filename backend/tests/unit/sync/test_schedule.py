"""When the day's sync happens and how often one may be started: `SYN-R21`, `SYN-R22`, `SYN-R46`.

No route, no socket and no database. What an hour *means* is a rule over instants, and which day a
household's sync is owed on is the household's own day rather than UTC's — a distinction that is an
hour or two wide for part of the year and is the whole reason the rule takes a zone. `SYN-S20`,
`SYN-S21`, `SYN-S26` and `SYN-S28` are this rule as a caller meets it, in
`tests/integration/sync/test_scheduling.py`: a refusal has to be answered and a day's work has to be
run for those to exist.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from spendle.sync.domain.errors import SyncTooSoon
from spendle.sync.domain.schedule import (
    MANUAL_LIMIT,
    NotRun,
    next_sync_allowed_at,
    require_an_hour_has_passed,
    todays_sync_hour,
    why_not_owed,
)

#: The zone the household of the tests is set up in (`tests.support.api.SETUP_FIELDS`), which is not
#: UTC on purpose: a sync hour read in UTC would be a different local hour.
NEW_YORK = "America/New_York"
#: A zone east of UTC, so an offset is not always negative and a test cannot pass by keeping a sign.
AUCKLAND = "Pacific/Auckland"
#: `SYN-R21`'s default, which is the hour `.env.example` declares as `DEFAULT_SYNC_HOUR`.
SYNC_HOUR = 6
#: 06:00 on 28 November 2026 where the household is, which is 11:00 UTC — `SYN-S20`'s own moment.
THE_HOUR = datetime(2026, 11, 28, 11, 0, tzinfo=UTC)
#: The same local hour in July, when New York is on daylight time: 06:00 is 10:00 UTC, not 11:00.
THE_HOUR_IN_JULY = datetime(2026, 7, 28, 10, 0, tzinfo=UTC)
#: `SYN-S21`'s own moments: a manual sync at 09:00 local, a request at 09:30, and 10:00.
NINE = datetime(2026, 11, 28, 14, 0, tzinfo=UTC)
HALF_PAST_NINE = datetime(2026, 11, 28, 14, 30, tzinfo=UTC)
TEN = datetime(2026, 11, 28, 15, 0, tzinfo=UTC)


def test_SYN_R22_the_manual_limit_is_one_hour() -> None:
    """`SYN-R22`: at most once an hour per connection, which is the protocol's own request limit.

    `docs/research/discovery.md` records the protocol asking for at least an hour between requests,
    and `SYN-R22` turns that into the household's rule: the limit is a named constant rather than a
    number written into a comparison.
    """
    assert MANUAL_LIMIT.total_seconds() == 3600, "an hour, in seconds"
    assert next_sync_allowed_at(NINE) == TEN


def test_SYN_S21_a_second_manual_sync_inside_the_hour_is_refused_naming_the_next_one() -> None:
    """`SYN-S21`, `SYN-R22`, `SYN-R46`: refused at 09:30, and the refusal says 10:00.

    The hour is between requests rather than between successes, so the moment the first sync *began*
    is what the next one is measured from — the only reading under which clicking repeatedly against
    a bank that is failing cannot hammer it. The sentence names the time in the household's own
    zone, because that is the clock the Owner reading it keeps.
    """
    with pytest.raises(SyncTooSoon) as refusal:
        require_an_hour_has_passed(HALF_PAST_NINE, last_run_at=NINE, zone=NEW_YORK)

    assert refusal.value.next_allowed_at == TEN
    assert refusal.value.last_run_at == NINE
    assert "10:00" in refusal.value.message
    assert "28 Nov 2026" in refusal.value.message


def test_SYN_S21_the_moment_the_hour_is_up_the_sync_is_allowed() -> None:
    """`SYN-S21`: "WHEN it is requested at 10:00, THEN it runs" — that moment is the boundary.

    An hour after the last attempt the sync is allowed, and not a second later: the refusal is about
    the hour *between* requests, and one that still refused at ten o'clock would be a different rule
    from the one `SYN-R22` states. Neither call raises, and that is the whole assertion: the rule's
    answer to a moment it allows is to return.
    """
    require_an_hour_has_passed(TEN, last_run_at=NINE, zone=NEW_YORK)
    exactly_an_hour = TEN - MANUAL_LIMIT
    require_an_hour_has_passed(TEN, last_run_at=exactly_an_hour, zone=NEW_YORK)


def test_SYN_R22_a_connection_that_has_never_been_synced_may_be_synced_at_once() -> None:
    """`SYN-R22`: the limit is on the hour after an attempt, and a connection with none is free.

    A connection that has just been claimed has never called the bank, so there is no hour to wait
    for: refusing it would be inventing a sync that did not happen, and the rule says so by
    returning rather than by raising.
    """
    require_an_hour_has_passed(NINE, last_run_at=None, zone=NEW_YORK)


@pytest.mark.parametrize(
    ("zone", "moment", "expected"),
    [
        (NEW_YORK, THE_HOUR, "2026-11-28T11:00:00+00:00"),
        # East of UTC, and far enough east that the household's 28th has already begun in UTC terms.
        (AUCKLAND, datetime(2026, 11, 27, 17, 0, tzinfo=UTC), "2026-11-27T17:00:00+00:00"),
        ("UTC", THE_HOUR, "2026-11-28T06:00:00+00:00"),
    ],
)
def test_SYN_R21_todays_sync_hour_is_the_households_own_hour(
    zone: str, moment: datetime, expected: str
) -> None:
    """`SYN-R21`, `SPD-R06`: 06:00 means 06:00 where the household is, on the household's own day.

    Read back in the household's zone, the instant is the hour the rule names, whichever side of UTC
    that household is on. In Auckland the household's 28 November begins while it is still the 27th
    in UTC, which is why the day a sync is owed on cannot be read from a UTC date.
    """
    assert todays_sync_hour(moment, zone=zone, sync_hour=SYNC_HOUR).isoformat() == expected


def test_SYN_R21_the_sync_hour_follows_daylight_saving() -> None:
    """`SYN-R21`, `SPD-R05`: the same local hour is two different UTC instants across the year.

    Six in the morning in New York is 10:00 UTC in July and 11:00 UTC in November, and both are the
    household's own 06:00: the hour is a *local* rule, so it is resolved with the offset the zone
    has on the day the sync is owed on rather than with one offset kept for the year.
    """
    assert todays_sync_hour(THE_HOUR_IN_JULY, zone=NEW_YORK, sync_hour=SYNC_HOUR) == (
        THE_HOUR_IN_JULY
    )
    assert todays_sync_hour(THE_HOUR, zone=NEW_YORK, sync_hour=SYNC_HOUR) == THE_HOUR
    assert THE_HOUR_IN_JULY != THE_HOUR


def test_SYN_R21_the_day_is_owed_once_the_households_hour_has_come() -> None:
    """`SYN-R21`: before the hour, today's run has not come; at the hour, it is owed.

    A connection that has never synced is the plain case: nothing has run at all, so what stands
    between it and its sync is the hour itself and nothing else.
    """
    before = why_not_owed(
        THE_HOUR - timedelta(minutes=1),
        zone=NEW_YORK,
        sync_hour=SYNC_HOUR,
        last_attempt_at=None,
    )

    assert before is NotRun.BEFORE_THE_HOUR
    assert why_not_owed(THE_HOUR, zone=NEW_YORK, sync_hour=SYNC_HOUR, last_attempt_at=None) is None


def test_SYN_R21_a_connection_already_synced_since_the_hour_is_not_owed_a_second_run() -> None:
    """`SYN-R21`: once a day, so an attempt since today's hour settles the day.

    A job that runs more often than daily — a worker restarting, or a pass every few minutes — must
    start nothing extra, and the fact that decides that is the connection's own last attempt rather
    than a note somewhere that a day has been dealt with. Yesterday's attempt is not today's, so
    that connection is owed again.
    """
    already = why_not_owed(
        THE_HOUR + timedelta(minutes=5),
        zone=NEW_YORK,
        sync_hour=SYNC_HOUR,
        last_attempt_at=THE_HOUR,
    )
    yesterday = why_not_owed(
        THE_HOUR + timedelta(minutes=5),
        zone=NEW_YORK,
        sync_hour=SYNC_HOUR,
        last_attempt_at=THE_HOUR - timedelta(days=1),
    )

    assert already is NotRun.ALREADY_SYNCED_TODAY
    assert yesterday is None
