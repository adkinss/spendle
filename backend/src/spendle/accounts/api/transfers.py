"""The transfer resource: the link, the removal, the suggestions and the answer (`ACC-R27`-`R30`).

Four routes, and the shape of each is the one the spec's own words take. A link is made of two
transactions, so `POST /api/transfers` carries two ids and no order: whichever way round they are
sent, `ACC-R27` makes the same one link, and the schema's index over the pair is what keeps that
true. A link is removed by its own id — the id a read of either row hands over as
`transfer_link_id` — because removing it is not an act on either transaction. The suggestions are a
read of their own, and dismissing one is an act that stores a member's answer.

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
    MadeTransferDismissalFacts,
    MadeTransferFacts,
    bulk_transfer_answers_facts,
    dismissal_facts,
    suggestions_page_facts,
    transfer_facts,
)
from spendle.accounts.api.viewer import RequestViewer
from spendle.accounts.application.transfers import (
    DISMISS,
    LINK,
    AnswerSeveralTransferSuggestions,
    ChosenPair,
    DismissTransferSuggestion,
    LinkTransfer,
    ReadTransferSuggestions,
    RemoveTransferLink,
)
from spendle.accounts.domain.transfers import parse_page, parse_per_page

#: `ACC-R27`, `ACC-R30`: a link and a dismissal were made, and the body is what was made.
CREATED = 201
#: `ACC-R29`: removing a link has nothing to say, and `204` is how it says that.
NO_CONTENT = 204


class TransferPairSubmission(BaseModel):
    """`ACC-R27`, `ACC-R30`: the two transactions a request is about.

    The two names are the schema's own (`transfer_links.transaction_a_id` and `transaction_b_id`),
    and nothing in a request implies which of the two is the outgoing one: the pair is a pair, and
    both routes take it the same way.
    """

    model_config = ConfigDict(extra="forbid")

    transaction_a_id: str
    transaction_b_id: str


class BulkSubmission(BaseModel):
    """`ACC-R58`: what a press does, and to which of the pairs a member ticked.

    The action is one of the two a row offers — `LINK` or `DISMISS` — and the pairs are the ones a
    member chose, so the request says what to do and to which pairs rather than leaving the route to
    work either out. An action that is neither is refused by the shape of the request (`SPD-R27`).
    """

    model_config = ConfigDict(extra="forbid")

    action: Literal["LINK", "DISMISS"]
    pairs: list[TransferPairSubmission]


def transfers_router(
    *,
    viewer_for: RequestViewer,
    link_transfer: LinkTransfer,
    remove_transfer_link: RemoveTransferLink,
    read_transfer_suggestions: ReadTransferSuggestions,
    dismiss_transfer_suggestion: DismissTransferSuggestion,
    link_several: AnswerSeveralTransferSuggestions,
    dismiss_several: AnswerSeveralTransferSuggestions,
) -> APIRouter:
    """The router over the transfers: the link, the removal, the suggestions and their answers."""
    router = APIRouter()

    @router.post("/api/transfers", response_model=None)
    async def link_two_transactions(
        request: Request, submission: TransferPairSubmission
    ) -> Response:
        """`ACC-S25`, `ACC-S26`, `ACC-R27`: two rows of two accounts become one transfer."""
        viewer = await viewer_for(request, writes=True)
        made = await link_transfer(
            viewer=viewer,
            transaction_a_id=submission.transaction_a_id,
            transaction_b_id=submission.transaction_b_id,
        )
        return JSONResponse(
            MadeTransferFacts(transfer=transfer_facts(made)).model_dump(), status_code=CREATED
        )

    @router.get("/api/transfers/suggestions", response_model=None)
    async def the_transfer_suggestions(
        request: Request, page: int | None = None, per_page: int | None = None
    ) -> Response:
        """`ACC-S28`, `ACC-S54`, `ACC-R57`: one page of the pairs, and nothing linked by reading it.

        Which page and how big are the request's (`ACC-R57`), and both are read through the domain's
        own parsers, so a size this read does not offer is refused with the reason rather than
        quietly answered at another size.
        """
        viewer = await viewer_for(request)
        held = await read_transfer_suggestions(
            viewer=viewer, page=parse_page(page), per_page=parse_per_page(per_page)
        )
        return JSONResponse(suggestions_page_facts(held).model_dump())

    @router.post("/api/transfers/bulk", response_model=None)
    async def answer_several_suggestions(request: Request, submission: BulkSubmission) -> Response:
        """`ACC-S55`, `ACC-S56`, `ACC-R58`: the pairs a member chose, answered in one press.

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

    @router.post("/api/transfers/suggestions/dismiss", response_model=None)
    async def dismiss_a_transfer_suggestion(
        request: Request, submission: TransferPairSubmission
    ) -> Response:
        """`ACC-R30`: a member's answer about one pair, stored and recorded."""
        viewer = await viewer_for(request, writes=True)
        made = await dismiss_transfer_suggestion(
            viewer=viewer,
            transaction_a_id=submission.transaction_a_id,
            transaction_b_id=submission.transaction_b_id,
        )
        return JSONResponse(
            MadeTransferDismissalFacts(dismissal=dismissal_facts(made)).model_dump(),
            status_code=CREATED,
        )

    @router.delete("/api/transfers/{link_id}", response_model=None)
    async def remove_a_transfer_link(request: Request, link_id: str) -> Response:
        """`ACC-S27`, `ACC-R29`: the link goes and both rows are income or spending again."""
        viewer = await viewer_for(request, writes=True)
        await remove_transfer_link(viewer=viewer, link_id=link_id)
        return Response(status_code=NO_CONTENT)

    return router
