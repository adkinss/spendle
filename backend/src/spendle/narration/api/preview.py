"""The payload preview over HTTP: `LLM-R04`, `LLM-R14`, `LLM-R15`, `D34` (slice 10.3).

One route, and it is a read: `GET /api/narration/preview` answers the exact body that would be sent,
the instruction sent with it and the fingerprint turning narration on has to carry back. It is
answered to every member who is signed in, for the reason the settings `GET` is — the approved
settings screen draws the same page for a Member, and `LLM-R02` reserves *changing* a setting to an
Owner. What the body holds is the member's own figures, because every read behind it is answered in
the viewer's own scope (`LLM-R17`).

**Nothing is sent by asking for this.** A preview builds the body and stops: no provider is reached,
no call is recorded, and `LLM-R01`'s switch is where the difference between a preview and a
narration lives.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from spendle.narration.api.facts import preview_facts
from spendle.narration.api.viewer import RequestViewer
from spendle.narration.application.preview import PreviewThePayload

#: `LLM-R14`: the exact body that would be sent, which every signed-in member may see.
NARRATION_PREVIEW_PATH = "/api/narration/preview"


def narration_preview_router(*, viewer_for: RequestViewer, preview: PreviewThePayload) -> APIRouter:
    """The router over the payload preview."""
    router = APIRouter()

    @router.get(NARRATION_PREVIEW_PATH, response_model=None)
    async def the_payload_preview(request: Request) -> Response:
        """`LLM-R12`, `LLM-R14`: the body that would be sent, for the member asking."""
        viewer = await viewer_for(request)
        return JSONResponse(preview_facts(await preview(viewer=viewer)).model_dump())

    return router
