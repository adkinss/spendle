"""When the household's synced data was last written, crossed from the sync area: `FCT-R30`.

`SPD-R24` puts the freshness of synced data on every screen that shows it, and `FCT-R30` asks a
forecast to state it. The fact itself is `SYN-R07`'s — the time of a connection's last successful
sync — and the connections are the sync area's rows, so what crosses the boundary is this record,
here rather than in either area because both name it, for the reason
`spendle.shared.domain.commitments` and `spendle.shared.domain.totals` are here (`PLAN.md` §3).

**Nothing is the answer for a household that has never synced.** A connection nobody has synced
successfully holds no time at all (`SYN-R07`), and a household with no connection holds even less,
so `last_successful_sync_at` is an instant or nothing rather than an instant that happens to be old
(`FCT-R25`).

**And a connection a sync cannot run for is a second fact, added in slice 8.2.** `SYN-R26` names the
states a run does not call the bank for, and `DSH-R12` makes a panel say so when its synced figures
cannot be refreshed because of one — so the *states* cross too, as words rather than as a
connection:
no name, no account and never a credential, which is what keeps `SYN-R01`'s connection a resource
the
Owner reads and this a fact every member is told (`SPD-R24`). A household syncing normally answers
with none.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class SyncedData:
    """`FCT-R30`, `SYN-R07`: the household's last successful sync, or nothing yet."""

    last_successful_sync_at: datetime | None = None
    #: `SYN-R26`, `DSH-R12`: the states of the connections a sync cannot run for, which is why a
    #: panel's figures are not being refreshed — empty for a household that is syncing normally.
    states_that_cannot_refresh: tuple[str, ...] = ()
