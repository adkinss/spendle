"""The tags on a transaction: the pills, the picker, and the two acts (`TAG-R09` to `TAG-R17`).

Three routes, and the shape of each is the resource's own. A transaction's tags are the tags *of*
that row rather than rows of their own, so they are addressed under the row they belong to — the
shape `spendle.accounts.api.splits` gives the parts of a split: `GET` reads the whole Tags row,
`POST` puts one tag on the row, and `DELETE` takes one off.

**The `GET` answers three lists, and that is one screen.** `TAG-R09`'s tags the row carries,
`TAG-R13`'s tags a member may add, and `TAG-R15`'s tags a category the request names would take off.
The third is why the route takes a `category_id`: the editor asks it with the category the form
holds but has not saved, which is how the confirmation of `TAG-S19` names the tags an act *would*
remove — and asking writes nothing.

**What a request that names no category means is `ACC-R36`'s own word.** The picker is read against
the row as it stands — the read of `TAG-S14` names no category, because the act that adds a tag is
read against the stored row too — and a form that holds *No category* says so with `none`, the word
this area's list filter already uses for the rows carrying no category at all. No tag is tied to a
category that names nothing, so such a read is answered with the global tags by `TAG-R11`'s own rule
rather than by a case of its own.

**The two acts are the row's own, and each is one request.** `POST` answers with the whole Tags row
because that is what the screen redraws — the tag it added leaves the picker (`TAG-R13`) — and
`DELETE` answers `204` like every other removal here. `TAG-R14`'s confirmation is the screen's: the
act's own half of it is the record `SPD-R28` asks for, and it is written whether the confirmation
was a dialog or a second thought.

Every refusal behind these routes is the tags area's (`TAG-R09`'s limit, `TAG-R11`'s scope, an id
the household does not hold), and the one translation of a `SpendleError` is what turns each into a
status (`SPD-R27`). No route decides a rule.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.accounts.api.facts import tags_of_a_transaction_facts
from spendle.accounts.api.viewer import RequestViewer
from spendle.accounts.application.tags import (
    AddTagToTransaction,
    ReadTransactionTags,
    RemoveTagFromTransaction,
)

#: `TAG-R10`: the tag was put on the row, and the body is the row's Tags as they now stand.
CREATED = 201
#: `TAG-R10`: a removal has nothing to say, and `204` is how it says that.
NO_CONTENT = 204

#: `TAG-R09`, `TAG-R13`: one transaction's tags, and the two acts on them (`TAG-R10`).
TRANSACTION_TAGS_PATH = "/api/transactions/{transaction_id}/tags"


class TagSubmission(BaseModel):
    """`TAG-R10`: the one tag a member puts on a transaction."""

    model_config = ConfigDict(extra="forbid")

    tag_id: str


def tags_router(
    *,
    viewer_for: RequestViewer,
    read_transaction_tags: ReadTransactionTags,
    add_tag_to_transaction: AddTagToTransaction,
    remove_tag_from_transaction: RemoveTagFromTransaction,
) -> APIRouter:
    """The router over one transaction's own tags: read, added to and taken off."""
    router = APIRouter()

    @router.get(TRANSACTION_TAGS_PATH, response_model=None)
    async def the_tags_of_a_transaction(
        request: Request, transaction_id: str, category_id: str | None = None
    ) -> Response:
        """`TAG-S11`, `S14`, `S19`, `TAG-R09`, `TAG-R13`: the row's tags, and nothing written.

        A `category_id` the request names is the category the form holds but has not saved: the
        picker is read against it and the confirmation names what it would take off, and the row
        itself is untouched — which is `TAG-S19`'s "nothing has changed yet".
        """
        viewer = await viewer_for(request)
        held = await read_transaction_tags(
            viewer=viewer, transaction_id=transaction_id, category_id=category_id
        )
        return JSONResponse(
            tags_of_a_transaction_facts(transaction_id=transaction_id, held=held).model_dump()
        )

    @router.post(TRANSACTION_TAGS_PATH, response_model=None)
    async def put_a_tag_on_a_transaction(
        request: Request, transaction_id: str, submission: TagSubmission
    ) -> Response:
        """`TAG-S11` to `S13`, `TAG-R10`: one tag on the row, and the Tags as they then stand."""
        viewer = await viewer_for(request, writes=True)
        held = await add_tag_to_transaction(
            viewer=viewer, transaction_id=transaction_id, tag_id=submission.tag_id
        )
        return JSONResponse(
            tags_of_a_transaction_facts(transaction_id=transaction_id, held=held).model_dump(),
            status_code=CREATED,
        )

    @router.delete(f"{TRANSACTION_TAGS_PATH}/{{tag_id}}", response_model=None)
    async def take_a_tag_off_a_transaction(
        request: Request, transaction_id: str, tag_id: str
    ) -> Response:
        """`TAG-R10`, `TAG-R11`, `TAG-R14`: one tag off the row, which may already not carry it."""
        viewer = await viewer_for(request, writes=True)
        await remove_tag_from_transaction(
            viewer=viewer, transaction_id=transaction_id, tag_id=tag_id
        )
        return Response(status_code=NO_CONTENT)

    return router
