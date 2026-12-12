"""The list, the month it adds up to, and the list as a file: `ACC-R35` to `ACC-R38`, `ACC-R54`.

Three routes, and they belong together: `GET /api/transactions` is the list,
`GET /api/months/{month}` is the month the dashboard reads, which is the same figure the list's body
carries (`ACC-R38`, `ACC-S35`), and `GET /api/transactions.csv` is the list's own rows written as a
file (`ACC-R54`, `ACC-R55`). One use case stands behind the first two, so they cannot disagree
(`SPD-R36`), and the third reads through the list's own scope and filters, so a file cannot hold
rows the list would not.

The list's filters are query words and nothing else: the month, a range (`from`/`to`, which Python
will not let a parameter be called, so it is aliased here), an account, a category, a tag, a text
over the description, payee and note, an amount range, an origin, a page and how big it is. Every
one of them is parsed by the domain (`spendle.accounts.domain.listing`), so a month that is not
one, an amount
that is not one, an origin that is not one of the three, a page size the list does not read at, and
filters that contradict each other are the same kind of refusal as everything else here — a `code` a
client branches on and a sentence a member reads (`SPD-R27`) — rather than the framework's own idea
of a well-formed query.

The export takes the same words and two fewer: neither the page nor its size is a filter, and a file
holds every match rather than a window on it (`ACC-R54`).

Nothing here decides what the list holds. What it does is name the viewer's zone in the month's
facts (`SPD-R06`, `SPD-R07`), give the page the size the request asked for (`ACC-R35`), and hand the
export the media type and the file name a browser saves (`ACC-R55`).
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
from spendle.accounts.application.exporting import ExportTransactionsCsv
from spendle.accounts.application.listing import ReadMonthFigures, ReadTransactions
from spendle.accounts.domain.listing import parse_filters, parse_month

#: `ACC-R55`: what the export answers with, and the header that makes a browser save it rather than
#: show it. The file's own name comes from the filters (`spendle.accounts.domain.exporting`).
CSV_MEDIA_TYPE = "text/csv"


def listings_router(
    *,
    viewer_for: RequestViewer,
    read_transactions: ReadTransactions,
    read_month_figures: ReadMonthFigures,
    export_transactions: ExportTransactionsCsv,
) -> APIRouter:
    """The router over the list, the month it totals and the file it exports (`ACC-R35`, `R54`)."""
    router = APIRouter()

    @router.get("/api/transactions", response_model=None)
    async def the_transaction_list(
        request: Request,
        month: str | None = None,
        date_from: str | None = Query(None, alias="from"),
        date_to: str | None = Query(None, alias="to"),
        account_id: str | None = None,
        category_id: str | None = None,
        tag_id: str | None = None,
        text: str | None = None,
        amount_from: str | None = None,
        amount_to: str | None = None,
        origin: str | None = None,
        page: int = 1,
        per_page: int | None = None,
    ) -> Response:
        """`ACC-S32` to `S36`, `ACC-S57`, `ACC-R35` to `ACC-R38`: one page, its count, the month."""
        viewer = await viewer_for(request)
        held = await read_transactions(
            viewer=viewer,
            filters=parse_filters(
                month=month,
                from_date=date_from,
                to_date=date_to,
                account_id=account_id,
                category_id=category_id,
                tag_id=tag_id,
                text=text,
                amount_from=amount_from,
                amount_to=amount_to,
                origin=origin,
                page=page,
                per_page=per_page,
            ),
        )
        return JSONResponse(transactions_page_facts(held, time_zone=viewer.time_zone).model_dump())

    @router.get("/api/transactions.csv", response_model=None)
    async def the_transaction_file(
        request: Request,
        month: str | None = None,
        date_from: str | None = Query(None, alias="from"),
        date_to: str | None = Query(None, alias="to"),
        account_id: str | None = None,
        category_id: str | None = None,
        tag_id: str | None = None,
        text: str | None = None,
        amount_from: str | None = None,
        amount_to: str | None = None,
        origin: str | None = None,
    ) -> Response:
        """`ACC-S51`, `ACC-R54`, `ACC-R55`: the list's rows, as a file a browser saves.

        The filters are the list's own and are read by the list's own parser, so a filter that is
        not one is refused here exactly as it is there, and the rows are the list's rows: the same
        scope, the same clause, the same order. There is no page, because a file holds every match
        (`ACC-R54`).
        """
        viewer = await viewer_for(request)
        exported = await export_transactions(
            viewer=viewer,
            filters=parse_filters(
                month=month,
                from_date=date_from,
                to_date=date_to,
                account_id=account_id,
                category_id=category_id,
                tag_id=tag_id,
                text=text,
                amount_from=amount_from,
                amount_to=amount_to,
                origin=origin,
            ),
        )
        return Response(
            content=exported.content,
            media_type=CSV_MEDIA_TYPE,
            headers={"Content-Disposition": f'attachment; filename="{exported.file_name}"'},
        )

    @router.get("/api/months/{month}", response_model=None)
    async def the_month(request: Request, month: str) -> Response:
        """`ACC-S35`, `ACC-R38`: the month's income, spending and net, for the dashboard."""
        viewer = await viewer_for(request)
        figures = await read_month_figures(viewer=viewer, month=parse_month(month))
        return JSONResponse(
            MonthAnswer(month=month_figures_facts(figures, time_zone=viewer.time_zone)).model_dump()
        )

    return router
