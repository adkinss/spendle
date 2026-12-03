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

from spendle.forecast.domain.freshness import Freshness, the_freshness_of
from spendle.shared.domain.syncing import SyncedData

NOW = datetime(2026, 11, 15, 0, 0, tzinfo=UTC)
TWENTY_HOURS_AGO = NOW - timedelta(hours=20)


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
