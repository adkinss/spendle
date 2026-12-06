"""The household's own settings: `IDN-R11`, `OPS-R32` to `OPS-R35`.

Three routes, and one thing none of them may touch. `OPS-R35` makes the settings readable by every
member and changeable by an active Owner alone, so the read carries no role check and the write
carries the role of `IDN-R11`; the currency is not a field of the submission at all, because
`IDN-R03` fixes it at USD for this version and a value a request could send is a value something
could accept.

The display time zone is the one setting whose change is two steps (`OPS-R33`): the preview answers
what will move, and the write refuses a zone that moved until it is confirmed separately. The
settings screen itself is the operations UI's - the approved mock draws it - but the rules are this
phase's, and `OPS-S25` to `S27` are why the routes exist now.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.identity.api.asking import asking_for
from spendle.identity.api.facts import household_facts, time_zone_change_facts
from spendle.identity.application.household_settings import (
    ChangeHouseholdSettings,
    PreviewTheTimeZoneChange,
    ReadTheHouseholdSettings,
)
from spendle.identity.application.who_is_asking import WhoIsAsking


class HouseholdSettingsSubmission(BaseModel):
    """`OPS-R32`, `OPS-R34`: the settings a household has, and no currency (`IDN-R03`).

    Every setting beyond the name and the zone is optional so that the route stays additive: a form
    that changes only the name sends those two and leaves the hours and the logging switch as they
    are, which is what the tests of phase 1 do and what `OPS-R32`'s one form needs.

    `confirm_time_zone_change` is `OPS-R33`'s second step rather than a setting: it is how an Owner
    says "yes, I have seen what moves".
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    time_zone: str
    sync_hour: int | None = None
    backup_hour: int | None = None
    detailed_logging: bool | None = None
    confirm_time_zone_change: bool = False


def household_router(
    *,
    who: WhoIsAsking,
    read_settings: ReadTheHouseholdSettings,
    preview_time_zone_change: PreviewTheTimeZoneChange,
    change_settings: ChangeHouseholdSettings,
) -> APIRouter:
    """The router over the household's settings."""
    router = APIRouter()

    @router.get("/api/household", response_model=None)
    async def the_household_settings(request: Request) -> Response:
        """`OPS-R35`: the five settings, answered to every member who is signed in."""
        asking = await asking_for(request, who=who)
        return JSONResponse(household_facts(await read_settings(asking)).model_dump())

    @router.get("/api/household/time-zone-preview", response_model=None)
    async def what_a_time_zone_change_moves(request: Request, time_zone: str) -> Response:
        """`OPS-R33`: what will move, before anything is saved — the first of two steps.

        A read rather than a write, and it changes nothing: the Owner is shown the rows and then
        makes the change with `confirm_time_zone_change` in the body.
        """
        asking = await asking_for(request, who=who)
        preview = await preview_time_zone_change(asking, time_zone=time_zone)
        return JSONResponse(time_zone_change_facts(preview).model_dump())

    @router.patch("/api/household", response_model=None)
    async def change_the_household(
        request: Request, submission: HouseholdSettingsSubmission
    ) -> Response:
        """`IDN-R11`, `OPS-R32`: an Owner changes the settings, confirmed where it has to be."""
        asking = await asking_for(request, who=who, writes=True)
        changed = await change_settings(
            asking=asking,
            name=submission.name,
            time_zone=submission.time_zone,
            sync_hour=submission.sync_hour,
            backup_hour=submission.backup_hour,
            detailed_logging=submission.detailed_logging,
            confirm_time_zone_change=submission.confirm_time_zone_change,
        )
        return JSONResponse(household_facts(changed).model_dump())

    return router
