"""The seven routes, one per panel: decision **D17**, with `DSH-R04`, `R11` and `R22`.

`GET /api/dashboard/panels/{income, spend, cashflow, balance, chart, bills, categories}` — seven
addresses rather than one combined answer, because `DSH-S06` and `S07` speak of *a panel whose
endpoint* fails or answers late, and one route each is the only shape in which a panel really loads,
fails and times out on its own. Every one of them answers the same wrapper
(`spendle.dashboard.api.facts`), so a client draws all seven from one shape.

**A month is the one thing a request may name** (`DSH-R01`). The five panels that can be about a
month take `?month=2026-11` — the approved folder's own spelling — and a request that names none is
answered about the month the household is in, worked out where the clock and the zone are. Those
five are the month's income and spending, the categories, the chart, and the cash flow, which
answers a month already lived with that month's net (`DSH-R02`). The two panels that are about *now*
whatever month is shown take no month at all: the balance line is the forecast's own horizon
(`DSH-R27`) and the next thirty days are counted from the clock (`BIL-R33`).

**No role is asked and there is no write here.** Reading a panel is a Viewer's as much as an Owner's
(`DSH-R11`), the seven routes resolve the viewer the identity area's rules give them (`IDN-R48`,
both
roles' money data scoped by `ACC-R09` and `ACC-R11`), and none of them passes `writes=True`
(`IDN-R41`): a dashboard changes nothing, which is the guarantee `IDN-R12` makes for a Viewer.
"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response

from spendle.dashboard.api.facts import panel_facts
from spendle.dashboard.api.viewer import RequestViewer
from spendle.dashboard.application.panels import ReadPanel
from spendle.dashboard.domain.panels import PanelName
from spendle.shared.domain.errors import InvalidDate
from spendle.shared.domain.timezone import YearMonth

#: `CAT-R32`'s own spelling of a month, read here for the reason that module reads it.
_MONTH_PARTS = 2
_MONTH_DIGITS = 2


def the_month_a_request_asked_for(month: str | None) -> YearMonth | None:
    """`DSH-R01`: a month as a request writes one — `2026-11` — or the refusal.

    Written here rather than imported: an area does not reach into another's layers (`PLAN.md`
    section
    3), and the accounts and categories areas each carry the same few lines for the same reason. A
    request that names no month is answered about the one the household is in, which is `DSH-R01`'s
    own
    default and is worked out by the read, where the clock and the household's zone are.
    """
    if month is None:
        return None
    parts = month.split("-")
    if len(parts) != _MONTH_PARTS or not all(part.isdigit() for part in parts):
        raise InvalidDate(f"not a month: {month!r}")
    if len(parts[1]) != _MONTH_DIGITS:
        raise InvalidDate(f"not a month: {month!r}")
    try:
        return YearMonth(int(parts[0]), int(parts[1]))
    except InvalidDate as refused:
        raise InvalidDate(f"not a month: {month!r}") from refused


def panels_router(*, viewer_for: RequestViewer, read_panel: ReadPanel) -> APIRouter:
    """`D17`: the seven panel routes, each answering the one wrapper `DSH-R04` asks for."""
    router = APIRouter()

    @router.get(PanelName.INCOME.path, response_model=None)
    async def the_income_panel(request: Request, month: str | None = Query(None)) -> Response:
        """`DSH-R13`, `DSH-S14`: the month's income, from the categories area's own `CAT-R31`."""
        viewer = await viewer_for(request)
        panel = await read_panel(
            viewer=viewer, name=PanelName.INCOME, month=the_month_a_request_asked_for(month)
        )
        return JSONResponse(panel_facts(panel).model_dump())

    @router.get(PanelName.SPEND.path, response_model=None)
    async def the_spend_panel(request: Request, month: str | None = Query(None)) -> Response:
        """`DSH-R14`, `DSH-S15`: the month's spending, actual plus committed plus projected."""
        viewer = await viewer_for(request)
        panel = await read_panel(
            viewer=viewer, name=PanelName.SPEND, month=the_month_a_request_asked_for(month)
        )
        return JSONResponse(panel_facts(panel).model_dump())

    @router.get(PanelName.CASH_FLOW.path, response_model=None)
    async def the_cash_flow_panel(request: Request, month: str | None = Query(None)) -> Response:
        """`DSH-R24`, `DSH-R25`, `DSH-S16`, `DSH-S03`: the period in progress, or a past month's
        net."""
        viewer = await viewer_for(request)
        panel = await read_panel(
            viewer=viewer, name=PanelName.CASH_FLOW, month=the_month_a_request_asked_for(month)
        )
        return JSONResponse(panel_facts(panel).model_dump())

    @router.get(PanelName.BALANCE.path, response_model=None)
    async def the_balance_panel(request: Request) -> Response:
        """`DSH-R27`, `DSH-S27`: one account's running balance, a point a day over the horizon."""
        viewer = await viewer_for(request)
        panel = await read_panel(viewer=viewer, name=PanelName.BALANCE)
        return JSONResponse(panel_facts(panel).model_dump())

    @router.get(PanelName.CHART.path, response_model=None)
    async def the_chart_panel(request: Request, month: str | None = Query(None)) -> Response:
        """`DSH-R16`, `DSH-S17`: six months of actual spending, and the forecast's months."""
        viewer = await viewer_for(request)
        panel = await read_panel(
            viewer=viewer, name=PanelName.CHART, month=the_month_a_request_asked_for(month)
        )
        return JSONResponse(panel_facts(panel).model_dump())

    @router.get(PanelName.BILLS.path, response_model=None)
    async def the_bills_panel(request: Request) -> Response:
        """`DSH-R19`, `DSH-S19`: the next thirty days, about now whatever month is shown."""
        viewer = await viewer_for(request)
        panel = await read_panel(viewer=viewer, name=PanelName.BILLS)
        return JSONResponse(panel_facts(panel).model_dump())

    @router.get(PanelName.CATEGORIES.path, response_model=None)
    async def the_categories_panel(request: Request, month: str | None = Query(None)) -> Response:
        """`DSH-R20`, `DSH-S21`: the month's spending per category, uncategorized its own row."""
        viewer = await viewer_for(request)
        panel = await read_panel(
            viewer=viewer, name=PanelName.CATEGORIES, month=the_month_a_request_asked_for(month)
        )
        return JSONResponse(panel_facts(panel).model_dump())

    return router
