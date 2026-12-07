"""When the household's synced data was last written, crossed from the sync area: `FCT-R30`.

`SPD-R24` puts the freshness of synced data on every screen that shows it, and `FCT-R30` asks a
forecast to state it. The fact itself is `SYN-R07`'s — the time of a connection's last successful
sync — and the connections are the sync area's rows, so what crosses the boundary is this record,
here rather than in either area because both name it, for the reason
`spendle.shared.domain.commitments` and `spendle.shared.domain.totals` are here (`PLAN.md` §3).

**Nothing is the answer for a household that has never synced.** A connection nobody has synced
successfully holds no time at all (`SYN-R07`), and a household with no connection holds even less,
so `last_successful_sync_at` is an instant or nothing rather than an instant that happens to be old
(`FCT-R25`).

**And a connection a sync cannot run for is a second fact, added in slice 8.2.** `SYN-R26` names the
states a run does not call the bank for, and `DSH-R12` makes a panel say so when its synced figures
cannot be refreshed because of one — so the *states* cross too, as words rather than as a
connection:
no name, no account and never a credential, which is what keeps `SYN-R01`'s connection a resource
the
Owner reads and this a fact every member is told (`SPD-R24`). A household syncing normally answers
with none.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class StoppedReporting:
    """`SYN-R45`, `DSH-R12`: an account the source stopped naming, and the instant it last did.

    Slice 8.5 added this to the record, because `DSH-R12` makes a panel say on itself when its
    figures are incomplete *and* `SYN-R45` makes the mark a comparison rather than a state: an
    account is "no longer reported" when a later answer that worked left it out, so the fact is the
    two times the sync area already holds — the source's last word on the account, and the answer
    that stopped naming it.

    What crosses is the account the viewer may read and the instant; never the connection, never the
    source's own id and never a credential, for the reason `states_that_cannot_refresh` carries
    words rather than connections (`SPD-R24`). An account the viewer may not read is left out of the
    read entirely (`ACC-R09`), so nothing here can hint that it exists.
    """

    account_id: str
    last_reported_at: datetime


@dataclass(frozen=True)
class SyncedData:
    """`FCT-R30`, `SYN-R07`: the household's last successful sync, or nothing yet."""

    last_successful_sync_at: datetime | None = None
    #: `SYN-R26`, `DSH-R12`: the states of the connections a sync cannot run for, which is why a
    #: panel's figures are not being refreshed — empty for a household that is syncing normally.
    states_that_cannot_refresh: tuple[str, ...] = ()
    #: `SYN-R45`, `DSH-R12`: the accounts this viewer may read that a later successful answer left
    #: out, and when the source last named each — empty for a source that is naming everything.
    stopped_reporting: tuple[StoppedReporting, ...] = ()
    #: `SYN-R21`, `FCT-R30`: the hour of the household's day its daily sync runs at, or nothing when
    #: no connection can sync (`SYN-R26`) — none set up, or each one waiting on its Owner.
    sync_hour: int | None = None
