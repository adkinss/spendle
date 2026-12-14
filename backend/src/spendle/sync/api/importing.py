"""Importing a file a member holds: `PPL-R20` and `VNM-R12`, and the two routes a file takes.

Two routes over one file, because `ACC-R41`'s preview and `ACC-R45`'s write are two moments of one
decision: the first answers what the rows would become and stores nothing, the second stores them
and answers the report `ACC-R47` ends an import with. Both are acts on a **connection** rather than
on an account — `PPL-R20` puts a file's rows on the account the connection's own household-currency
balance is mapped to — so both are addressed by the connection's id and neither carries an account.

**One address serves both services.** Which reader and which rules read the file is the connection's
own service's business (`VNM-R01` gives a Venmo connection one way in, and it is a statement), so a
page that says *Import file* or *Import statement* posts here and the server reads what that
connection's service writes. Nothing in the body says which service it is and nothing sniffs the
file's bytes: the connection already carries the answer.

The file arrives as a multipart part rather than as base64 in JSON, which is how a browser sends one
and what `python-multipart` is here for (`accounts/api/imports.py` is the same shape for a bank's
file). Nothing else is in the body: the file's own header is read (`PPL-R21`, `VNM-R05`), so there
is no mapping to carry and no column to name — and a file the browser sent with no name is named for
what its service calls the download (`THE_FILE_WITHOUT_A_NAME`).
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
from spendle.sync.application.importing import ImportAFile, PreviewAFile

#: `PPL-R20`, `VNM-R12`: **Import file** or **Import statement** on one connection, and the same
#: file read to be checked.
CONNECTIONS_PATH = "/api/connections"
#: `ACC-R47`: an import was made, and the body is what became of the file.
CREATED = 201
#: What a file is named for `ACC-R48` when the browser did not send a name. A browser sends the name
#: of the file the member chose, so this is the fallback an API client meets rather than a screen.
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
    name the browser did not send is still a file, and it is named for what the download is called.
    """
    return file.filename or WITHOUT_A_NAME, await file.read()


def imports_router(
    *,
    viewer_for: RequestViewer,
    preview_a_file: PreviewAFile,
    import_a_file: ImportAFile,
) -> APIRouter:
    """The router over a member's file: read once to be checked, read again to be stored."""
    router = APIRouter()

    @router.post(f"{CONNECTIONS_PATH}/{{connection_id}}/import/preview", response_model=None)
    async def preview_the_file(
        request: Request, connection_id: str, file: Annotated[UploadFile, File()]
    ) -> Response:
        """`PPL-S22`, `VNM-S14`, `ACC-R41`: the first rows, and nothing stored."""
        viewer = await viewer_for(request, writes=True)
        file_name, content = await _the_upload(file)
        previewed = await preview_a_file(
            viewer=viewer, connection_id=connection_id, file_name=file_name, content=content
        )
        return JSONResponse(
            MadeImportPreviewFacts(preview=import_preview_facts(previewed)).model_dump()
        )

    @router.post(f"{CONNECTIONS_PATH}/{{connection_id}}/import", response_model=None)
    async def store_the_file(
        request: Request, connection_id: str, file: Annotated[UploadFile, File()]
    ) -> Response:
        """`PPL-S22` to `PPL-S25`, `VNM-S14`, `ACC-R47`: the file is stored, or none of it is."""
        viewer = await viewer_for(request, writes=True)
        file_name, content = await _the_upload(file)
        imported = await import_a_file(
            viewer=viewer, connection_id=connection_id, file_name=file_name, content=content
        )
        return JSONResponse(
            MadeImportFacts(report=import_report_facts(imported)).model_dump(),
            status_code=CREATED,
        )

    return router
