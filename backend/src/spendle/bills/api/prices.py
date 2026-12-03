"""Accepting a price: `BIL-S34` over HTTP (`BIL-R35`).
One route, because a price history has one act on it. An entry is recorded by a hand link
(`BIL-R34`, `spendle.bills.api.occurrences`), and this is the act that makes one the bill's own
expectation: the bill expects the new amount, the dates nobody has settled expect it too, the dates
a member has answered keep what was expected of them, and the entry keeps the member who accepted it
and the moment (`BIL-R35`). Nothing about it moves a date, so nothing here recomputes a schedule.

The two refusals are the act's own, in the shape every other act of this area has: an entry that is
not there, and one a member has accepted already.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from spendle.bills.api.facts import MadeBillFacts, bill_facts
from spendle.bills.api.viewer import RequestViewer
from spendle.bills.application.prices import AcceptPriceChange

PRICE_CHANGES_PATH = "/api/bill-price-changes"


def prices_router(
    *, viewer_for: RequestViewer, accept_price_change: AcceptPriceChange
) -> APIRouter:
    """The router over the one act a price history has."""
    router = APIRouter()

    @router.post(f"{PRICE_CHANGES_PATH}/{{price_change_id}}/accept", response_model=None)
    async def accept_a_price(request: Request, price_change_id: str) -> Response:
        """`BIL-S34`, `BIL-R35`: the amount becomes the bill's, and the open dates follow it."""
        viewer = await viewer_for(request, writes=True)
        priced = await accept_price_change(viewer=viewer, price_change_id=price_change_id)
        return JSONResponse(MadeBillFacts(bill=bill_facts(priced)).model_dump())

    return router
