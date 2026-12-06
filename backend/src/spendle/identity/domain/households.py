"""The household itself, and the facts setup must settle: `IDN-R01` to `IDN-R04`.

A household is a singleton, and that is the schema's rule rather than this module's: one row is
admitted by the index the migration makes (`tests/integration/identity/test_schema.py`). What is
here
is what a household is, checked as setup checks it: a name that says something, a display time
zone a zone answers to, and the currency of this version, which setup has no say in (`IDN-R03`).

**Two hours, both of them the household's own.** The sync hour is `SYN-R21`'s and the backup hour is
`OPS-R18`'s (`OPS-R32`). Both are *local* hours, so they belong to the household's own day rather
than to the instance's clock, and both are checked here because this is where the household's fields
are. Which of the four jobs each hour times is not a fact about the row: that is
`spendle.operations.domain.jobs.TheHouseholdsHours`, where the schedule is.

**The fifth setting has no rule to check.** `OPS-R32`, amended on 2026-12-05, names detailed logging
(`OPS-R38`) beside the two hours, and it is a flag rather than a value: a `bool` is already one of
the two things it may be, so there is no `Invalid…` refusal for it here the way the hours have.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from spendle.identity.domain.errors import InvalidBackupHour, InvalidHouseholdName, InvalidSyncHour
from spendle.shared.domain.timezone import parse_zone

HOUSEHOLD_NAME_REQUIRED_PROBLEM = "A household name is required."
#: `IDN-R03`: the currency of this version, and setup is offered no choice of another.
CURRENCY = "USD"
#: `SYN-R21`: the hour a household's daily sync runs at, which is `DEFAULT_SYNC_HOUR`'s own value.
DEFAULT_SYNC_HOUR = 6
#: `OPS-R18`: the hour a household's daily backup runs at, which is `DEFAULT_BACKUP_HOUR`'s value.
DEFAULT_BACKUP_HOUR = 3
#: `OPS-R38`, `OPS-R32`: whether the household's logs carry the extra detail, which is off to begin
#: with because `OPS-R37`'s normal level is the safe one and a raise is something an Owner chooses.
DEFAULT_DETAILED_LOGGING = False
#: `SYN-R21`, `OPS-R18`: the hours of a day, which is the whole range either hour may be.
HOURS_IN_A_DAY = 24


@dataclass(frozen=True)
class Household:
    """The one household of this instance, with the facts the rules name."""

    id: str
    name: str
    currency: str
    time_zone: str
    created_at: datetime
    #: `SYN-R21`: the hour of the household's own day the daily sync runs at, set by an Owner.
    sync_hour: int = DEFAULT_SYNC_HOUR
    #: `OPS-R18`, `OPS-R32`: the hour its daily backup runs at, set by an Owner the same way.
    backup_hour: int = DEFAULT_BACKUP_HOUR
    #: `OPS-R38`, `OPS-R32`: whether its logs carry the household figures `OPS-R37`'s normal level
    #: leaves out. Off by default; an Owner's switch, and every change to it is recorded.
    detailed_logging: bool = DEFAULT_DETAILED_LOGGING


def check_household_name(value: str) -> str:
    """`IDN-R02`: the name a member typed without the space around it, or a refusal."""
    trimmed = value.strip()
    if not trimmed:
        raise InvalidHouseholdName(HOUSEHOLD_NAME_REQUIRED_PROBLEM)
    return trimmed


def check_household_time_zone(value: str) -> str:
    """`SPD-R07`: the zone every month boundary is computed in (`InvalidTimeZone` otherwise)."""
    return parse_zone(value).key


def check_sync_hour(value: int) -> int:
    """`SYN-R21`, `SYN-R46`: an hour of the day, or the refusal naming the range.

    The hour is not checked where it is read — `sync.domain.schedule` resolves an hour it is
    handed — because an hour that is not one of a day's cannot be stored in the first place: this is
    the rule at the two boundaries that write one, setup (`DEFAULT_SYNC_HOUR`) and an Owner's own
    change.
    """
    if not 0 <= value < HOURS_IN_A_DAY:
        raise InvalidSyncHour(value)
    return value


def check_backup_hour(value: int) -> int:
    """`OPS-R18`, `OPS-R32`: an hour of the day, or the refusal naming the range.

    The same rule as the sync hour's, in its own words: a household has two hours, and a refusal
    that said "sync hour" about the backup's would send an operator to the wrong setting.
    """
    if not 0 <= value < HOURS_IN_A_DAY:
        raise InvalidBackupHour(value)
    return value


def new_household(
    *,
    id: str,
    name: str,
    time_zone: str,
    now: datetime,
    sync_hour: int = DEFAULT_SYNC_HOUR,
    backup_hour: int = DEFAULT_BACKUP_HOUR,
) -> Household:
    """The household setup makes: USD, one display zone and the two hours its jobs run at.

    Both hours come from the instance's own defaults (`DEFAULT_SYNC_HOUR`, `DEFAULT_BACKUP_HOUR`)
    rather than from the setup form: `OPS-R32` says an Owner sets them, and what setup has to do is
    give the household two that work until they do.
    """
    return Household(
        id=id,
        name=check_household_name(name),
        currency=CURRENCY,
        time_zone=check_household_time_zone(time_zone),
        created_at=now,
        sync_hour=check_sync_hour(sync_hour),
        backup_hour=check_backup_hour(backup_hour),
    )


#: `OPS-R32`: the five settings, in the order the requirement names them. One list, so the settings
#: a change may touch and the settings the trail names cannot drift apart — and so the count is
#: stated once, which is what the amendment of 2026-12-05 asked for.
SETTING_NAMES = ("name", "time_zone", "sync_hour", "backup_hour", "detailed_logging")


@dataclass(frozen=True)
class AChange:
    """`OPS-R34`: one setting's old value and its new one, as the trail records them."""

    setting: str
    before: object
    after: object


def the_changes(before: Household, after: Household) -> tuple[AChange, ...]:
    """`OPS-R34`: the settings whose value moved, old value beside new, in `OPS-R32`'s own order.

    Only what moved: a submission that sends a name and a zone it did not change writes one record
    naming nothing, which `OPS-R34` would read as a change that never happened. The order is the
    requirement's, so two records of two changes read the same way.
    """
    return tuple(
        AChange(setting=name, before=getattr(before, name), after=getattr(after, name))
        for name in SETTING_NAMES
        if getattr(before, name) != getattr(after, name)
    )
