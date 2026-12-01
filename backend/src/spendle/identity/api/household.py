"""The household's own settings: `IDN-R11`, with `IDN-R03`'s fixed currency.

One route, and one thing it may not touch. `IDN-R11` gives household settings to an active Owner
alone, and the refusal names the role; the currency is not a field of the submission at all, because
`IDN-R03` fixes it at USD for this version and a value a request could send is a value something
could accept.

The settings screen itself is phase 9's — the approved mock sheet draws it beside backup and
instance settings — but the rule is this phase's, and `IDN-S11` is why the route exists now.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.identity.api.asking import asking_for
from spendle.identity.api.facts import household_facts
from spendle.identity.application.household_settings import ChangeHouseholdSettings
from spendle.identity.application.who_is_asking import WhoIsAsking


class HouseholdSettingsSubmission(BaseModel):
    """`IDN-R11`, `SYN-R21`: the settings a household has, and no currency (`IDN-R03`).

    `sync_hour` is `SYN-R21`'s hour the daily sync runs at, in the household's own zone. It is
    optional so that the route is additive: a form that only changes the name and the zone sends
    those two and leaves the hour as it is, which is what phase 1's own tests do.
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    time_zone: str
    sync_hour: int | None = None


def household_router(*, who: WhoIsAsking, change_settings: ChangeHouseholdSettings) -> APIRouter:
    """The router over the household's settings."""
    router = APIRouter()

    @router.patch("/api/household", response_model=None)
    async def change_the_household(
        request: Request, submission: HouseholdSettingsSubmission
    ) -> Response:
        """`IDN-R11`, `SYN-R21`: an active Owner changes the name, the zone and the sync hour."""
        asking = await asking_for(request, who=who, writes=True)
        changed = await change_settings(
            asking=asking,
            name=submission.name,
            time_zone=submission.time_zone,
            sync_hour=submission.sync_hour,
        )
        return JSONResponse(household_facts(changed).model_dump())

    return router
