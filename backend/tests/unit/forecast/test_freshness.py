"""How fresh a forecast's synced input is: `FCT-R30`, `SPD-R24`, `FCT-R25`.

The rules are `spendle.forecast.domain.freshness`: the instant of the household's last successful
sync, and its age measured at the instant the forecast is read. Both are facts of one record
(`SYN-R07`), which is why nothing here needs a database — what a *sync* is, and when one succeeded,
is `003`'s business and `tests/integration/forecast/test_basis.py` reads a real one.

The distinction the rule turns on is the one `FCT-R25` draws: a household nothing has ever synced
for has no age at all rather than an age of nought, because "never succeeded" and "succeeded a
moment ago" are opposite answers and a nought cannot tell them apart.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from spendle.forecast.domain.freshness import Freshness, the_freshness_of, the_next_sync
from spendle.shared.domain.syncing import SyncedData

NOW = datetime(2026, 11, 15, 0, 0, tzinfo=UTC)
TWENTY_HOURS_AGO = NOW - timedelta(hours=20)
NEW_YORK = "America/New_York"
#: `SYN-R21`: the household's sync hour, which is the default one.
SIX = 6


def test_FCT_R30_the_age_is_the_distance_from_the_last_successful_sync_to_the_read() -> None:
    """`FCT-R30`, `FCT-S28`: a sync twenty hours before the reading is twenty hours old.

    The age is the one fact the rule adds to the sync's own instant: the instant says *when*, and
    the age says how much time a reader is being asked to trust, which is what `SPD-R24` puts on
    every screen showing synced data.
    """
    freshness = the_freshness_of(SyncedData(last_successful_sync_at=TWENTY_HOURS_AGO), read_at=NOW)

    assert freshness.last_successful_sync_at == TWENTY_HOURS_AGO
    assert freshness.age == timedelta(hours=20)
    assert freshness.has_never_succeeded is False


def test_FCT_R30_a_household_nothing_has_ever_synced_for_has_no_age() -> None:
    """`FCT-R25`, `FCT-S22`: nothing has succeeded, and the answer says so rather than "0 hours".

    A household with no connection, or one whose every call has failed, has no successful sync to
    name. Reporting an age of nought would say the opposite — that the data is as fresh as it can be
    — so the record carries no instant and no age, and `has_never_succeeded` is what a reader turns
    that into.
    """
    freshness = the_freshness_of(SyncedData(last_successful_sync_at=None), read_at=NOW)

    assert freshness.last_successful_sync_at is None
    assert freshness.age is None
    assert freshness.has_never_succeeded is True


def test_FCT_R30_a_sync_read_the_moment_it_happened_is_not_a_household_never_synced_for() -> None:
    """`FCT-R25`: an age of nothing is not the same answer as no sync at all.

    The two are one subtraction apart and read alike, which is exactly why they are two facts: a
    sync that has just succeeded is nought hours old and has succeeded, and a sync that has never
    succeeded has no age to be nought.
    """
    freshness = the_freshness_of(SyncedData(last_successful_sync_at=NOW), read_at=NOW)

    assert freshness.age == timedelta(0)
    assert freshness.has_never_succeeded is False
    assert freshness == Freshness(last_successful_sync_at=NOW, read_at=NOW)


def test_FCT_S35_the_next_sync_is_tomorrows_hour_once_todays_has_passed() -> None:
    """`FCT-S35`, `FCT-R30`, `SYN-R21`: at 19:00 on the 14th, the next sync is 06:00 on the 15th.

    Midnight UTC is the evening before in New York, so that day's 06:00 has gone and the next one
    is the following morning: 11:00 UTC, eleven hours away.
    """
    synced = SyncedData(last_successful_sync_at=TWENTY_HOURS_AGO, sync_hour=SIX)

    next_sync = the_next_sync(synced, after=NOW, zone=NEW_YORK)
    freshness = the_freshness_of(synced, read_at=NOW, next_sync_at=next_sync)

    assert next_sync == datetime(2026, 11, 15, 11, 0, tzinfo=UTC)
    assert freshness.next_sync_at == next_sync
    assert freshness.until_next_sync == timedelta(hours=11)


def test_FCT_S35_the_next_sync_is_todays_hour_while_it_has_not_passed() -> None:
    """`FCT-S35`: at 04:00 on the 15th, local, the next sync is 06:00 the same day, 2 hours away."""
    four_in_the_morning = datetime(2026, 11, 15, 9, 0, tzinfo=UTC)
    synced = SyncedData(last_successful_sync_at=TWENTY_HOURS_AGO, sync_hour=SIX)

    next_sync = the_next_sync(synced, after=four_in_the_morning, zone=NEW_YORK)
    freshness = the_freshness_of(synced, read_at=four_in_the_morning, next_sync_at=next_sync)

    assert next_sync == datetime(2026, 11, 15, 11, 0, tzinfo=UTC)
    assert freshness.until_next_sync == timedelta(hours=2)


def test_FCT_R30_the_next_sync_is_counted_by_the_local_day_across_a_clock_change() -> None:
    """`FCT-R30`, `SPD-R06`: the morning the clocks go back still syncs at 06:00 on its own clock.

    New York leaves daylight time at 02:00 on Sunday 1 November 2026. Read at 08:00 on the 31st
    (12:00 UTC), the next 06:00 is the 1st's, which is 11:00 UTC; adding a day to the 31st's 06:00
    (10:00 UTC) would land at 05:00 on the new clock.
    """
    the_31st_at_eight = datetime(2026, 10, 31, 12, 0, tzinfo=UTC)
    synced = SyncedData(last_successful_sync_at=None, sync_hour=SIX)

    assert the_next_sync(synced, after=the_31st_at_eight, zone=NEW_YORK) == datetime(
        2026, 11, 1, 11, 0, tzinfo=UTC
    )


def test_FCT_R30_the_hour_itself_is_the_next_sync_and_not_tomorrows() -> None:
    """`FCT-R30`, `SYN-R21`: read on the hour, the day's sync is due now rather than a day away.

    `SYN-R21`'s job owes the day's run from the hour on, so the hour is the sync that is next.
    """
    on_the_hour = datetime(2026, 11, 15, 11, 0, tzinfo=UTC)
    synced = SyncedData(last_successful_sync_at=None, sync_hour=SIX)

    assert the_next_sync(synced, after=on_the_hour, zone=NEW_YORK) == on_the_hour


def test_FCT_S36_no_sync_is_scheduled_when_no_connection_can_sync() -> None:
    """`FCT-S36`, `FCT-R30`, `SYN-R26`: with no hour to sync at, no next sync and no time until it.

    The sync area answers with no hour when no connection can run, whether because there is none or
    because each is waiting on its Owner, so the forecast names no next sync.
    """
    synced = SyncedData(last_successful_sync_at=TWENTY_HOURS_AGO, sync_hour=None)

    next_sync = the_next_sync(synced, after=NOW, zone=NEW_YORK)
    freshness = the_freshness_of(synced, read_at=NOW, next_sync_at=next_sync)

    assert next_sync is None
    assert freshness.next_sync_at is None
    assert freshness.until_next_sync is None
