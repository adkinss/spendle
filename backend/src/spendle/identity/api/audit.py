"""Reading the trail: `IDN-R51` and `IDN-R53`.

One route, and it is a read: an active Owner asks for the acts of this household, newest first, and
may narrow them to a kind of act or to the member behind them — the two selects the approved
`audit.html` draws. There is no route that adds, changes or removes a record (`IDN-R52`): an act is
recorded by the use case that performs it, and the record is what that use case left behind.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from spendle.identity.api.asking import asking_for
from spendle.identity.api.facts import AuditTrailFacts, audit_facts
from spendle.identity.application.audit import ReadAuditTrail
from spendle.identity.application.who_is_asking import WhoIsAsking


def audit_router(*, who: WhoIsAsking, read_audit_trail: ReadAuditTrail) -> APIRouter:
    """The router over the trail an active Owner reads."""
    router = APIRouter()

    @router.get("/api/audit", response_model=None)
    async def the_audit_trail(
        request: Request, kind: str | None = None, member: str | None = None
    ) -> Response:
        """`IDN-R51`, `IDN-R53`: the acts of this household, newest first, narrowed if asked."""
        asking = await asking_for(request, who=who)
        held = await read_audit_trail(asking, kind=kind, member_id=member)
        return JSONResponse(AuditTrailFacts(events=[audit_facts(one) for one in held]).model_dump())

    return router
