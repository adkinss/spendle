"""The sync area's side of the dashboard's ports: `DSH-R03`, `R12`, `R22`.

The dashboard declares a port for how fresh the synced input behind a panel is, and both halves of
that
answer are this area's: the time of the last successful sync (`SYN-R07`, `FCT-R30`) and the states
of
the connections a run does not call the bank for (`SYN-R26`). This is where the port is satisfied —
the
same arrangement `spendle.sync.adapters.forecast` and `spendle.sync.adapters.insights` have,
standing
in front of this area's one read of the household's synced data.

**A Viewer is told the state and nothing else about the connection.** `SYN-R01` makes the connection
resource an Owner's, but `SPD-R24` makes the freshness of synced data every member's and `DSH-R12`
requires a panel to say when its figures cannot be refreshed — so what crosses is a state word,
never a
name, an account or a credential.

**And since slice 8.5 the third fact of `DSH-R12` crosses here too** (`SYN-R45`): the accounts a
later successful answer left out are decided by the sync area's own use case — inside the asking
member's scope, because which accounts a member may read is `ACC-R09`'s rule and the mark may not be
about an account the reader cannot see — and this class hands that one record on unchanged. Nothing
is narrowed here: the read is `DSH-R03`'s whole answer, and what each of the seven panels says about
it is the dashboard's own (`DSH-R12`, `DSH-R22`).
"""

from __future__ import annotations

from spendle.shared.domain.syncing import SyncedData
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.synced import ReadTheLastSuccessfulSync


class TheSyncedDataForTheDashboard:
    """`FCT-R30`, `DSH-R22`: when the household's data was last written, and what is not
    refreshing."""

    def __init__(self, *, last_sync: ReadTheLastSuccessfulSync) -> None:
        self._last_sync = last_sync

    async def synced_data(self, *, viewer: Viewer) -> SyncedData:
        """`SYN-R07`, `SYN-R26`: the household's most recent success and the states holding it
        back."""
        return await self._last_sync(viewer=viewer)
