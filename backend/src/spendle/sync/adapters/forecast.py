"""The sync area's side of the forecast's freshness port: `FCT-R30`.

The forecast declares the port (`spendle.forecast.application.ports.SyncedDataReader`) and the
connections are this area's rows, so this is where the two are joined — the same arrangement as
`spendle.bills.adapters.forecast`, and for the same reason: no area reaches into another's layers
(`PLAN.md` section 3), so a crossing is a small adapter in the area that owns the reading and a
record both areas can name (`spendle.shared.domain.syncing`).

It adds nothing to the read it stands in front of: `ReadTheLastSuccessfulSync` is this area's own
use case over this area's own database, and it is a named class rather than a bare callable because
the composition root hands over one thing with one name, which is what `PLAN.md` section 3 asks an
adapter to be.
"""

from __future__ import annotations

from spendle.shared.domain.syncing import SyncedData
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.forecast import ReadTheLastSuccessfulSync


class LastSyncForTheForecast:
    """`FCT-R30`: when the household's synced data was last written, in the viewer's household."""

    def __init__(self, *, last_sync: ReadTheLastSuccessfulSync) -> None:
        self._last_sync = last_sync

    async def the_last_successful_sync(self, *, viewer: Viewer) -> SyncedData:
        """`FCT-R30`: the household's most recent success, or nothing if it has never synced."""
        return await self._last_sync(viewer=viewer)
