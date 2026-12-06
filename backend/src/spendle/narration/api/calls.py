"""The record each call leaves, over HTTP: `LLM-R24`, `LLM-S19` (slice 10.5).

One route, and it is a read: the calls this household made, newest first, for an active Owner. The
refusal is the domain's (`require_an_owner_who_may_read`), so a Member or a Viewer is told they may
not *before* a row is fetched (`IDN-R50`), and the read itself asks no provider and sends nothing —
what an Owner reads is what earlier calls already left.

**Why this is not the audit trail.** Nothing about the household changed when a summary was made, so
`LLM-R24`'s record is its own table read here and nowhere else; a settings change is a record in the
trail (`LLM-R05`), and a call is a row on this panel. The approved `calls.html` says the same thing
in the same words.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from spendle.narration.api.facts import call_records_facts
from spendle.narration.api.viewer import RequestViewer
from spendle.narration.application.calls import ReadTheCallRecords

#: `LLM-R24`: the record each call leaves, which an active Owner reads (`LLM-R20`).
NARRATION_CALLS_PATH = "/api/narration/calls"


def narration_calls_router(
    *, viewer_for: RequestViewer, read_the_records: ReadTheCallRecords
) -> APIRouter:
    """The router over the call record."""
    router = APIRouter()

    @router.get(NARRATION_CALLS_PATH, response_model=None)
    async def the_call_records(request: Request) -> Response:
        """`LLM-S19`, `LLM-R20`: the newest calls of the window, for an active Owner."""
        viewer = await viewer_for(request)
        return JSONResponse(call_records_facts(await read_the_records(viewer=viewer)).model_dump())

    return router
