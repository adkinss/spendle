"""What a member may change about themselves, and what they are told about it: `IDN-R13`, `IDN-R48`.

`IDN-R13` gives a member three things of their own — the display name, the time zone and the
password — and nothing else about themselves. This is the first two: the route carries the profile
in full, so the display name and the zone are both decided by the request, and a zone of `None` is
the value that means "wherever the household is" rather than a missing field.

What comes back is the viewer identity the request will carry from now on, with the zone already
resolved against the household's (`IDN-R48`), which is what `GET /api/me` answers with as well.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from spendle.identity.application.ports import Database
from spendle.identity.application.who_is_asking import Asking
from spendle.identity.domain.credentials import check_display_name
from spendle.identity.domain.households import Household
from spendle.identity.domain.members import Member, check_time_zone, display_time_zone


@dataclass(frozen=True)
class OwnProfile:
    """`IDN-R48`: the identity a request carries, as the member it belongs to is told about it."""

    household: Household
    member: Member
    time_zone: str


def own_profile(asking: Asking) -> OwnProfile:
    """The identity of a request that changed nothing, which is what `GET /api/me` answers."""
    return OwnProfile(
        household=asking.household,
        member=asking.member,
        time_zone=asking.viewer.time_zone,
    )


class ChangeOwnProfile:
    """`IDN-R13`: a member changes their own display name and time zone."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(
        self, *, asking: Asking, display_name: str, time_zone: str | None
    ) -> OwnProfile:
        """Both facts as they now stand, or the refusal that says which value cannot be used."""
        wanted_name = check_display_name(display_name)
        wanted_zone = check_time_zone(time_zone)

        async with self._database.repositories() as repositories:
            await repositories.members.set_profile(
                asking.member.id, display_name=wanted_name, time_zone=wanted_zone
            )
        return OwnProfile(
            household=asking.household,
            member=replace(asking.member, display_name=wanted_name),
            time_zone=display_time_zone(wanted_zone, household_zone=asking.household.time_zone),
        )
