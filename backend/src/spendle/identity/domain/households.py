"""The household itself, and the facts setup must settle: `IDN-R01` to `IDN-R04`.

A household is a singleton, and that is the schema's rule rather than this module's: one row is
admitted by the index the migration makes (`tests/integration/identity/test_schema.py`). What is
here
is what a household is, checked as setup checks it: a name that says something, a display time
zone a
zone answers to, and the currency of this version, which setup has no say in (`IDN-R03`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from spendle.identity.domain.errors import InvalidHouseholdName
from spendle.shared.domain.timezone import parse_zone

HOUSEHOLD_NAME_REQUIRED_PROBLEM = "A household name is required."
#: `IDN-R03`: the currency of this version, and setup is offered no choice of another.
CURRENCY = "USD"


@dataclass(frozen=True)
class Household:
    """The one household of this instance, with the facts the rules name."""

    id: str
    name: str
    currency: str
    time_zone: str
    created_at: datetime


def check_household_name(value: str) -> str:
    """`IDN-R02`: the name a member typed without the space around it, or a refusal."""
    trimmed = value.strip()
    if not trimmed:
        raise InvalidHouseholdName(HOUSEHOLD_NAME_REQUIRED_PROBLEM)
    return trimmed


def check_household_time_zone(value: str) -> str:
    """`SPD-R07`: the zone every month boundary is computed in (`InvalidTimeZone` otherwise)."""
    return parse_zone(value).key


def new_household(*, id: str, name: str, time_zone: str, now: datetime) -> Household:
    """The household setup makes: USD whatever else is asked for, and one display time zone."""
    return Household(
        id=id,
        name=check_household_name(name),
        currency=CURRENCY,
        time_zone=check_household_time_zone(time_zone),
        created_at=now,
    )
