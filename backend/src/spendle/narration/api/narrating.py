"""The narration over HTTP: `LLM-R17` to `LLM-R22`, `LLM-R24` (slice 10.4).

Two routes over one address, because both are about the one narration a member has now. `POST` asks
for one — a write, so it carries the session's own token (`IDN-R41`), because the call it may make
is recorded and the answer it may store is stored for the member who asked — and `GET` reads the
last one back without asking anything of a provider.

**The answer is `200` either way, and that is deliberate.** A request that was answered from a
stored answer created nothing, so `201` would be a claim about the request rather than about the
narration; what comes back is the narration this member has, whether it was made a moment ago or
reused (`LLM-R18`). A provider that did not answer is not this shape at all: `LLM-R09`'s failure
is a `502` by the one translation of refusals, and the card draws it as "summary unavailable".

**Every member may ask, including a `VIEWER`** (`LLM-R23`): the figures are their own, and nothing
this route does can change one. There is no role check here at all, and the settings' `PATCH` beside
it is where a role is refused (`LLM-R02`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from spendle.narration.api.facts import narration_facts
from spendle.narration.api.viewer import RequestViewer
from spendle.narration.application.narrating import AskForANarration, ReadTheLastNarration

#: `LLM-R17`: the narration this member has — asked for with `POST`, read back with `GET`.
NARRATION_PATH = "/api/narration"


def narration_router(
    *,
    viewer_for: RequestViewer,
    ask_for_one: AskForANarration,
    read_the_last: ReadTheLastNarration,
) -> APIRouter:
    """The router over the narration itself."""
    router = APIRouter()

    @router.get(NARRATION_PATH, response_model=None)
    async def the_narration(request: Request) -> Response:
        """`LLM-R18`, `LLM-R22`: the last narration this member was given, nothing sent for it."""
        viewer = await viewer_for(request)
        return JSONResponse(narration_facts(await read_the_last(viewer=viewer)).model_dump())

    @router.post(NARRATION_PATH, response_model=None)
    async def ask_for_a_narration(request: Request) -> Response:
        """`LLM-R17`: a narration of this member's own figures, made or reused (`LLM-R18`)."""
        viewer = await viewer_for(request, writes=True)
        return JSONResponse(narration_facts(await ask_for_one(viewer=viewer)).model_dump())

    return router
