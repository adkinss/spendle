"""Reading the trail: `IDN-R51` and `IDN-R53`, paged and filtered by `OPS-R36`.

One route, and it is a read: an active Owner asks for the acts of this household, newest first, and
may narrow them to a kind of act, to the member behind them or to a range of the household's own
days — the four controls the approved `audit.html` draws, its two selects and its From and To
fields. There is no route that adds, changes or removes a record (`IDN-R52`): an act is recorded by
the use case that performs it, and the record is what that use case left behind.

The window is the caller's rather than the application's: `OPS-R36` asks the read to page and no
requirement sets a page size, so `limit` and `offset` are named by whoever asks (`pagination.py`),
and a read that names neither is refused by the layer that reads the request.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from spendle.identity.api.asking import asking_for
from spendle.identity.api.facts import the_trails_page_facts
from spendle.identity.application.audit import ReadAuditTrail
from spendle.identity.application.who_is_asking import WhoIsAsking


def audit_router(*, who: WhoIsAsking, read_audit_trail: ReadAuditTrail) -> APIRouter:
    """The router over the trail an active Owner reads."""
    router = APIRouter()

    @router.get("/api/audit", response_model=None)
    async def the_audit_trail(
        request: Request,
        limit: int,
        offset: int,
        kind: str | None = None,
        member: str | None = None,
        since: date | None = None,
        until: date | None = None,
    ) -> Response:
        """`IDN-R51`, `IDN-R53`, `OPS-R36`: one page of the acts of this household, narrowed.

        The four filters are the approved `audit.html`'s: the kind of act, the member behind it, and
        the two dates of its From and To fields — the last two read as the household's own days
        (`SPD-R06`) rather than as instants, which is what a date input carries.
        """
        asking = await asking_for(request, who=who)
        page = await read_audit_trail(
            asking,
            kind=kind,
            member_id=member,
            since=since,
            until=until,
            limit=limit,
            offset=offset,
        )
        return JSONResponse(the_trails_page_facts(page).model_dump())

    return router
