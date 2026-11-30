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

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.accounts.api.facts import (
    MadeTransferDismissalFacts,
    MadeTransferFacts,
    TransferSuggestionsFacts,
    dismissal_facts,
    suggestion_facts,
    transfer_facts,
)
from spendle.accounts.api.viewer import RequestViewer
from spendle.accounts.application.transfers import (
    DismissTransferSuggestion,
    LinkTransfer,
    ReadTransferSuggestions,
    RemoveTransferLink,
)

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


def transfers_router(
    *,
    viewer_for: RequestViewer,
    link_transfer: LinkTransfer,
    remove_transfer_link: RemoveTransferLink,
    read_transfer_suggestions: ReadTransferSuggestions,
    dismiss_transfer_suggestion: DismissTransferSuggestion,
) -> APIRouter:
    """The router over the transfers: the link, the removal, the suggestions and the answer."""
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
    async def the_transfer_suggestions(request: Request) -> Response:
        """`ACC-S28`, `ACC-R30`: the pairs worth offering, and nothing linked by reading them."""
        viewer = await viewer_for(request)
        found = await read_transfer_suggestions(viewer=viewer)
        return JSONResponse(
            TransferSuggestionsFacts(
                suggestions=[suggestion_facts(one) for one in found]
            ).model_dump()
        )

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
