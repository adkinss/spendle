"""The export's route: `OPS-R27`, one member's own data as a file their browser saves.
 One route and one `GET`, because an export is a read: there is nothing to submit, no page of a list

to ask for, and nothing on the instance changes. The answer's two facts are what make it a
*download* rather than a document the browser renders — `application/zip`, and a
`Content-Disposition` naming the file — and the name is the domain's (`the_archive_name`), the
household's own day. The viewer comes from the same gate every other route uses (`OPS-R27` is about
"any member", so there is no role check here: a `VIEWER` reads shared data like anybody else, and
`OPS-R29`'s three extra files are decided by the identity area's own answer rather than by this
route).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import Response

from spendle.operations.api.viewer import RequestViewer
from spendle.operations.application.exporting import ExportTheHousehold

#: `OPS-R27`: the route, and what the answer is. The file's own name comes from the use case.
EXPORT_PATH = "/api/export"
ARCHIVE_MEDIA_TYPE = "application/zip"


def exporting_router(
    *, viewer_for: RequestViewer, export_the_household: ExportTheHousehold
) -> APIRouter:
    """The router over the export (`OPS-R27`)."""
    router = APIRouter()

    @router.get(EXPORT_PATH, response_model=None)
    async def the_export(request: Request) -> Response:
        """`OPS-S21` to `S24`: the viewer's data, as a ZIP a browser copies to disk.

        Nothing is read from the request but the viewer. The whole archive is built before it is
        answered, because a ZIP is not a stream this application can promise to finish: a failure
        half-way through a download would leave a member with a file that looks like an export and
        is not one, and an export is the one thing a member keeps.
        """
        viewer = await viewer_for(request)
        exported = await export_the_household(viewer=viewer)
        return Response(
            content=exported.content,
            media_type=ARCHIVE_MEDIA_TYPE,
            headers={"Content-Disposition": f'attachment; filename="{exported.file_name}"'},
        )

    return router
