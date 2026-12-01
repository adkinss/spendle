"""The run history an Owner reads: `SYN-R48`, with `SYN-R01` and `SYN-R49`.

One read, bounded by the rule rather than by a page: the last thirty runs of one connection
(`RECENT_RUNS`), newest first, which is what the approved run history draws
(`docs/mocks/phase-03-simplefin/run-history.html`). `SYN-R48` says an Owner reads it and the
household's members do not, which is `SYN-R01`'s own rule applied to one more resource — so this is
an act like the others here, and the connection is looked up by the viewer's household like every
other read of one, so another household's history is not found rather than found and refused.

What a run record holds is `SYN-R49`'s business and `sync.domain.runs`'s; what this act decides is
only which runs a screen is given, and in what order.
"""

from __future__ import annotations

from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.connections import readable_connection
from spendle.sync.application.ports import Database
from spendle.sync.domain.connections import require_an_owner
from spendle.sync.domain.runs import RECENT_RUNS, SyncRun


class ReadRuns:
    """`SYN-R48`: the last thirty runs of one connection, which only an Owner reads."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, connection_id: str) -> list[SyncRun]:
        """Its finished runs, newest first, or the refusal of a viewer or of a connection."""
        require_an_owner(viewer)
        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            return await repositories.runs.recent_for(connection.id, limit=RECENT_RUNS)
