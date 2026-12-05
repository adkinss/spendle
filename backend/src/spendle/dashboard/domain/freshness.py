"""How fresh the synced input behind a panel is: `DSH-R03`, `DSH-R12`, `DSH-R22`, with `SPD-R24`.

`DSH-R03` puts the last successful sync and its age on the screen, `SPD-R24` is the same rule for
every
screen that shows synced data, and `DSH-R22` is the dashboard's own: a panel whose synced input is
older
than **48 hours** says its figures are stale and names the sync. That threshold is invented here and
nowhere else — `FCT-R30` requires a forecast to *state* the sync and its age, and the rule that
calls an
age too great is this one — so this is the module a reader looks in to find why a panel says
"stale".

**A household nothing has ever synced for is not a stale one.** It has no instant to measure from,
so
`age` is nothing and `has_never_succeeded` is true, which `DSH-R12` names as its own reason: a panel
says no sync has ever succeeded rather than naming an age it does not have (`SPD-R25`).

**And a connection a sync cannot run for is a third reason** (`SYN-R26`, `DSH-R12`, and the case
`DSH-S24` is about): the figures are not wrong, they have simply stopped moving, so the panel says
so
and names the sync the last of them arrived with.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from spendle.shared.domain.syncing import SyncedData

#: `DSH-R22`: how old a panel's synced input may be before the panel says its figures are stale.
HOURS_BEFORE_SYNCED_FIGURES_ARE_STALE = 48


@dataclass(frozen=True)
class Freshness:
    """`DSH-R03`, `SPD-R24`: when the household's synced data was last written, and how long ago.

    The same two facts `spendle.forecast.domain.freshness` carries for `FCT-R30`, read here from the
    one record both areas name (`spendle.shared.domain.syncing`) rather than reached for across a
    boundary: an area does not import another's domain (`PLAN.md` section 3), and the dashboard adds
    the states and the 48-hour rule to them.
    """

    last_successful_sync_at: datetime | None
    read_at: datetime
    #: `SYN-R26`, `DSH-R12`: the states of connections a sync cannot run for, empty when none is.
    states_that_cannot_refresh: tuple[str, ...] = ()

    @property
    def age(self) -> timedelta | None:
        """`DSH-R03`: how long before this read the sync succeeded, or nothing if none has."""
        if self.last_successful_sync_at is None:
            return None
        return self.read_at - self.last_successful_sync_at

    @property
    def has_never_succeeded(self) -> bool:
        """`DSH-R12`: whether the household has no sync to name rather than an old one."""
        return self.last_successful_sync_at is None


class StaleReason(StrEnum):
    """`DSH-R12`, `DSH-R22`: why a panel says its figures are stale, in the order they are read."""

    #: `DSH-R12`: nothing has ever synced, so there is no instant to name (`FCT-R25`).
    NEVER_SYNCED = "NEVER_SYNCED"
    #: `DSH-R22`: the last successful sync is older than 48 hours.
    SYNC_IS_OLD = "SYNC_IS_OLD"
    #: `SYN-R26`, `DSH-S24`: a connection is in a state a run does not call the bank for.
    WAITING_FOR_THE_OWNER = "WAITING_FOR_THE_OWNER"


def the_freshness_of(synced: SyncedData, *, read_at: datetime) -> Freshness:
    """`DSH-R03`: one read's freshness, measured from the sync the sync area named.

    The instant read at is the caller's rather than another reading of a clock, so a panel's age is
    the age it had when the read was taken (`FCT-R22`, `FCT-R30`).
    """
    return Freshness(
        last_successful_sync_at=synced.last_successful_sync_at,
        read_at=read_at,
        states_that_cannot_refresh=synced.states_that_cannot_refresh,
    )


def the_staleness_of(freshness: Freshness, *, rests_on_synced_data: bool) -> StaleReason | None:
    """`DSH-R12`, `DSH-R22`: why this panel's figures are stale, or nothing when they are not.

    A panel that draws the household's own dates rather than synced data cannot be stale, and says
    nothing: `DSH-R22` is about a panel *whose synced input* is old, and the approved `stale.html`
    draws the bills panel beside the stale ones for exactly that reason — a warning on every panel
    would say nothing about any of them.

    The three reasons are read in the order `DSH-R12` names them, and the first that applies is the
    one a panel says: a household that has never synced has no age to be too old, and a sync that is
    both old and held back by a connection is reported as the age it is, which is the figure a
    reader
    can act on.
    """
    if not rests_on_synced_data:
        return None
    if freshness.has_never_succeeded:
        return StaleReason.NEVER_SYNCED
    age = freshness.age
    if age is not None and age > timedelta(hours=HOURS_BEFORE_SYNCED_FIGURES_ARE_STALE):
        return StaleReason.SYNC_IS_OLD
    if freshness.states_that_cannot_refresh:
        return StaleReason.WAITING_FOR_THE_OWNER
    return None
