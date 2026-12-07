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

from spendle.shared.domain.syncing import StoppedReporting, SyncedData
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.ports import Database
from spendle.sync.domain.mapping import is_no_longer_reported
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

        **And `SYN-R45`'s mark is made here, inside the viewer's scope** (slice 8.5). An account a
        later successful answer left out is "no longer reported" only by comparison — the source's
        last word against the latest success — so it is decided by `spendle.sync.domain.mapping`'s
        own rule over the rows, and then *narrowed*: an account this member may not read is dropped
        before it can be named anywhere (`ACC-R09`, `ACC-R11`, `DSH-R12`). An account nobody mapped
        or that a member chose to ignore names no Spendle account at all (`SYN-R15`, `SYN-R16`), so
        it is not "missing from the figures" and is not marked.
        """
        async with self._database.repositories() as repositories:
            held = await repositories.connections.all_in(viewer.household_id)
            # `SYN-R21`, `SYN-R26`, `FCT-R30`: the day's sync runs at the household's hour for every
            # connection a run may call the bank for, so the hour is named only when there is one.
            can_sync = any(may_run(one.state) for one in held)
            sync_hour = (
                await repositories.households.sync_hour_of(viewer.household_id)
                if can_sync
                else None
            )
            readable = await repositories.readable_accounts.ids_of_the_accounts_the_member_may_read(
                household_id=viewer.household_id, member_id=viewer.member_id
            )
            reported = [
                one
                for connection in held
                for one in await repositories.reported.all_for(connection.id)
            ]
        moments = [one.last_successful_sync_at for one in held if one.last_successful_sync_at]
        last_success = max(moments) if moments else None
        stopped: list[StoppedReporting] = []
        for one in reported:
            if one.spendle_account_id is None or one.spendle_account_id not in readable:
                continue
            if is_no_longer_reported(one, last_successful_sync_at=last_success):
                stopped.append(
                    StoppedReporting(
                        account_id=one.spendle_account_id, last_reported_at=one.reported_at
                    )
                )
        return SyncedData(
            last_successful_sync_at=last_success,
            states_that_cannot_refresh=tuple(
                sorted({str(one.state) for one in held if not may_run(one.state)})
            ),
            stopped_reporting=tuple(stopped),
            sync_hour=sync_hour,
        )
