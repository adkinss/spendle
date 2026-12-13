"""The paid-through resource: the link, the unlink, the suggestions and their answers.

Five routes, and the shape of each is the transfers' own, because `ACC-R77` says these pairs are
read and answered as `ACC-R57` and `ACC-R58` say of the transfer suggestions. A link is made of two
transactions, so `POST /api/paid-through` carries two ids and no roles: which of the two is the
purchase is a fact about the two *accounts* (`ACC-R72`), and a request that named the roles would be
a request deciding a rule. A link is removed by its own id — the id a read of either row hands over
as `paid_through` — because removing it is not an act on either transaction.

Which of these ask for a writer is `ACC-R13`'s line and no other: a suggestion read is a read, and
every route that writes asks the viewer for the right to write before it reads anything. The request
models are only shapes: no route decides a rule, and every refusal a member meets is a rule's
(`SPD-R27`).
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.accounts.api.facts import (
    MadePaidThroughDismissalFacts,
    MadePaidThroughFacts,
    bulk_transfer_answers_facts,
    paid_through_dismissal_facts,
    paid_through_facts,
    paid_through_pair_facts,
    paid_through_suggestions_page_facts,
)
from spendle.accounts.api.viewer import RequestViewer
from spendle.accounts.application.paid_through import (
    DismissPaidThroughSuggestion,
    LinkPaidThrough,
    ReadPaidThroughLink,
    ReadPaidThroughSuggestions,
    RemovePaidThroughLink,
)
from spendle.accounts.application.transfers import (
    DISMISS,
    LINK,
    AnswerSeveralTransferSuggestions,
    ChosenPair,
)
from spendle.accounts.domain.paid_through import parse_page, parse_per_page

#: `ACC-R72`, `ACC-R76`: a link and a dismissal were made, and the body is what was made.
CREATED = 201
#: `ACC-R75`: removing a link has nothing to say, and `204` is how it says that.
NO_CONTENT = 204


class PaidThroughPairSubmission(BaseModel):
    """`ACC-R72`, `ACC-R76`: the two transactions a request is about.

    The two names are the transfers' own, and no roles: a request says which two rows, and which of
    them is the purchase is decided by the two accounts (`ACC-R72`).
    """

    model_config = ConfigDict(extra="forbid")

    transaction_a_id: str
    transaction_b_id: str


class PaidThroughBulkSubmission(BaseModel):
    """`ACC-R77`: what a press does, and to which of the pairs a member ticked."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["LINK", "DISMISS"]
    pairs: list[PaidThroughPairSubmission]


def paid_through_router(
    *,
    viewer_for: RequestViewer,
    link_paid_through: LinkPaidThrough,
    read_paid_through_link: ReadPaidThroughLink,
    remove_paid_through_link: RemovePaidThroughLink,
    read_paid_through_suggestions: ReadPaidThroughSuggestions,
    dismiss_paid_through_suggestion: DismissPaidThroughSuggestion,
    link_several: AnswerSeveralTransferSuggestions,
    dismiss_several: AnswerSeveralTransferSuggestions,
) -> APIRouter:
    """The router over the pairs: the link, the unlink, the suggestions and their answers."""
    router = APIRouter()

    @router.post("/api/paid-through", response_model=None)
    async def link_a_purchase_to_its_funding(
        request: Request, submission: PaidThroughPairSubmission
    ) -> Response:
        """`ACC-S76`, `ACC-S77`, `ACC-S78`, `ACC-R72`: two rows become one purchase and its pair."""
        viewer = await viewer_for(request, writes=True)
        made = await link_paid_through(
            viewer=viewer,
            transaction_a_id=submission.transaction_a_id,
            transaction_b_id=submission.transaction_b_id,
        )
        return JSONResponse(
            MadePaidThroughFacts(paid_through=paid_through_facts(made)).model_dump(),
            status_code=CREATED,
        )

    @router.get("/api/paid-through/suggestions", response_model=None)
    async def the_paid_through_suggestions(
        request: Request, page: int | None = None, per_page: int | None = None
    ) -> Response:
        """`ACC-S81`, `ACC-R77`: one page of the pairs, and nothing linked by reading it.

        Which page and how big are the request's (`ACC-R77`), and both are read through the domain's
        own parsers, so a size this read does not offer is refused with the reason rather than
        quietly answered at another size.
        """
        viewer = await viewer_for(request)
        held = await read_paid_through_suggestions(
            viewer=viewer, page=parse_page(page), per_page=parse_per_page(per_page)
        )
        return JSONResponse(paid_through_suggestions_page_facts(held).model_dump())

    @router.get("/api/paid-through/{link_id}", response_model=None)
    async def the_pair_of_a_link(request: Request, link_id: str) -> Response:
        """`ACC-S84`, `ACC-R79`: the link, the instant, and both of its ends.

        Declared after the suggestions read because that path is of the same shape: a route naming
        the link first would answer `/api/paid-through/suggestions` as a link nobody holds.
        """
        viewer = await viewer_for(request)
        pair = await read_paid_through_link(viewer=viewer, link_id=link_id)
        return JSONResponse(paid_through_pair_facts(pair).model_dump())

    @router.post("/api/paid-through/bulk", response_model=None)
    async def answer_several_suggestions(
        request: Request, submission: PaidThroughBulkSubmission
    ) -> Response:
        """`ACC-S82`, `ACC-R77`: the pairs a member chose, answered in one press.

        A press writes several pairs' own acts rather than one act of its own, so the answer is a
        report of what each pair came to — `200`, where a single pair's act answers `201` because it
        made one thing. The route chooses the act from the request's own word and hands the pairs
        over; every rule stays where it already was, in the single-pair use case.
        """
        viewer = await viewer_for(request, writes=True)
        chosen = [
            ChosenPair(transaction_a_id=one.transaction_a_id, transaction_b_id=one.transaction_b_id)
            for one in submission.pairs
        ]
        the_act = {LINK: link_several, DISMISS: dismiss_several}[submission.action]
        answers = await the_act(viewer=viewer, pairs=chosen)
        return JSONResponse(bulk_transfer_answers_facts(answers).model_dump())

    @router.post("/api/paid-through/suggestions/dismiss", response_model=None)
    async def dismiss_a_paid_through_suggestion(
        request: Request, submission: PaidThroughPairSubmission
    ) -> Response:
        """`ACC-R76`: a member's answer about one pair, stored and recorded."""
        viewer = await viewer_for(request, writes=True)
        made = await dismiss_paid_through_suggestion(
            viewer=viewer,
            transaction_a_id=submission.transaction_a_id,
            transaction_b_id=submission.transaction_b_id,
        )
        return JSONResponse(
            MadePaidThroughDismissalFacts(
                dismissal=paid_through_dismissal_facts(made)
            ).model_dump(),
            status_code=CREATED,
        )

    @router.delete("/api/paid-through/{link_id}", response_model=None)
    async def remove_a_paid_through_link(request: Request, link_id: str) -> Response:
        """`ACC-S79`, `ACC-R75`: the pair goes and the funding is income or spending again."""
        viewer = await viewer_for(request, writes=True)
        await remove_paid_through_link(viewer=viewer, link_id=link_id)
        return Response(status_code=NO_CONTENT)

    return router
