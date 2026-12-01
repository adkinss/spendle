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
    check_sync_hour,
)
from spendle.identity.domain.members import require_an_owner_who_may_act


class ChangeHouseholdSettings:
    """`IDN-R11`, `SYN-R21`: an active Owner changes the household's name, zone and sync hour."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(
        self, *, asking: Asking, name: str, time_zone: str, sync_hour: int | None = None
    ) -> Household:
        """The household as the client is told about it, once every setting has been written.

        An hour that is not named is the household's own, which is what makes the route additive:
        `IDN-R11`'s own two settings keep working on their own, and `SYN-R21`'s arrives as a third
        word in the same body rather than as a form of its own.
        """
        require_an_owner_who_may_act(asking.member)
        wanted_name = check_household_name(name)
        wanted_zone = check_household_time_zone(time_zone)
        wanted_hour = (
            asking.household.sync_hour if sync_hour is None else check_sync_hour(sync_hour)
        )

        async with self._database.repositories() as repositories:
            await repositories.households.change_settings(
                asking.household.id,
                name=wanted_name,
                time_zone=wanted_zone,
                sync_hour=wanted_hour,
            )
        return replace(
            asking.household, name=wanted_name, time_zone=wanted_zone, sync_hour=wanted_hour
        )
