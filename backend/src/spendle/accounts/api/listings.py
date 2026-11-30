"""The list and the month it adds up to: `ACC-R35` to `ACC-R38` through HTTP.

Two routes, and they belong together: `GET /api/transactions` is the list, and
`GET /api/months/{month}` is the month the dashboard reads, which is the same figure the list's body
carries (`ACC-R38`, `ACC-S35`). One use case stands behind both, so the two cannot disagree
(`SPD-R36`).

The list's filters are query words and nothing else: the month, a range (`from`/`to`, which Python
will not let a parameter be called, so it is aliased here), an account, a category, a text over the
description, payee and note, an amount range, an origin and a page. Every one of them is parsed by
the domain (`spendle.accounts.domain.listing`), so a month that is not one, an amount that is not
one, an origin that is not one of the three and filters that contradict each other are the same kind
of refusal as everything else here — a `code` a client branches on and a sentence a member reads
(`SPD-R27`) — rather than the framework's own idea of a well-formed query.

Nothing here decides what the list holds. What it does is name the viewer's zone in the month's
facts (`SPD-R06`, `SPD-R07`) and give the page the size `ACC-R35` fixes.
"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response

from spendle.accounts.api.facts import (
    MonthAnswer,
    month_figures_facts,
    transactions_page_facts,
)
from spendle.accounts.api.viewer import RequestViewer
from spendle.accounts.application.listing import ReadMonthFigures, ReadTransactions
from spendle.accounts.domain.listing import parse_filters, parse_month


def listings_router(
    *,
    viewer_for: RequestViewer,
    read_transactions: ReadTransactions,
    read_month_figures: ReadMonthFigures,
) -> APIRouter:
    """The router over the list and over the month it totals (`ACC-R35` to `ACC-R38`)."""
    router = APIRouter()

    @router.get("/api/transactions", response_model=None)
    async def the_transaction_list(
        request: Request,
        month: str | None = None,
        date_from: str | None = Query(None, alias="from"),
        date_to: str | None = Query(None, alias="to"),
        account_id: str | None = None,
        category_id: str | None = None,
        text: str | None = None,
        amount_from: str | None = None,
        amount_to: str | None = None,
        origin: str | None = None,
        page: int = 1,
    ) -> Response:
        """`ACC-S32` to `S36`, `ACC-R35` to `ACC-R38`: one page, its count, and the month."""
        viewer = await viewer_for(request)
        held = await read_transactions(
            viewer=viewer,
            filters=parse_filters(
                month=month,
                from_date=date_from,
                to_date=date_to,
                account_id=account_id,
                category_id=category_id,
                text=text,
                amount_from=amount_from,
                amount_to=amount_to,
                origin=origin,
                page=page,
            ),
        )
        return JSONResponse(transactions_page_facts(held, time_zone=viewer.time_zone).model_dump())

    @router.get("/api/months/{month}", response_model=None)
    async def the_month(request: Request, month: str) -> Response:
        """`ACC-S35`, `ACC-R38`: the month's income, spending and net, for the dashboard."""
        viewer = await viewer_for(request)
        figures = await read_month_figures(viewer=viewer, month=parse_month(month))
        return JSONResponse(
            MonthAnswer(month=month_figures_facts(figures, time_zone=viewer.time_zone)).model_dump()
        )

    return router
