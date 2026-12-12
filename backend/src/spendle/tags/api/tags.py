"""The set and the acts on a tag: `TAG-S04`, `S05` and `S07` to `S10`.

The set is household configuration (`TAG-R06`): every member reads the same names, colours and
scopes, and a Viewer reads them and changes none of them (`TAG-R07`). The acts are a create, a
rename, a recolour and a delete.

**Three shapes are the routes' own decisions.** The create's scope is an optional `category_id` in
the body — nothing at all means a global tag (`TAG-R04`), which is the *Everywhere* choice of the
approved `settings-tags.html` — and the act refuses an id that names no category of the household
(`UnknownTagCategory`). The delete answers `204`, for the reason `CAT-R08`'s does: what it removes
is read before it is asked for, because every row of the set carries the count of `TAG-R08`. And
there is no route that answers one tag on its own: no screen of this phase needs one, the set
already carries what a delete is confirmed from, and a route nothing calls is a route nothing tests.

Every route resolves the viewer before it does anything, and every write asks for the right one
(`writes=True`, `IDN-R41`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.tags.api.facts import MadeTagFacts, TagsFacts, tag_facts, tag_row_facts
from spendle.tags.api.viewer import RequestViewer
from spendle.tags.application.tags import (
    CreateTag,
    DeleteTag,
    ReadTags,
    RecolorTag,
    RenameTag,
)

#: `TAG-R01`, `TAG-R06`: the set, and the acts that change it.
TAGS_PATH = "/api/tags"
#: `TAG-R08`: a delete has nothing to say that the set before it did not.
NO_CONTENT = 204
#: `TAG-R01`, `TAG-R07`: a tag was made, and the body is the thing that was made.
CREATED = 201


class TagSubmission(BaseModel):
    """`TAG-R01` to `TAG-R04`: what a member fills in to make a tag.

    The colour is a string rather than an enum, so a colour outside the palette is the same kind of
    refusal as a name that is not one — a code a client branches on and a sentence a member reads
    (`SPD-R27`) — rather than the framework's own idea of a body. `category_id` is the one category
    the tag is tied to, or nothing for a global tag.
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    color: str
    category_id: str | None = None


class NameSubmission(BaseModel):
    """`TAG-R02`: the name a tag is to hold."""

    model_config = ConfigDict(extra="forbid")

    name: str


class ColorSubmission(BaseModel):
    """`TAG-R03`: the colour a tag is to hold, named as the token it is."""

    model_config = ConfigDict(extra="forbid")

    color: str


def tags_router(
    *,
    viewer_for: RequestViewer,
    read_tags: ReadTags,
    create_tag: CreateTag,
    rename_tag: RenameTag,
    recolor_tag: RecolorTag,
    delete_tag: DeleteTag,
) -> APIRouter:
    """The router over the set and the four acts on one tag."""
    router = APIRouter()

    @router.get(TAGS_PATH, response_model=None)
    async def the_set(request: Request) -> Response:
        """`TAG-S05`, `S10`, `TAG-R06`, `TAG-R08`: every tag, whoever is asking."""
        viewer = await viewer_for(request)
        held = await read_tags(viewer=viewer)
        return JSONResponse(TagsFacts(tags=[tag_row_facts(one) for one in held]).model_dump())

    @router.post(TAGS_PATH, response_model=None)
    async def make_a_tag(request: Request, submission: TagSubmission) -> Response:
        """`TAG-S01` to `S04`, `S06`, `TAG-R07`: an active member makes one."""
        viewer = await viewer_for(request, writes=True)
        made = await create_tag(
            viewer=viewer,
            name=submission.name,
            color=submission.color,
            category_id=submission.category_id,
        )
        return JSONResponse(MadeTagFacts(tag=tag_facts(made)).model_dump(), status_code=CREATED)

    @router.post(f"{TAGS_PATH}/{{tag_id}}/rename", response_model=None)
    async def rename_a_tag(request: Request, tag_id: str, submission: NameSubmission) -> Response:
        """`TAG-S04`, `TAG-R02`, `TAG-R04`, `TAG-R07`: the name changes, and the act is recorded."""
        viewer = await viewer_for(request, writes=True)
        renamed = await rename_tag(viewer=viewer, tag_id=tag_id, name=submission.name)
        return JSONResponse(MadeTagFacts(tag=tag_facts(renamed)).model_dump())

    @router.post(f"{TAGS_PATH}/{{tag_id}}/recolor", response_model=None)
    async def recolor_a_tag(request: Request, tag_id: str, submission: ColorSubmission) -> Response:
        """`TAG-S04`, `TAG-R03`, `TAG-R07`: the colour changes, and the act is recorded."""
        viewer = await viewer_for(request, writes=True)
        recoloured = await recolor_tag(viewer=viewer, tag_id=tag_id, color=submission.color)
        return JSONResponse(MadeTagFacts(tag=tag_facts(recoloured)).model_dump())

    @router.delete(f"{TAGS_PATH}/{{tag_id}}", response_model=None)
    async def delete_a_tag(request: Request, tag_id: str) -> Response:
        """`TAG-S08`, `S09`, `TAG-R08`: the rows that carry the tag go, and then the tag."""
        viewer = await viewer_for(request, writes=True)
        await delete_tag(viewer=viewer, tag_id=tag_id)
        return Response(status_code=NO_CONTENT)

    return router
