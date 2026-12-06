"""The record each call leaves, as the Owner reads it: `LLM-S19`, `LLM-R24` (slice 10.5).

One read, and the order of its steps is the order of the rules: who may read is decided first
(`LLM-R20`, `IDN-R50`), then the window and the cap are this read's own (`CALLS_WINDOW`,
`THE_MOST_ROWS`, which is what `calls.html` draws), then the rows come back newest first with the
member behind each one resolved to the name a reader knows them by.

**Nothing here sends anything.** The record is a table, so reading it asks no provider, makes no
call and cannot move the household's day (`LLM-R10`): what an Owner reads is what earlier calls
already left (`LLM-R24`), and a reused answer left nothing at all (`LLM-R25`).

**The member is resolved rather than stored.** `LLM-R24` records the member by id, so the name a row
is read with comes from the identity area at the moment of reading (`TheHouseholdMembers`), which is
the same arrangement the audit trail's reader makes for the member behind an act.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from spendle.narration.application.ports import Database
from spendle.narration.domain.calls import (
    CALLS_WINDOW,
    THE_MOST_ROWS,
    NarrationCall,
    require_an_owner_who_may_read,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.viewer import Role, Viewer


@dataclass(frozen=True)
class WhoAsked:
    """`LLM-R24`: the member behind a call, as the record's reader sees them."""

    name: str
    role: Role


@dataclass(frozen=True)
class NarrationCallEntry:
    """`LLM-R24`: one recorded call, and the member behind it as that member stands now."""

    call: NarrationCall
    member_id: str
    #: Nothing when the id names no member of this household, which cannot happen while `IDN-R44`
    #: deactivates rather than deletes — and which leaves a row readable rather than unreadable if
    #: it ever did.
    member: WhoAsked | None


@dataclass(frozen=True)
class TheCallRecords:
    """`calls.html`: the rows the panel draws, and the window they were read over."""

    since: datetime
    calls: tuple[NarrationCallEntry, ...]


class ReadTheCallRecords:
    """`LLM-S19`, `LLM-R20`, `LLM-R24`: the calls this household made, for an active Owner."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer) -> TheCallRecords:
        """`calls.html`: the newest calls of the last thirty days, or the refusal of a role."""
        require_an_owner_who_may_read(viewer)
        since = self._clock.now() - CALLS_WINDOW
        async with self._database.repositories() as repositories:
            rows = await repositories.calls.recent_in(
                viewer.household_id, since=since, limit=THE_MOST_ROWS
            )
            named = await repositories.members.named_in(viewer.household_id)
        return TheCallRecords(
            since=since,
            calls=tuple(
                NarrationCallEntry(
                    call=row.call,
                    member_id=row.member_id,
                    member=_who_asked(named.get(row.member_id)),
                )
                for row in rows
            ),
        )


def _who_asked(named: tuple[str, Role] | None) -> WhoAsked | None:
    """One member's name and role, as the row reads them, or nothing when they are not here."""
    if named is None:
        return None
    name, role = named
    return WhoAsked(name=name, role=role)
