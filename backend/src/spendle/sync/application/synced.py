"""When the household's synced data was last written, answered for two areas: `FCT-R30`, `INS-R30`.

The forecast area declares a port for this (`spendle.forecast.application.ports.SyncedDataReader`)
and the insights area declares its own (`spendle.insights.application.ports.SyncedDataReader`); the
connections are this area's rows, so this is where all three are joined — the same arrangement as
`spendle.bills.application.forecast`, which answers the forecast with this area's dates. Both
crossings stand in front of this one read (`spendle.sync.adapters.forecast` and
`spendle.sync.adapters.insights`), which is why this module is named for the fact rather than for
either area that asks about it.

**One read, and no role in it.** The connection *resource* is an Owner's (`SYN-R01`, `SYN-S01`), but
the freshness of synced data is `SPD-R24`'s for every member and both areas that ask have to state
it (`FCT-R30`, `INS-R30`) — and a forecast is readable by a Viewer as much as by an Owner
(`FCT-R27`), as is a household's list of findings (`INS-R25`). So this answers a Viewer with one
instant and nothing else about a connection: no name, no state, and never a credential.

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
from spendle.sync.domain.states import may_run


class ReadTheLastSuccessfulSync:
    """`SYN-R07`, `FCT-R30`, `INS-R30`: the household's most recent successful sync, or nothing."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> SyncedData:
        """The household's connections, and the latest of the successes their calls left behind.

        One read and no write, which is what a forecast is (`FCT-R24`) and what a read of findings
        is (`INS-R01`): the times are `SYN-R07`'s own and are read where they were written rather
        than kept anywhere for this to find.

        **The states come from the same rows and are words rather than connections** (`DSH-R12`,
        slice 8.2). `SYN-R26` is the rule about which states a run does not call the bank for, read
        here through that rule's own `may_run` rather than by a second list of state names — and
        what crosses is the state word, so a member who may not read the connection is told why
        their figures are not being refreshed without being told what the connection is called.
        """
        async with self._database.repositories() as repositories:
            held = await repositories.connections.all_in(viewer.household_id)
        moments = [one.last_successful_sync_at for one in held if one.last_successful_sync_at]
        return SyncedData(
            last_successful_sync_at=max(moments) if moments else None,
            states_that_cannot_refresh=tuple(
                sorted({str(one.state) for one in held if not may_run(one.state)})
            ),
        )
