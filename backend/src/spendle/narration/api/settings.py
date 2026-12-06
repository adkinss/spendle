"""The narration's settings over HTTP: `LLM-R01` to `LLM-R05`, `LLM-R07`.

Two routes, and one of them refuses more than it accepts. `GET /api/narration/settings` is answered
to every member who is signed in — the approved settings screen draws the same page for a Member —
and `PATCH /api/narration/settings` is an Owner's alone (`LLM-R02`). The submission is additive: a
setting it does not name is left as it is, so a form that changes only the limit does not write the
base URL back to itself as though it had moved.

**The switch is the one thing this route cannot turn on.** `LLM-R04` makes turning narration on the
second step of seeing the payload preview, and `D34` has that step carry the fingerprint of the body
the Owner was shown; the preview and its confirmation arrive in slice 10.3, so a submission that
asks for `enabled: true` is refused here with that rule stated rather than obeyed in half. Turning
it *off* is an ordinary change of a setting and is accepted, which is what `LLM-R02` means by an
Owner turning narration off.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.narration.api.facts import settings_facts
from spendle.narration.api.viewer import RequestViewer
from spendle.narration.application.settings import (
    ChangeTheNarrationSettings,
    ReadTheNarrationSettings,
)

#: `LLM-R03`: the narration's settings, which every member reads and only an Owner changes.
NARRATION_SETTINGS_PATH = "/api/narration/settings"


class NarrationSettingsSubmission(BaseModel):
    """`LLM-R03`, `LLM-R04`: the four settings, the switch and the preview's fingerprint.

    Optional because the route is additive, and because two of the four are the API key and the
    switch: an empty key means "leave the saved one alone" (a form can never show it), and the
    switch is accepted only when it carries the fingerprint of the body the Owner was shown
    (`D34`).
    """

    model_config = ConfigDict(extra="forbid")

    enabled: bool | None = None
    base_url: str | None = None
    model: str | None = None
    api_key: str | None = None
    daily_limit: int | None = None
    #: `LLM-R04`, `D34`: the SHA-256 the preview answered with, which turning narration on has to
    #: carry back. It is not a setting and moves nothing on its own: it is what the switch is
    #: checked against, so a request that turns narration off is not asked for one.
    previewed_fingerprint: str | None = None


def narration_settings_router(
    *,
    viewer_for: RequestViewer,
    read_settings: ReadTheNarrationSettings,
    change_settings: ChangeTheNarrationSettings,
) -> APIRouter:
    """The router over the narration's settings."""
    router = APIRouter()

    @router.get(NARRATION_SETTINGS_PATH, response_model=None)
    async def the_narration_settings(request: Request) -> Response:
        """`LLM-R01`, `LLM-R03`: the settings, answered to every member who is signed in."""
        viewer = await viewer_for(request)
        return JSONResponse(settings_facts(await read_settings(viewer=viewer)).model_dump())

    @router.patch(NARRATION_SETTINGS_PATH, response_model=None)
    async def change_the_narration_settings(
        request: Request, submission: NarrationSettingsSubmission
    ) -> Response:
        """`LLM-R02`, `LLM-R05`: an Owner changes a setting, and the trail records it."""
        viewer = await viewer_for(request, writes=True)
        changed = await change_settings(
            viewer=viewer,
            enabled=submission.enabled,
            base_url=submission.base_url,
            model=submission.model,
            api_key=submission.api_key,
            daily_limit=submission.daily_limit,
            previewed_fingerprint=submission.previewed_fingerprint,
        )
        return JSONResponse(settings_facts(changed).model_dump())

    return router
