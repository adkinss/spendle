"""The groups a member has said no to: `BIL-S11`'s second half over HTTP (`BIL-R12`).

Two routes, and both are about the same record: the list a member reads — which groups are away, and
until when — and the restore that ends one by hand. A dismissal is never removed: `BIL-R12` says a
member may restore it at any time, which ends the window, and the row stays where it is with who
ended it and when, because a member's restore and a window that ran out are different facts about
the same record (`spendle.bills.domain.dismissals`).

The list is scoped by `BIL-R36` like every other read of this area: a dismissal names an account,
and a member who may not read that account may not read that the household refused a group on it.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from spendle.bills.api.facts import (
    DismissalsFacts,
    MadeDismissalFacts,
    dismissal_facts,
    made_dismissal_facts,
)
from spendle.bills.api.viewer import RequestViewer
from spendle.bills.application.bills import ReadDismissals, RestoreCandidate
from spendle.shared.domain.clock import Clock

DISMISSALS_PATH = "/api/bill-dismissals"


def dismissals_router(
    *,
    viewer_for: RequestViewer,
    read_dismissals: ReadDismissals,
    restore_dismissal: RestoreCandidate,
    clock: Clock,
) -> APIRouter:
    """The router over the dismissals and the restore that ends one."""
    router = APIRouter()

    @router.get(DISMISSALS_PATH, response_model=None)
    async def the_dismissals(request: Request) -> Response:
        """`BIL-S11`, `BIL-R12`: the groups answered "no", with the window each holds."""
        viewer = await viewer_for(request)
        held = await read_dismissals(viewer=viewer)
        return JSONResponse(
            DismissalsFacts(dismissals=[dismissal_facts(one) for one in held]).model_dump()
        )

    @router.post(f"{DISMISSALS_PATH}/{{dismissal_id}}/restore", response_model=None)
    async def restore_a_dismissal(request: Request, dismissal_id: str) -> Response:
        """`BIL-S11`, `BIL-R12`: the six months end by hand, and the next run proposes the group."""
        viewer = await viewer_for(request, writes=True)
        ended = await restore_dismissal(viewer=viewer, dismissal_id=dismissal_id)
        return JSONResponse(
            MadeDismissalFacts(dismissal=made_dismissal_facts(ended, now=clock.now())).model_dump()
        )

    return router
