"""The month control's own read: `DSH-R01`, `DSH-R02`, a screen's chips and the month it opens on.

One route, and it is not a panel: `DSH-R02` asks the *control* what it offers and `DSH-R01` asks
the screen which month it is showing, and both are facts about the household's calendar rather than
figures a panel holds — so they answer one address of their own rather than being repeated on each
of the seven panels' wrappers.

`the_month_a_request_asked_for` is the panel routes' own parser, read here rather than written a
second time: a month a client writes is the same `2026-11` at either address, and the refusal of
anything else is the same `InvalidDate` (`SPD-R27`), which the application's own handler turns into
the answer's error shape.
"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response

from spendle.dashboard.api.facts import month_control_facts
from spendle.dashboard.api.panels import the_month_a_request_asked_for
from spendle.dashboard.api.viewer import RequestViewer
from spendle.dashboard.application.months import ReadMonthControl
from spendle.dashboard.domain.months import MONTH_CONTROL_PATH


def month_control_router(
    *, viewer_for: RequestViewer, read_month_control: ReadMonthControl
) -> APIRouter:
    """`DSH-R01`, `DSH-R02`: the month the screen shows, and the thirteen months it offers."""
    router = APIRouter()

    @router.get(MONTH_CONTROL_PATH, response_model=None)
    async def the_month_control(request: Request, month: str | None = Query(None)) -> Response:
        """`DSH-S01`, `DSH-S02`: the default month, and the thirteen the control offers."""
        viewer = await viewer_for(request)
        control = read_month_control(viewer=viewer, month=the_month_a_request_asked_for(month))
        return JSONResponse(month_control_facts(control).model_dump())

    return router
