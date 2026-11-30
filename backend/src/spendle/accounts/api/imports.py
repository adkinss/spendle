"""The import resource: a file previewed, and a file stored (`ACC-R39` to `ACC-R48`).

Two routes over one file, because `ACC-R41`'s preview and `ACC-R45`'s write are two moments of one
decision: the first answers what the rows would become and stores nothing, the second stores them
and answers the report `ACC-R47` ends an import with. Both take the file and the mapping in the same
multipart body, and `python-multipart` is why a member's own file can be sent as what it is rather
than base64'd into JSON.

Where the line between a route and a rule falls is 2.3's line and 2.4's: the format, the order and
the column names are read as text here and turned into the domain's words by the domain's own
parsers, so a format that is not one is the same kind of refusal as an amount that is not one — a
`code` a client branches on and a sentence a member reads (`SPD-R27`). The request is only the shape
of the form.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, Response

from spendle.accounts.api.facts import MadeImportFacts, import_report_facts, preview_facts
from spendle.accounts.api.viewer import RequestViewer
from spendle.accounts.application.importing import ImportCsvTransactions, PreviewCsvImport
from spendle.accounts.domain.importing import ColumnMapping, parse_date_format, parse_date_order

#: `ACC-R47` with `ACC-R41`: an import was made, and the body is what became of the file.
CREATED = 201


def _the_mapping(
    *,
    date_column: str,
    description_column: str,
    date_format: str,
    amount_column: str | None,
    debit_column: str | None,
    credit_column: str | None,
    payee_column: str | None,
    category_column: str | None,
    memo_column: str | None,
    date_order: str | None,
) -> ColumnMapping:
    """`ACC-R39`, `ACC-R40`: the form's fields as the mapping the domain reads a file with.

    The two words are parsed by the domain (`parse_date_format`, `parse_date_order`), and every
    optional column is nothing when the member did not map it, which is what an unmapped field
    means.
    """
    return ColumnMapping(
        date_column=date_column,
        description_column=description_column,
        amount_column=amount_column,
        debit_column=debit_column,
        credit_column=credit_column,
        payee_column=payee_column,
        category_column=category_column,
        memo_column=memo_column,
        date_format=parse_date_format(date_format),
        date_order=None if date_order is None else parse_date_order(date_order),
    )


async def _the_upload(file: UploadFile) -> tuple[str, bytes]:
    """`ACC-R39`, `ACC-R44`: the member's file, by the name it came with and its own bytes.

    The name is what `ACC-R48` stores on every row, so it is read before the bytes are: a file whose
    name the browser did not send is still a file, and it is named for what it is.
    """
    name = file.filename or "import.csv"
    return name, await file.read()


def imports_router(
    *,
    viewer_for: RequestViewer,
    preview_import: PreviewCsvImport,
    import_transactions: ImportCsvTransactions,
) -> APIRouter:
    """The router over a file: read once to be checked, and read again to be stored."""
    router = APIRouter()

    @router.post("/api/imports/preview", response_model=None)
    async def preview_a_file(
        request: Request,
        file: Annotated[UploadFile, File()],
        account_id: str = Form(),
        date_column: str = Form(),
        description_column: str = Form(),
        date_format: str = Form(),
        amount_column: str | None = Form(None),
        debit_column: str | None = Form(None),
        credit_column: str | None = Form(None),
        payee_column: str | None = Form(None),
        category_column: str | None = Form(None),
        memo_column: str | None = Form(None),
        date_order: str | None = Form(None),
    ) -> Response:
        """`ACC-S37`, `ACC-R41`, `ACC-R46`: the first rows as they would be, storing nothing."""
        viewer = await viewer_for(request, writes=True)
        file_name, content = await _the_upload(file)
        previewed = await preview_import(
            viewer=viewer,
            account_id=account_id,
            file_name=file_name,
            content=content,
            mapping=_the_mapping(
                date_column=date_column,
                description_column=description_column,
                date_format=date_format,
                amount_column=amount_column,
                debit_column=debit_column,
                credit_column=credit_column,
                payee_column=payee_column,
                category_column=category_column,
                memo_column=memo_column,
                date_order=date_order,
            ),
        )
        return JSONResponse(preview_facts(previewed).model_dump())

    @router.post("/api/imports", response_model=None)
    async def store_a_file(
        request: Request,
        file: Annotated[UploadFile, File()],
        account_id: str = Form(),
        date_column: str = Form(),
        description_column: str = Form(),
        date_format: str = Form(),
        amount_column: str | None = Form(None),
        debit_column: str | None = Form(None),
        credit_column: str | None = Form(None),
        payee_column: str | None = Form(None),
        category_column: str | None = Form(None),
        memo_column: str | None = Form(None),
        date_order: str | None = Form(None),
    ) -> Response:
        """`ACC-S37` to `ACC-S46`, `ACC-R45` to `ACC-R48`: the file is stored, or none of it is."""
        viewer = await viewer_for(request, writes=True)
        file_name, content = await _the_upload(file)
        imported = await import_transactions(
            viewer=viewer,
            account_id=account_id,
            file_name=file_name,
            content=content,
            mapping=_the_mapping(
                date_column=date_column,
                description_column=description_column,
                date_format=date_format,
                amount_column=amount_column,
                debit_column=debit_column,
                credit_column=credit_column,
                payee_column=payee_column,
                category_column=category_column,
                memo_column=memo_column,
                date_order=date_order,
            ),
        )
        return JSONResponse(
            MadeImportFacts(report=import_report_facts(imported)).model_dump(), status_code=CREATED
        )

    return router
