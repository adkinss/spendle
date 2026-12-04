"""The identity area's side of the insights read: `INS-R07`, `SPD-R05`.

The insights area declares the port
(`spendle.insights.application.ports.TheHouseholdOfTheRun`) and the household is this area's row, so
this is where the two are joined — the same arrangement as `spendle.identity.adapters.households`
holding `CAT-R03`'s writer, and for the same reason: no area reaches into another's layers
(`PLAN.md` section 3), so a crossing is a small adapter in the area that owns the reading.

What crosses is two plain things both areas already name — the household's id and its time zone. The
id is a string and the zone is `spendle.shared.domain.timezone.Zone`, so nothing here hands the
insights area a record of this area's domain, and nothing in this area imports the area that asks.
"""

from __future__ import annotations

from spendle.identity.application.ports import Database
from spendle.shared.domain.timezone import Zone


class TheHouseholdForTheInsights:
    """`INS-R07`, `SPD-R05`: the household a run is for, as its id and its own zone."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def the_one(self) -> tuple[str, Zone] | None:
        """`IDN-R01`: the one household of this instance, or nothing while it is unset up.

        One transaction for the one row, because that is what every read of this area's is
        (`SPD-R26`); the household is a singleton, so there is nothing here to filter or to order.
        """
        async with self._database.repositories() as repositories:
            household = await repositories.households.the_one()
        if household is None:
            return None
        return (household.id, household.time_zone)


class TheHouseholdOfTheDayForTheInsights:
    """`INS-R09`, `SYN-R21`: the household the day's run is for — its id, its zone and its own hour.

    The sibling of `TheHouseholdForTheInsights`, reading the same row for the act that needs the
    hour: `INS-R09`'s day turns at the household's own hour (`OPS-R16`), which is `SYN-R21`'s
    setting (`OPS-R32`) resolved in the zone `SPD-R06` keeps its dates in. What crosses is three
    plain things both areas already name, so nothing of this area's domain crosses and nothing
    here imports the area that asks.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def the_one(self) -> tuple[str, Zone, int] | None:
        """`IDN-R01`: the household, its zone and its hour, or nothing while it is unset up.

        One transaction, as above, and the same silence for an instance nobody has set up: there is
        no day to run for, so there is no hour to answer with either.
        """
        async with self._database.repositories() as repositories:
            household = await repositories.households.the_one()
        if household is None:
            return None
        return (household.id, household.time_zone, household.sync_hour)
