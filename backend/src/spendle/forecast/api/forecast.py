"""The forecast route: `FCT-R31`'s one answer, reachable by the Forecast page and the dashboard.

`GET /api/forecast` is one route with no parameter of its own. A forecast is about now and the three
months after it (`FCT-R05`), the current date comes from a clock the application reads (`FCT-R03`),
and which accounts a figure covers comes from who is asking (`FCT-R14`) — so there is nothing left
for a request to name. A month in the query would be a second way of saying what the clock says
(`FCT-R02`), and a scope in the query would be a scope a member could widen.

**No role is asked, and there is no write here.** Reading a forecast is a Viewer's as much as an
Owner's (`FCT-R27`), and a forecast changes nothing (`FCT-R24`) — so this area has one route, it
resolves the viewer the identity area's rules give it (`IDN-R48`), and it never passes `writes=True`
(`IDN-R41`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from spendle.forecast.api.facts import forecast_facts
from spendle.forecast.api.viewer import RequestViewer
from spendle.forecast.application.cashflow import ReadCashFlow
from spendle.forecast.application.forecast import ReadForecast

#: `FCT-R31`: the one address the Forecast page, the dashboard's panels and any caller all read.
FORECAST_PATH = "/api/forecast"


def forecast_router(
    *,
    viewer_for: RequestViewer,
    read_forecast: ReadForecast,
    read_cash_flow: ReadCashFlow,
) -> APIRouter:
    """The router over the one answer this area returns (`FCT-R26`)."""
    router = APIRouter()

    @router.get(FORECAST_PATH, response_model=None)
    async def the_forecast(request: Request) -> Response:
        """`FCT-S23`, `FCT-R26`, `FCT-R31`: the whole answer, from the one computation.

        The viewer is resolved first, so the figures are the ones that viewer may read (`FCT-R14`)
        and the zone the days are counted in is theirs (`FCT-R02`, `SPD-R06`); the answer comes from
        `ReadForecast`, which is the act every caller is handed, and nothing is added to it here.

        **Section 3.7's half is read too, and was added by slice 8.2.** `FCT-R31` returns a forecast
        to the dashboard, the Forecast page and any API caller from one computation, and `DSH-R04`
        makes a panel's figure equal what the endpoint that owns it returns — so the pay schedule,
        the periods and every account's running balance cross in this same answer, as the two acts
        this area already has. The Forecast page draws only the periods; the dashboard's Cash Flow
        and Running Balance panels draw the rest, from these figures and no others (`SPD-R36`).
        """
        viewer = await viewer_for(request)
        answer = await read_forecast(viewer=viewer)
        cash_flow = await read_cash_flow(viewer=viewer)
        return JSONResponse(
            forecast_facts(answer, time_zone=viewer.time_zone, cash_flow=cash_flow).model_dump()
        )

    return router
