"""The review queue: the read, the page it answers, and the acts that take rows out of it.

Three routes. `GET /api/review-queue` is the read (`CAT-S22`, `CAT-S32`, `CAT-S33`): it takes the
page, the size and the five narrowings of `CAT-R39` — a text, an account, a source, a date range and
an amount range — and answers that page beside the shape of the page, the total the narrowing holds
and `CAT-R26`'s count over the whole scope. `POST /api/review-queue/bulk` is the plural of the row's
act (`CAT-S34`, `CAT-R40`): one press over several chosen rows, answered row by row.

Neither of those invents a way to set a category: `CAT-R25` says one action in the queue sets a
transaction's category, and that action is the *transactions screen's* own edit (`ACC-R22`) — the
queue's row offers it because the queue is drawn where a transaction's edit is reachable, not
because the queue has an act of its own. What this area adds is the read (`CAT-R24`), `CAT-R27`'s
explicit act, which writes the one value `CAT-R36` allows beside no category at all and is what
stops a rule filling the row in on the next sync, and the plural of both (`CAT-R40`).

The read takes no role (`CAT-R28`): a Viewer reads the queue, and what a Viewer may not do is change
a transaction from it, which the acts' own role checks refuse (`ACC-R13`).
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from spendle.categories.api.facts import bulk_queue_answers_facts, review_queue_facts
from spendle.categories.api.viewer import RequestViewer
from spendle.categories.application.queue import (
    LEAVE_UNCATEGORIZED,
    SET_CATEGORY,
    AnswerReviewQueue,
    LeaveUncategorized,
    ReadReviewQueue,
)
from spendle.categories.domain.queue import parse_queue_filters

#: `CAT-R24`: the queue of transactions waiting for a category.
REVIEW_QUEUE_PATH = "/api/review-queue"
#: `CAT-R40`: one press that answers several chosen rows at once.
REVIEW_QUEUE_BULK_PATH = f"{REVIEW_QUEUE_PATH}/bulk"
#: `CAT-R27`: the act has nothing to answer with; what a screen then reads is the queue again.
NO_CONTENT = 204


class BulkQueueSubmission(BaseModel):
    """`CAT-R40`: what a press does, and to which of the rows a member ticked.

    The action is one of the two a row offers — `SET_CATEGORY` with the category to set, or
    `LEAVE_UNCATEGORIZED` — and the rows are the ones a member chose, so the request says what to do
    and to which rows rather than leaving the route to work either out. An action that is neither is
    refused by the shape of the request (`SPD-R27`), as the suggestions' own press refuses one.

    `tag_ids` is `TAG-R23`'s: the tags the bar held when the press was made, each added to every
    chosen row in that row's own act. It defaults to nothing, so a press that carries no tag is the
    request it always was, and the field is a list rather than a single id because the bar may hold
    several (`TAG-R09`).
    """

    model_config = ConfigDict(extra="forbid")

    action: Literal["SET_CATEGORY", "LEAVE_UNCATEGORIZED"]
    transaction_ids: list[str]
    category_id: str | None = None
    tag_ids: list[str] = Field(default_factory=list)


def review_queue_router(
    *,
    viewer_for: RequestViewer,
    read_review_queue: ReadReviewQueue,
    leave_uncategorized: LeaveUncategorized,
    set_category_several: AnswerReviewQueue,
    leave_uncategorized_several: AnswerReviewQueue,
) -> APIRouter:
    """The router over the queue, the page it is read in, and the acts that answer its rows."""
    router = APIRouter()

    @router.get(REVIEW_QUEUE_PATH, response_model=None)
    async def the_queue(
        request: Request,
        page: int = 1,
        per_page: int | None = None,
        text: str | None = None,
        account_id: str | None = None,
        origin: str | None = None,
        date_from: str | None = Query(None, alias="from"),
        date_to: str | None = Query(None, alias="to"),
        amount_from: str | None = None,
        amount_to: str | None = None,
    ) -> Response:
        """`CAT-S22`, `CAT-S32`, `CAT-S33`: one page of the waiting rows, and the two counts.

        Every word is parsed by the domain (`spendle.categories.domain.queue.parse_queue_filters`),
        so a size the queue does not read at, a page below the first, a date or an amount that is
        not one, a source that is not one of the three and two narrowings that contradict each other
        are all the same kind of refusal as everything else here — a `code` a client branches on and
        a sentence a member reads (`SPD-R27`) — rather than the framework's own idea of a query.
        """
        viewer = await viewer_for(request)
        queue = await read_review_queue(
            viewer=viewer,
            filters=parse_queue_filters(
                page=page,
                per_page=per_page,
                text=text,
                account_id=account_id,
                origin=origin,
                from_date=date_from,
                to_date=date_to,
                amount_from=amount_from,
                amount_to=amount_to,
            ),
        )
        return JSONResponse(review_queue_facts(queue).model_dump())

    @router.post(REVIEW_QUEUE_BULK_PATH, response_model=None)
    async def answer_several_rows(request: Request, submission: BulkQueueSubmission) -> Response:
        """`CAT-S34`, `CAT-R40`: the rows a member chose, answered in one press.

        A press makes several rows' own acts rather than one act of its own, so the answer is a
        report of what each row came to — `200`, where a single row's leaving answers `204` because
        it has nothing to say. The route chooses the act from the request's own word and hands the
        rows over; every rule stays where it already was, in the one row's own rules.
        """
        viewer = await viewer_for(request, writes=True)
        the_act = {
            SET_CATEGORY: set_category_several,
            LEAVE_UNCATEGORIZED: leave_uncategorized_several,
        }[submission.action]
        answers = await the_act(
            viewer=viewer,
            transaction_ids=submission.transaction_ids,
            category_id=submission.category_id,
            tag_ids=submission.tag_ids,
        )
        return JSONResponse(bulk_queue_answers_facts(answers).model_dump())

    @router.post(f"{REVIEW_QUEUE_PATH}/{{transaction_id}}/leave-uncategorized", response_model=None)
    async def leave_one_uncategorized(request: Request, transaction_id: str) -> Response:
        """`CAT-S24`: the row is left alone on purpose, and no rule fills it in (`CAT-R27`)."""
        viewer = await viewer_for(request, writes=True)
        await leave_uncategorized(viewer=viewer, transaction_id=transaction_id)
        return Response(status_code=NO_CONTENT)

    return router
