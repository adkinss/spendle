"""The identity area's side of the worker's schedule: `OPS-R16`, `SPD-R06`.

The operations area declares the port
(`spendle.operations.application.ports.TheHouseholdToScheduleFor`) and the household is this
area's row, so this is where the two are joined — the same arrangement as
`spendle.identity.adapters.insights` holding the insights area's crossing, and for the same reason:
no area reaches into another's layers (`PLAN.md` section 3).

What crosses is three plain things both areas already name: the zone the household keeps its dates
and its days in (`SPD-R06`), the hour its daily sync runs at (`SYN-R21`) and the hour its daily
backup runs at (`OPS-R18`, `OPS-R32`). Which of the four jobs each hour times is *not* here: that is
the operations area's own rule, because the four jobs are its
(`spendle.operations.domain.jobs.TheHouseholdsHours`), and this answers only what the row holds.
"""

from __future__ import annotations

from spendle.identity.application.ports import Database
from spendle.shared.domain.timezone import Zone


class TheHouseholdToScheduleFor:
    """`OPS-R16`: the household the worker's jobs are timed for — its zone and its two hours."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def the_one(self) -> tuple[Zone, int, int] | None:
        """`IDN-R01`: the zone, the sync hour and the backup hour — or nothing while unset up.

        One transaction for the one row (`SPD-R26`), and the same silence an unset-up instance gets
        everywhere: there is nothing to schedule for, so there are no hours to answer with either.
        """
        async with self._database.repositories() as repositories:
            household = await repositories.households.the_one()
        if household is None:
            return None
        return (household.time_zone, household.sync_hour, household.backup_hour)
