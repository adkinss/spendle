"""When the day's run is owed: `INS-R09`'s "once a day", as this area's own rule (slice 7.4g3).

`INS-R09` has the engine run once a day, and what "a day" is for a household is `SYN-R21`'s own
subject: the household's *own* day, at the hour it set, in its own zone (`SPD-R06`, `OPS-R16`). So
this rule is the sync's arithmetic asked of the engine's own runs — the hour resolved with the
offset the household's zone has on that day, and the run that settles the day being one the hour has
reached. `OPS-R32` names two hours and the insights run has none of its own, so the hour handed here
is the household's sync hour; which hour that is, is the composition's to know and this file's to
be told.

Nothing here reads a clock of its own. Every call is handed the instant it is about (`FCT-R03`).
"""

from __future__ import annotations

from datetime import UTC, datetime

from spendle.insights.domain.the_day import NotRun, why_not_owed

#: `SPD-R05`, `OPS-R32`: the household this rule is about — the zone `api.SETUP_FIELDS` sets up
#: with, and the hour `DEFAULT_SYNC_HOUR` gives it. 06:00 there is 11:00 UTC in December and 10:00
#: UTC in July, which is what the last test in this file is about.
NEW_YORK = "America/New_York"
THE_HOUR = 6
#: `INS-R09`: four moments of one household's own day as instants — 05:00, 06:00, 13:00 where it is.
BEFORE_THE_HOUR = datetime(2026, 12, 16, 10, 0, tzinfo=UTC)
AT_THE_HOUR = datetime(2026, 12, 16, 11, 0, tzinfo=UTC)
LATER_THE_SAME_DAY = datetime(2026, 12, 16, 18, 0, tzinfo=UTC)
YESTERDAYS_HOUR = datetime(2026, 12, 15, 11, 0, tzinfo=UTC)
#: The same hour of a July day, with the offset the zone has then (`SPD-R06`): EDT, not EST.
A_JULY_DAY = datetime(2026, 7, 16, 10, 0, tzinfo=UTC)


def test_INS_R09_before_the_households_hour_todays_run_is_not_yet_owed() -> None:
    """`INS-R09`, `OPS-R16`: the day's run is the household's hour's, and it has not come."""
    assert (
        why_not_owed(BEFORE_THE_HOUR, zone=NEW_YORK, hour=THE_HOUR, last_run_at=None)
        is NotRun.BEFORE_THE_HOUR
    )


def test_INS_R09_the_hour_itself_is_the_moment_the_day_turns() -> None:
    """`INS-R09`: at the hour, and with no run behind it, today's run is owed."""
    assert why_not_owed(AT_THE_HOUR, zone=NEW_YORK, hour=THE_HOUR, last_run_at=None) is None


def test_INS_R09_a_run_the_hour_has_reached_settles_today() -> None:
    """`INS-R09`: "once a day" — a run at or since the hour is the day's, and there is no second.

    This is the point of the record and of this rule: the sync's own trigger (`INS-R09`'s first
    moment) runs the engine at the household's hour, and a later pass of the day's job sees that
    run and asks for nothing.
    """
    assert (
        why_not_owed(LATER_THE_SAME_DAY, zone=NEW_YORK, hour=THE_HOUR, last_run_at=AT_THE_HOUR)
        is NotRun.ALREADY_RUN_TODAY
    )


def test_INS_R09_a_run_of_yesterday_does_not_settle_today() -> None:
    """`INS-R09`: the record is read for the day it is in — yesterday's run is not today's."""
    assert (
        why_not_owed(LATER_THE_SAME_DAY, zone=NEW_YORK, hour=THE_HOUR, last_run_at=YESTERDAYS_HOUR)
        is None
    )


def test_INS_R09_a_run_the_hour_beats_leaves_the_days_run_still_to_happen() -> None:
    """`INS-R09`: a run before the hour is a run of the same day, and not the day's own.

    An import or a manual sync at 05:00 runs the engine (`INS-R09`'s other two moments), and the
    household's hour has still to come. What is settled is *the hour's* run, so today's is still
    owed — which is what the hour in `OPS-R32` means, and the day is not counted twice in any other
    sense: both runs read the same rows and the same day, so the second answers what the first did.
    """
    assert (
        why_not_owed(LATER_THE_SAME_DAY, zone=NEW_YORK, hour=THE_HOUR, last_run_at=BEFORE_THE_HOUR)
        is None
    )


def test_INS_R09_the_hour_is_the_households_own_and_moves_with_its_zone() -> None:
    """`SPD-R06`, `OPS-R16`: 06:00 is 10:00 UTC in July and 11:00 UTC in December.

    The same instant of a July day, resolved in the same zone, *is* the hour, because New York is on
    daylight time then — so a rule written against a fixed offset would call this day's run owed an
    hour early, every day of half the year.
    """
    assert why_not_owed(A_JULY_DAY, zone=NEW_YORK, hour=THE_HOUR, last_run_at=None) is None
