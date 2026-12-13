"""The day's work: `SYN-R21`, `SYN-R26`, `SYN-R28`, as one pass over the instance's connections.

One pass, and what it decides is which connections are owed today's run and what to do about the
ones that are not. It owns exactly one rule of its own — `SYN-R21`'s "once a day", which
`sync.domain.schedule` states — and every other rule stays where it is written: a connection whose
state waits for the Owner is refused by the sync act (`SYN-R26`), a second sync of a connection
already running is refused by the run's own row (`SYN-R27`), and a bank that does not answer is
retried and its failure recorded by the act (`SYN-R42`). What this module adds is *containment*,
which is `SYN-R28`: a connection that cannot be synced is passed over with the reason, and the pass
goes on to the next one.

Its transactions are the act's, one connection at a time, and that is deliberate: each connection's
run commits by itself, so a pass that ends badly leaves the connections it already synced synced,
and one connection's failure cannot roll back another connection's rows. `SYN-R28` is therefore a
fact about commits rather than about a loop that remembered to catch.

The waits between a run's retries belong to the act, not here, so a pass spends exactly what the run
it is running would have spent.
"""

from __future__ import annotations

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.errors import SpendleError
from spendle.sync.application.ports import Database
from spendle.sync.application.syncing import SynchroniseConnection
from spendle.sync.domain.errors import (
    ConnectionIsGone,
    ConnectionWaitsForTheOwner,
    FileConnectionCannotSync,
    SyncAlreadyRunning,
    SyncTooSoon,
)
from spendle.sync.domain.runs import SyncRun
from spendle.sync.domain.schedule import DailyRun, NotRun, PassedOver, why_not_owed

#: `SYN-R21`, `SYN-R22`, `SYN-R26`, `SYN-R27`, `SYN-R54`: the refusals a pass contains, as the act
#: raises them.
_REFUSED_AS: dict[type[SpendleError], NotRun] = {
    ConnectionWaitsForTheOwner: NotRun.WAITS_FOR_THE_OWNER,
    ConnectionIsGone: NotRun.GONE,
    SyncTooSoon: NotRun.TOO_SOON,
    SyncAlreadyRunning: NotRun.ALREADY_RUNNING,
    # `SYN-R54`, `SYN-R58`: a connection that reads files is passed over for its own reason, which
    # is the same word the button's own absence means.
    FileConnectionCannotSync: NotRun.READS_FILES,
}


def _reason_for(refusal: SpendleError) -> NotRun:
    """The word this refusal is reported as, or the refusal itself when it is not one of the four.

    A failure this module does not know about — a database that is down, a credential this instance
    cannot read — is raised rather than reported as a connection being passed over: a pass that
    swallowed one would describe the household as healthy while nothing was working, which is the
    opposite of what `SYN-R28` asks for.
    """
    for kind, reason in _REFUSED_AS.items():
        if isinstance(refusal, kind):
            return reason
    raise refusal


class RunDailySyncs:
    """`SYN-S20`, `S26`, `S28`: one pass of the day's work over every connection (`SYN-R21`)."""

    def __init__(
        self, *, database: Database, synchronise: SynchroniseConnection, clock: Clock
    ) -> None:
        self._database = database
        self._synchronise = synchronise
        self._clock = clock

    async def __call__(self) -> DailyRun:
        """Every connection that is owed today's run, and the reason for each one that is not."""
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            connections = await repositories.connections.every_live()
            if not connections:
                return DailyRun()
            # One household is what this instance holds (`IDN-R04`), and every connection names its
            # own (`SYN-R07`), so the household's schedule is read once for the pass.
            household_id = connections[0].household_id
            zone = await repositories.households.time_zone_of(household_id)
            sync_hour = await repositories.households.sync_hour_of(household_id)

        runs: list[SyncRun] = []
        passed_over: list[PassedOver] = []
        for connection in connections:
            reason = why_not_owed(
                now, zone=zone, sync_hour=sync_hour, last_attempt_at=connection.last_attempt_at
            )
            if reason is not None:
                passed_over.append(PassedOver(connection.id, reason))
                continue
            try:
                runs.append(
                    await self._synchronise.synchronise(
                        connection_id=connection.id, household_id=connection.household_id
                    )
                )
            except SpendleError as refusal:
                passed_over.append(PassedOver(connection.id, _reason_for(refusal)))
        return DailyRun(runs=tuple(runs), passed_over=tuple(passed_over))
