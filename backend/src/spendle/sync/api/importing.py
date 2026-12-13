"""Importing a PayPal activity file: `PPL-R20`, and the two routes a file takes.

Two routes over one file, because `ACC-R41`'s preview and `ACC-R45`'s write are two moments of one
decision: the first answers what the rows would become and stores nothing, the second stores them
and answers the report `ACC-R47` ends an import with. Both are acts on a **connection** rather than
on an account — `PPL-R20` puts a file's rows on the account the connection's own household-currency
balance is mapped to — so both are addressed by the connection's id and neither carries an account.

The file arrives as a multipart part rather than as base64 in JSON, which is how a browser sends one
and what `python-multipart` is here for (`accounts/api/imports.py` is the same shape for a bank's
file). Nothing else is in the body: `PPL-R21` reads the file by its own header, so there is no
mapping to carry and no column to name.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import JSONResponse, Response

from spendle.sync.api.facts import (
    MadeImportFacts,
    MadeImportPreviewFacts,
    import_preview_facts,
    import_report_facts,
)
from spendle.sync.api.viewer import RequestViewer
from spendle.sync.application.importing import ImportPayPalActivity, PreviewPayPalActivity

#: `PPL-R20`: **Import file** on one connection, and the same file read to be checked.
CONNECTIONS_PATH = "/api/connections"
#: `ACC-R47`: an import was made, and the body is what became of the file.
CREATED = 201
#: What a file is named for `ACC-R48` when the browser did not send a name — PayPal's own.
WITHOUT_A_NAME = "Download.CSV"


def connection_import_path(connection_id: str) -> str:
    """`PPL-R20`: the import of one connection, which is where a file's rows are stored."""
    return f"{CONNECTIONS_PATH}/{connection_id}/import"


def connection_import_preview_path(connection_id: str) -> str:
    """`PPL-R20`, `ACC-R41`: the same file, read once to be checked, storing nothing."""
    return f"{connection_import_path(connection_id)}/preview"


async def _the_upload(file: UploadFile) -> tuple[str, bytes]:
    """`PPL-R20`, `ACC-R48`: the member's file, by the name it came with and its own bytes.

    The name is what `ACC-R48` stores on every row, so it is read before the bytes are: a file whose
    name the browser did not send is still a file, and it is named for what PayPal calls it.
    """
    return file.filename or WITHOUT_A_NAME, await file.read()


def imports_router(
    *,
    viewer_for: RequestViewer,
    preview_activity: PreviewPayPalActivity,
    import_activity: ImportPayPalActivity,
) -> APIRouter:
    """The router over a PayPal activity file: read once to be checked, read again to be stored."""
    router = APIRouter()

    @router.post(f"{CONNECTIONS_PATH}/{{connection_id}}/import/preview", response_model=None)
    async def preview_a_paypal_file(
        request: Request, connection_id: str, file: Annotated[UploadFile, File()]
    ) -> Response:
        """`PPL-S22`, `ACC-R41`, `PPL-R20` to `PPL-R23`: the first rows, and nothing stored."""
        viewer = await viewer_for(request, writes=True)
        file_name, content = await _the_upload(file)
        previewed = await preview_activity(
            viewer=viewer, connection_id=connection_id, file_name=file_name, content=content
        )
        return JSONResponse(
            MadeImportPreviewFacts(preview=import_preview_facts(previewed)).model_dump()
        )

    @router.post(f"{CONNECTIONS_PATH}/{{connection_id}}/import", response_model=None)
    async def store_a_paypal_file(
        request: Request, connection_id: str, file: Annotated[UploadFile, File()]
    ) -> Response:
        """`PPL-S22` to `PPL-S25`, `PPL-R20` to `PPL-R23`: the file is stored, or none of it is."""
        viewer = await viewer_for(request, writes=True)
        file_name, content = await _the_upload(file)
        imported = await import_activity(
            viewer=viewer, connection_id=connection_id, file_name=file_name, content=content
        )
        return JSONResponse(
            MadeImportFacts(report=import_report_facts(imported)).model_dump(),
            status_code=CREATED,
        )

    return router
