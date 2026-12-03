"""How fresh a forecast's synced input is: `FCT-R30`, with `SPD-R24` and `FCT-R25`.

`FCT-R30` asks a forecast to state how fresh its synced input is, by naming the last successful sync
and its age, and `SPD-R24` is the same rule for every screen that shows synced data. The instant
itself is the sync area's (`spendle.shared.domain.syncing`), and what this module adds is the age:
the distance from that instant to the instant the forecast was read.

**No sync at all is not an age of nought.** A household nothing has ever synced for has no instant
to measure from, so `age` is nothing and `has_never_succeeded` is true — the two facts `FCT-R25`
lets a reader turn into "this forecast is built on nothing yet" rather than into a freshness it does
not have.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from spendle.shared.domain.syncing import SyncedData


@dataclass(frozen=True)
class Freshness:
    """`FCT-R30`, `SPD-R24`: the household's last successful sync, and how long ago it was."""

    last_successful_sync_at: datetime | None
    read_at: datetime

    @property
    def age(self) -> timedelta | None:
        """`FCT-R30`: how long before this read the sync succeeded, or nothing if none has."""
        if self.last_successful_sync_at is None:
            return None
        return self.read_at - self.last_successful_sync_at

    @property
    def has_never_succeeded(self) -> bool:
        """`FCT-R25`: whether the answer says "nothing has synced" instead of naming an age."""
        return self.last_successful_sync_at is None


def the_freshness_of(synced: SyncedData, *, read_at: datetime) -> Freshness:
    """`FCT-R30`: one read's freshness, measured from the sync the sync area named.

    The instant read at is the caller's rather than another reading of a clock: a forecast says how
    old its input was *when it was taken*, so the age belongs to the answer rather than to whoever
    reads it later (`FCT-R22`).
    """
    return Freshness(last_successful_sync_at=synced.last_successful_sync_at, read_at=read_at)
