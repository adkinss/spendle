"""The split of a transaction: read, set and given up (`ACC-R31` to `ACC-R34`).

Three routes, and the shape of each is the resource's own. A split is the parts *of* a transaction
rather than a transaction, so it is addressed under the row it belongs to and never by an id of its
own: `GET` reads the parts, `PUT` replaces the whole set of them — `ACC-R31` makes the parts of a
transaction the whole split, so there is no such thing as changing one part — and `DELETE` gives
them up and leaves the row whole.

The body of a `PUT` is the parts in the way the create route carries an amount: text that the domain
parses (`SPD-R01`, `SPD-R02`), so an amount that is not one is the same kind of refusal as an amount
of zero. Every rule is the domain's; no route decides one (`SPD-R27`), and the response hands the
transaction back beside the parts because `ACC-R33`'s clearing of the row's category is part of the
same act.

`DELETE` answers `204` whether or not there was a split: giving up the parts of a row that holds
none changes nothing and is not an act (the slice's decision, in its note), and a client that
retries a removal is not asked to know what state the row was in.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.accounts.api.facts import MadeSplitsFacts, splits_facts, transaction_facts
from spendle.accounts.api.viewer import RequestViewer
from spendle.accounts.application.splits import (
    ReadTransactionSplits,
    RemoveTransactionSplits,
    SetTransactionSplits,
)
from spendle.accounts.domain.splits import RequestedPart
from spendle.shared.domain.money import Money

#: `ACC-R31`: the split was set, and the body is what the row holds now.
CREATED = 201
#: `ACC-R33`: giving up a split has nothing to say, and `204` is how it says that.
NO_CONTENT = 204


class SplitPartSubmission(BaseModel):
    """`ACC-R31`: one part as a request carries it — a category and an amount as text.

    Both fields are required, because a part without either is not a part: a category-less line is
    refused by the domain as `ACC-R31`'s own refusal rather than by this shape, so the sentence a
    member reads names the rule instead of a missing field.
    """

    model_config = ConfigDict(extra="forbid")

    category_id: str | None = None
    amount: str


class SplitSubmission(BaseModel):
    """`ACC-R31`: the parts a request sets, which replace whatever stood (`ACC-R32`)."""

    model_config = ConfigDict(extra="forbid")

    parts: list[SplitPartSubmission]


def requested_parts(submission: SplitSubmission) -> list[RequestedPart]:
    """What the request asked for, with each amount parsed (`SPD-R01`, `SPD-R02`)."""
    return [
        RequestedPart(category_id=part.category_id, amount=Money.parse(part.amount))
        for part in submission.parts
    ]


def splits_router(
    *,
    viewer_for: RequestViewer,
    read_transaction_splits: ReadTransactionSplits,
    set_transaction_splits: SetTransactionSplits,
    remove_transaction_splits: RemoveTransactionSplits,
) -> APIRouter:
    """The router over one transaction's own split: read, set and given up (`ACC-R31`)."""
    router = APIRouter()

    @router.get("/api/transactions/{transaction_id}/splits", response_model=None)
    async def the_splits_of_a_transaction(request: Request, transaction_id: str) -> Response:
        """`ACC-R31`: the parts of a row the viewer may read, and nothing written."""
        viewer = await viewer_for(request)
        found = await read_transaction_splits(viewer=viewer, transaction_id=transaction_id)
        return JSONResponse(splits_facts(transaction_id=transaction_id, parts=found).model_dump())

    @router.put("/api/transactions/{transaction_id}/splits", response_model=None)
    async def split_a_transaction(
        request: Request, transaction_id: str, submission: SplitSubmission
    ) -> Response:
        """`ACC-S29`, `ACC-S31`, `ACC-R31`: the parts replace whatever stood, or nothing changes."""
        viewer = await viewer_for(request, writes=True)
        whole, made = await set_transaction_splits(
            viewer=viewer,
            transaction_id=transaction_id,
            parts=requested_parts(submission),
        )
        return JSONResponse(
            MadeSplitsFacts(
                transaction=transaction_facts(whole),
                splits=splits_facts(transaction_id=whole.id, parts=made),
            ).model_dump(),
            status_code=CREATED,
        )

    @router.delete("/api/transactions/{transaction_id}/splits", response_model=None)
    async def give_up_a_split(request: Request, transaction_id: str) -> Response:
        """`ACC-R33`: the parts go and the row is whole again, which it may already be."""
        viewer = await viewer_for(request, writes=True)
        await remove_transaction_splits(viewer=viewer, transaction_id=transaction_id)
        return Response(status_code=NO_CONTENT)

    return router
