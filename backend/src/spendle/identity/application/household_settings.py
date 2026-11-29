"""The household's own settings, and the one act `IDN-R11` reserves to an Owner.

`IDN-R11` says only an `OWNER` changes membership, roles, household settings or the bank connection,
so this use case checks the role before it reads anything (`IDN-R50`) and writes the two settings a
household has: its name and its display time zone. The currency is not among them — `IDN-R03` fixes
it at USD for this version — and no value here can reach it.
"""

from __future__ import annotations

from dataclasses import replace

from spendle.identity.application.ports import Database
from spendle.identity.application.who_is_asking import Asking
from spendle.identity.domain.households import (
    Household,
    check_household_name,
    check_household_time_zone,
)
from spendle.identity.domain.members import require_an_owner_who_may_act


class ChangeHouseholdSettings:
    """`IDN-R11`: an active Owner changes the household's name and time zone."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, asking: Asking, name: str, time_zone: str) -> Household:
        """The household as the client is told about it, once both settings have been written."""
        require_an_owner_who_may_act(asking.member)
        wanted_name = check_household_name(name)
        wanted_zone = check_household_time_zone(time_zone)

        async with self._database.repositories() as repositories:
            await repositories.households.change_settings(
                asking.household.id, name=wanted_name, time_zone=wanted_zone
            )
        return replace(asking.household, name=wanted_name, time_zone=wanted_zone)
