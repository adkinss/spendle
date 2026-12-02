"""The set, the acts on a category, and the month's figures: `CAT-S01` to `CAT-S09`, `S26` to `S30`.

The set is household configuration (`CAT-R11`): every member reads the same names and colours, and a
Viewer reads them and changes none of them (`CAT-R06`). The acts are a create, a rename, a recolour
and a delete, and the delete is the one whose shape is a route's decision: `CAT-R08` requires a
target and `CAT-R09` refuses a request that names none rather than guessing, so the target crosses
as a query word — `uncategorized` for nowhere at all — and the domain's own parser refuses an empty
one. A delete answers `204`, for the reason `ACC-R07`'s does: what it moved is read before it is
asked for (`GET /api/categories/{id}`), so there is nothing left for the answer to say.

`GET /api/categories/totals` is `CAT-R34`'s endpoint: the one computation
`spendle.categories.domain.totals` makes, read from here, from the dashboard's panel and from the
forecast. It is a route of this area rather than a month's route of the accounts area, because a
category's figures are this area's question: that area's `GET /api/months/{month}` answers what a
month is worth, and this answers where it went.

Every route resolves the viewer before it does anything, and every write asks for the right one
(`writes=True`, `IDN-R41`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.categories.api.facts import (
    CategoriesFacts,
    MadeCategoryFacts,
    OneCategoryFacts,
    category_facts,
    monthly_totals_facts,
    usage_facts,
)
from spendle.categories.api.viewer import RequestViewer
from spendle.categories.application.categories import (
    CreateCategory,
    DeleteCategory,
    ReadCategories,
    ReadOneCategory,
    RecolorCategory,
    RenameCategory,
)
from spendle.categories.application.totals import ReadMonthlyTotals
from spendle.categories.domain.totals import parse_month

#: `CAT-R11`: the set, and the acts that change it.
CATEGORIES_PATH = "/api/categories"
#: `CAT-R34`: the month's category figures, which is the one route here with a query word.
CATEGORY_TOTALS_PATH = f"{CATEGORIES_PATH}/totals"
#: `CAT-R07`, `CAT-R08`: a deletion has nothing to say that the read before it did not.
NO_CONTENT = 204
#: `CAT-R01`, `CAT-R06`: a category was made, and the body is the thing that was made.
CREATED = 201


class CategorySubmission(BaseModel):
    """`CAT-R01`, `CAT-R06`: what a member fills in to make a category.

    The kind and the colour are strings rather than enums, so a kind outside the two and a colour
    outside the palette are the same kind of refusal as a taken name — a code a client branches on
    and a sentence a member reads (`SPD-R27`) — rather than the framework's own idea of a body.
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    kind: str
    color: str


class NameSubmission(BaseModel):
    """`CAT-R02`: the name a category is to hold."""

    model_config = ConfigDict(extra="forbid")

    name: str


class ColorSubmission(BaseModel):
    """`CAT-R05`: the colour a category is to hold, named as the token it is."""

    model_config = ConfigDict(extra="forbid")

    color: str


def categories_router(
    *,
    viewer_for: RequestViewer,
    read_categories: ReadCategories,
    read_one_category: ReadOneCategory,
    create_category: CreateCategory,
    rename_category: RenameCategory,
    recolor_category: RecolorCategory,
    delete_category: DeleteCategory,
    read_monthly_totals: ReadMonthlyTotals,
) -> APIRouter:
    """The router over the set, the acts on one category, and a month's figures."""
    router = APIRouter()

    @router.get(CATEGORIES_PATH, response_model=None)
    async def the_set(request: Request) -> Response:
        """`CAT-S01`, `CAT-S09`: every category of the household, whoever is asking (`CAT-R11`)."""
        viewer = await viewer_for(request)
        held = await read_categories(viewer=viewer)
        return JSONResponse(
            CategoriesFacts(categories=[category_facts(one) for one in held]).model_dump()
        )

    @router.post(CATEGORIES_PATH, response_model=None)
    async def make_a_category(request: Request, submission: CategorySubmission) -> Response:
        """`CAT-S01` to `CAT-S04`, `CAT-R06`: an active member makes one."""
        viewer = await viewer_for(request, writes=True)
        made = await create_category(
            viewer=viewer,
            name=submission.name,
            kind=submission.kind,
            color=submission.color,
        )
        return JSONResponse(
            MadeCategoryFacts(category=category_facts(made)).model_dump(), status_code=CREATED
        )

    @router.get(CATEGORY_TOTALS_PATH, response_model=None)
    async def the_months_figures(request: Request, month: str | None = None) -> Response:
        """`CAT-S26` to `S30`, `CAT-R34`: one month's category figures, in the viewer's scope.

        The month is a query word a request states rather than one the server works out: the caller
        that means "this month" is the screen, which reads the clock for it (`DSH-R01`, `SPD-R06`).
        A request that names none and one that names something that is not a month are refused by
        the domain's own parser (`CAT-R32`), so the two are one refusal rather than two shapes.
        """
        viewer = await viewer_for(request)
        figures = await read_monthly_totals(viewer=viewer, month=parse_month(month or ""))
        return JSONResponse(monthly_totals_facts(figures).model_dump())

    @router.get(f"{CATEGORIES_PATH}/{{category_id}}", response_model=None)
    async def one_category(request: Request, category_id: str) -> Response:
        """`CAT-R08`, `CAT-R11`: one category, with what names it — what a delete would move."""
        viewer = await viewer_for(request)
        held = await read_one_category(viewer=viewer, category_id=category_id)
        return JSONResponse(
            OneCategoryFacts(
                category=category_facts(held.category), usage=usage_facts(held.usage)
            ).model_dump()
        )

    @router.post(f"{CATEGORIES_PATH}/{{category_id}}/rename", response_model=None)
    async def rename_a_category(
        request: Request, category_id: str, submission: NameSubmission
    ) -> Response:
        """`CAT-S05`, `CAT-R02`, `CAT-R10`: the name changes, and the act is recorded."""
        viewer = await viewer_for(request, writes=True)
        renamed = await rename_category(
            viewer=viewer, category_id=category_id, name=submission.name
        )
        return JSONResponse(MadeCategoryFacts(category=category_facts(renamed)).model_dump())

    @router.post(f"{CATEGORIES_PATH}/{{category_id}}/recolor", response_model=None)
    async def recolor_a_category(
        request: Request, category_id: str, submission: ColorSubmission
    ) -> Response:
        """`CAT-S05`, `CAT-R05`, `CAT-R10`: the colour changes, and the act is recorded."""
        viewer = await viewer_for(request, writes=True)
        recoloured = await recolor_category(
            viewer=viewer, category_id=category_id, color=submission.color
        )
        return JSONResponse(MadeCategoryFacts(category=category_facts(recoloured)).model_dump())

    @router.delete(f"{CATEGORIES_PATH}/{{category_id}}", response_model=None)
    async def delete_a_category(
        request: Request, category_id: str, target: str | None = None
    ) -> Response:
        """`CAT-S06` to `CAT-S08`, `CAT-R07` to `CAT-R09`: the rows move, then the row goes.

        `target` is another category's id or the word `uncategorized` (`CAT-R08`); a request that
        states no target at all arrives as `None`, and `CAT-R09` is what refuses it.
        """
        viewer = await viewer_for(request, writes=True)
        await delete_category(viewer=viewer, category_id=category_id, target=target)
        return Response(status_code=NO_CONTENT)

    return router
