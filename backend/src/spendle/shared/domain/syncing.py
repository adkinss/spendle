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
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class SyncedData:
    """`FCT-R30`, `SYN-R07`: the household's last successful sync, or nothing yet."""

    last_successful_sync_at: datetime | None = None
