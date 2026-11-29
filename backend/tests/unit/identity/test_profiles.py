"""A member's own display zone, and the zone a request is resolved to: `IDN-R13`, `IDN-R48`.

These are the pure rules of the viewer identity: the zone a member sets is validated where every
other name is validated, and the zone a request carries is the member's own or, when they have none,
the household's. Nothing here needs a database, which is why the rules are functions rather than
queries.
"""

from __future__ import annotations

import pytest

from spendle.identity.domain.credentials import check_display_name
from spendle.identity.domain.errors import InvalidDisplayName
from spendle.identity.domain.members import check_time_zone, display_time_zone
from spendle.shared.domain.errors import InvalidTimeZone

HOUSEHOLD_ZONE = "America/New_York"


def test_IDN_R13_a_zone_a_member_sets_is_a_real_zone_and_null_means_the_households() -> None:
    """`IDN-R13`: the zone a member may change is one the zone database knows; null is a value."""
    assert check_time_zone("Europe/Paris") == "Europe/Paris"
    assert check_time_zone(None) is None
    with pytest.raises(InvalidTimeZone):
        check_time_zone("Mars/Olympus_Mons")


def test_IDN_R48_the_zone_a_request_carries_is_the_members_own_or_the_households() -> None:
    """`IDN-R48`: with no zone of their own a member follows the house, and the viewer says so."""
    assert display_time_zone(None, household_zone=HOUSEHOLD_ZONE) == HOUSEHOLD_ZONE
    assert display_time_zone("Europe/Paris", household_zone=HOUSEHOLD_ZONE) == "Europe/Paris"


def test_IDN_R13_a_display_name_a_member_sets_is_one_that_can_be_shown() -> None:
    """`IDN-R13`: the display name of a member is refused when it is blank, as everywhere else."""
    with pytest.raises(InvalidDisplayName):
        check_display_name("   ")
