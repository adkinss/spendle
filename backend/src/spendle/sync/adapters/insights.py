"""The sync area's side of the insights area's freshness port: `INS-R30`.

The insights area declares the port (`spendle.insights.application.ports.SyncedDataReader`) and the
connections are this area's rows, so this is where the two are joined — the same arrangement as
`spendle.sync.adapters.forecast`, and for the same reason: no area reaches into another's layers
(`PLAN.md` section 3), so a crossing is a small adapter in the area that owns the reading and a
record both areas can name (`spendle.shared.domain.syncing`).

It adds nothing to the read it stands in front of, and it shares that read with the forecast's
crossing: `ReadTheLastSuccessfulSync` is this area's own use case over this area's own database, and
what `INS-R30` asks for is the instant it answers with and nothing else about a connection.
"""

from __future__ import annotations

from spendle.shared.domain.syncing import SyncedData
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.synced import ReadTheLastSuccessfulSync


class LastSyncForTheInsights:
    """`INS-R30`: when the household's synced data was last written, in the viewer's household."""

    def __init__(self, *, last_sync: ReadTheLastSuccessfulSync) -> None:
        self._last_sync = last_sync

    async def the_last_successful_sync(self, *, viewer: Viewer) -> SyncedData:
        """`INS-R30`: the household's most recent success, or nothing if it has never synced."""
        return await self._last_sync(viewer=viewer)
