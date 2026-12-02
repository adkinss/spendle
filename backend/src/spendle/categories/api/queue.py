"""The review queue: the read, and the one act that takes a transaction out of it (`CAT-S22`-`S25`).

Two routes, and neither of them invents a way to set a category: `CAT-R25` says one action in the
queue sets a transaction's category, and that action is the *transactions screen's* own edit
(`ACC-R22`) — the queue's row offers it because the queue is drawn where a transaction's edit is
reachable, not because the queue has an act of its own. What this area adds is the read
(`CAT-R24`) and `CAT-R27`'s explicit act, which writes the one value `CAT-R36` allows beside no
category at all and is what stops a rule filling the row in on the next sync.

The read takes no role (`CAT-R28`): a Viewer reads the queue, and what a Viewer may not do is change
a transaction from it, which the act's own role check refuses (`ACC-R13`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from spendle.categories.api.facts import review_queue_facts
from spendle.categories.api.viewer import RequestViewer
from spendle.categories.application.queue import LeaveUncategorized, ReadReviewQueue

#: `CAT-R24`: the queue of transactions waiting for a category.
REVIEW_QUEUE_PATH = "/api/review-queue"
#: `CAT-R27`: the act has nothing to answer with; what a screen then reads is the queue again.
NO_CONTENT = 204


def review_queue_router(
    *,
    viewer_for: RequestViewer,
    read_review_queue: ReadReviewQueue,
    leave_uncategorized: LeaveUncategorized,
) -> APIRouter:
    """The router over the queue and the act that takes one row out of it."""
    router = APIRouter()

    @router.get(REVIEW_QUEUE_PATH, response_model=None)
    async def the_queue(request: Request) -> Response:
        """`CAT-S22`, `CAT-S25`: the waiting rows, newest first, and the count of them."""
        viewer = await viewer_for(request)
        queue = await read_review_queue(viewer=viewer)
        return JSONResponse(review_queue_facts(queue).model_dump())

    @router.post(f"{REVIEW_QUEUE_PATH}/{{transaction_id}}/leave-uncategorized", response_model=None)
    async def leave_one_uncategorized(request: Request, transaction_id: str) -> Response:
        """`CAT-S24`: the row is left alone on purpose, and no rule fills it in (`CAT-R27`)."""
        viewer = await viewer_for(request, writes=True)
        await leave_uncategorized(viewer=viewer, transaction_id=transaction_id)
        return Response(status_code=NO_CONTENT)

    return router
