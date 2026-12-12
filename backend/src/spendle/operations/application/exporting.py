"""Exporting a household's data: `OPS-R27` to `OPS-R31`, as one use case and three steps.

1. **Every area is asked for the files it owns** (`the_areas`), each answering the rows *this*
   viewer may read. The scoping is the owning area's own rule (`ACC-R11`'s accounts, `BIL-R36`'s
   bills), so nothing here filters a row and `OPS-R28` is a fact about four areas rather than a
   check in one (`spendle.operations.application.ports.TheRowsAnAreaExports` says why).
2. **The answers are checked and ordered** (`the_files_in_the_order_of_the_requirement`), the README
   is written from them (`the_readme`), and what the archive holds is that order with the README
   between the member's twelve files and an Owner's three (`the_entries`). A file that is missing or
   that carries a credential is refused here, before any bytes exist.
3. **The archive is written** (`TheArchives`) and named for the day the household is having
   (`SPD-R06`), which is the day a member reading the file list would name.

**What is deliberately not here.** Nothing is stored and nothing is audited: an export is a read,
and `SPD-R20`'s promise is that a household's data comes out rather than that the coming-out is an
act — the same choice `spendle.accounts.application.exporting` makes for one file of it, and the
reason no requirement asks for an export to appear in the trail.

**An Owner's three files are asked for by role, and refused by role.** `OPS-R29` gives the member
list, the settings and the trail to an `OWNER`, so this asks the identity area for them only when
the viewer is one — and that area's own answer refuses them to anybody else as well, because who may
read the member list is `IDN-R52`'s rule and it is not this area's to overrule.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from spendle.operations.application.ports import (
    TheArchiveOfFiles,
    TheRowsAnAreaExports,
)
from spendle.operations.domain.exporting import (
    the_archive_name,
    the_entries,
    the_files_in_the_order_of_the_requirement,
    the_readme,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.exporting import AFile
from spendle.shared.domain.timezone import to_local
from spendle.shared.domain.viewer import Role, Viewer


@dataclass(frozen=True)
class AnExport:
    """`OPS-R27`: one member's export — its name, the files it holds, and the archive's bytes."""

    file_name: str
    files: tuple[AFile, ...]
    content: bytes


class ExportTheHousehold:
    """`OPS-R27` to `OPS-R31`: everything a member may read, as one ZIP they download."""

    def __init__(
        self,
        *,
        areas: Sequence[TheRowsAnAreaExports],
        archives: TheArchiveOfFiles,
        clock: Clock,
    ) -> None:
        self._areas = areas
        self._archives = archives
        self._clock = clock

    async def __call__(self, *, viewer: Viewer) -> AnExport:
        """`OPS-R27`, `OPS-R31`: the viewer's data, as the file their browser saves.

        Every area is asked, in the order the composition root named them, because two of them own
        files that are scoped differently (`ACC-R11` against `BIL-R36`) and the list's order is what
        makes the archive's order the same twice. The day is read from the clock in the household's
        own zone rather than UTC's: an export taken at 21:00 in New York belongs to the day the
        member is having (`SPD-R05`, `SPD-R06`).
        """
        held: list[AFile] = []
        for area in self._areas:
            held.extend(await area.files_for(viewer=viewer))
        for_an_owner = viewer.role is Role.OWNER
        files = the_files_in_the_order_of_the_requirement(tuple(held), for_an_owner=for_an_owner)
        readme = the_readme(files)
        return AnExport(
            file_name=the_archive_name(day=to_local(self._clock.now(), viewer.time_zone).date()),
            files=files,
            content=self._archives.write(
                entries=the_entries(files, readme=readme, for_an_owner=for_an_owner)
            ),
        )
