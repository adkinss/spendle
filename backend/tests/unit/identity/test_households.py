"""The household itself: `IDN-R01` to `IDN-R04` and the currency of `IDN-R03`.

These are the pure rules of first-run setup. The household is a singleton, so the rule that only one
can exist is not here: it belongs to the schema, where the test of slice 1.2 holds it
(`tests/integration/identity/test_schema.py`).
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from spendle.identity.domain.errors import InvalidHouseholdName, InvalidSyncHour
from spendle.identity.domain.households import (
    CURRENCY,
    DEFAULT_SYNC_HOUR,
    Household,
    check_household_name,
    check_household_time_zone,
    check_sync_hour,
    new_household,
)
from spendle.shared.domain.errors import InvalidTimeZone

NOW = datetime(2026, 11, 29, 12, tzinfo=UTC)


def test_IDN_R02_a_household_name_is_required_and_carries_no_surrounding_space() -> None:
    """`IDN-R02`: the name is required; what a member typed around it is not part of it."""
    assert check_household_name("  The Smiths  ") == "The Smiths"


@pytest.mark.parametrize("given", ["", "   ", "\t\n"])
def test_IDN_R02_a_blank_household_name_is_refused(given: str) -> None:
    """A name of nothing but space cannot name a household, and the refusal says which field."""
    with pytest.raises(InvalidHouseholdName) as refusal:
        check_household_name(given)
    assert refusal.value.field == "household_name"


def test_IDN_R02_the_household_time_zone_is_a_name_a_zone_answers_to() -> None:
    """`SPD-R07`: the display time zone is one zone, named as the database holds it."""
    assert check_household_time_zone("America/New_York") == "America/New_York"
    assert check_household_time_zone("UTC") == "UTC"


@pytest.mark.parametrize("given", ["Mars/Olympus", "", "New York"])
def test_IDN_R02_a_zone_no_zone_answers_to_is_refused(given: str) -> None:
    """A time zone that does not exist would move every month boundary, so it is refused."""
    with pytest.raises(InvalidTimeZone):
        check_household_time_zone(given)


def test_IDN_R03_a_new_household_is_usd_and_nothing_else() -> None:
    """`IDN-R03`: setup carries no currency, and what a household holds is USD."""
    household = new_household(
        id="household-1", name="The Smiths", time_zone="America/New_York", now=NOW
    )
    assert household.currency == CURRENCY == "USD"
    assert household.created_at == NOW


def test_IDN_R02_a_new_household_holds_the_facts_the_rule_names() -> None:
    """`IDN-R02`: an id, the name as it was checked, the zone and the instant it was made."""
    household = new_household(
        id="household-1", name="  The Smiths ", time_zone="America/Chicago", now=NOW
    )
    assert household == Household(
        id="household-1",
        name="The Smiths",
        currency=CURRENCY,
        time_zone="America/Chicago",
        created_at=NOW,
        sync_hour=DEFAULT_SYNC_HOUR,
    )


@pytest.mark.parametrize("given", [0, 6, 23])
def test_SYN_R21_a_sync_hour_is_an_hour_of_the_day(given: int) -> None:
    """`SYN-R21`: 0 to 23 on the household's clock, and midnight and eleven at night are hours."""
    assert check_sync_hour(given) == given


@pytest.mark.parametrize("given", [-1, 24, 99])
def test_SYN_R21_an_hour_that_is_not_one_of_a_days_is_refused(given: int) -> None:
    """`SYN-R21`, `SYN-R46`: the server refuses an hour it could not run at, naming the field."""
    with pytest.raises(InvalidSyncHour) as refusal:
        check_sync_hour(given)
    assert refusal.value.field == "sync_hour"
    assert str(given) in refusal.value.message


def test_SYN_R21_a_new_household_starts_at_the_instances_default_hour() -> None:
    """`SYN-R21`: a household starts at 06:00, which is what `DEFAULT_SYNC_HOUR` documents.

    The hour is the instance's default until an Owner changes it, so a freshly set-up household is
    synced at the hour `.env.example` names rather than at an hour nobody chose.
    """
    household = new_household(
        id="household-1", name="The Smiths", time_zone="America/New_York", now=NOW
    )
    assert (DEFAULT_SYNC_HOUR, household.sync_hour) == (6, 6)
    assert (
        new_household(
            id="household-2",
            name="The Smiths",
            time_zone="America/New_York",
            now=NOW,
            sync_hour=3,
        ).sync_hour
        == 3
    )
