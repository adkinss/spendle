"""The identity area's side of the worker's schedule: `OPS-R16`, `SPD-R06`.

The operations area declares the port
(`spendle.operations.application.ports.TheHouseholdToScheduleFor`) and the household is this
area's row, so this is where the two are joined — the same arrangement as
`spendle.identity.adapters.insights` holding the insights area's crossing, and for the same reason:
no area reaches into another's layers (`PLAN.md` section 3).

What crosses is two plain things both areas already name: the zone the household keeps its dates and
its days in (`SPD-R06`) and the hour its daily jobs run at (`SYN-R21`, `OPS-R32`). The backup hour
joins them in slice 9.4, with the two jobs that are timed by it and the household column that holds
it; until then the schedule this instance has is the one hour.
"""

from __future__ import annotations

from spendle.identity.application.ports import Database
from spendle.shared.domain.timezone import Zone


class TheHouseholdToScheduleFor:
    """`OPS-R16`: the household the worker's jobs are timed for — its zone and its own hour."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def the_one(self) -> tuple[Zone, int] | None:
        """`IDN-R01`: the zone and the hour, or nothing while the instance is unset up.

        One transaction for the one row (`SPD-R26`), and the same silence an unset-up instance gets
        everywhere: there is nothing to schedule for, so there is no hour to answer with either.
        """
        async with self._database.repositories() as repositories:
            household = await repositories.households.the_one()
        if household is None:
            return None
        return (household.time_zone, household.sync_hour)
