"""When the household's synced data was last written, answered for the forecast: `FCT-R30`.

The forecast area declares the port (`spendle.forecast.application.ports.SyncedDataReader`) and the
connections are this area's rows, so this is where the two are joined — the same arrangement as
`spendle.bills.application.forecast`, which answers the forecast with this area's dates.

**One read, and no role in it.** The connection *resource* is an Owner's (`SYN-R01`, `SYN-S01`), but
the freshness of synced data is `SPD-R24`'s for every member and a forecast has to state it
(`FCT-R30`) — and a forecast is readable by a Viewer as much as by an Owner (`FCT-R27`). So this
answers a Viewer with one instant and nothing else about a connection: no name, no state, and never
a credential.

**The latest success, and a removed connection's counts.** What the answer states is when the data
was last written (`SPD-R24`), so of a household's two connections the later success is the instant
its figures were most recently brought up to date. A disconnected connection is not left out:
`SYN-R13` keeps every transaction it ever reported, so its successful calls are part of when the
data was last written.
"""

from __future__ import annotations

from spendle.shared.domain.syncing import SyncedData
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.ports import Database


class ReadTheLastSuccessfulSync:
    """`SYN-R07`, `FCT-R30`: the household's most recent successful sync, or nothing at all."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> SyncedData:
        """The household's connections, and the latest of the successes their calls left behind.

        One read and no write, which is what a forecast is (`FCT-R24`): the times are `SYN-R07`'s
        own and are read where they were written rather than kept anywhere for this to find.
        """
        async with self._database.repositories() as repositories:
            held = await repositories.connections.all_in(viewer.household_id)
        moments = [one.last_successful_sync_at for one in held if one.last_successful_sync_at]
        return SyncedData(last_successful_sync_at=max(moments) if moments else None)
