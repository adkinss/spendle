"""Making a Venmo connection: one way in, and it is a file (`VNM-R01`, `R02`).

**One act, and no second.** Venmo publishes no API for a consumer account (`docs/research/venmo.md`
section 1), so there is no credential to paste and no second way to write down: the act takes a name
alone, makes a connection by `FILE`, and writes the one account it reports in the same transaction —
so a Venmo connection is never one with nothing to map (`VNM-R02`). A connection by file holds no
credential at all, which the row's own check states (`SYN-R58`), and nothing here ever makes a
request: there is no client to make one with.

**No log line, and that is not an omission.** The line PayPal's acts write is about a *credential*
(`SYN-R11`, `OPS-R37`): it says a credential was accepted or replaced, and it names the connection
rather than any part of the value. A Venmo connection has no credential and calls nothing, so there
is nothing for a line to be about and no secret that could reach one.
"""

from __future__ import annotations

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.ports import Database
from spendle.sync.domain.connections import (
    Connection,
    check_name,
    new_connection,
    require_an_owner,
    require_room_for_another,
)
from spendle.sync.domain.services import Service
from spendle.sync.domain.venmo import (
    DEFAULT_VENMO_NAME,
    the_account_a_file_connection_reports,
)
from spendle.sync.domain.ways import Way

#: `SYN-R53`: the service every act here makes a connection of.
VENMO = Service.VENMO


def the_name(name: str | None) -> str:
    """`VNM-R01`: the name the form gave, or the word Venmo when it gave none.

    The approved page says the field is optional and that Spendle uses the name *Venmo* when it is
    left empty (`docs/mocks/phase-24-venmo/add-venmo.html`), which is `SYN-R07`'s own rule applied
    to the fallback: a name that is nothing but spaces is a name the form left empty.
    """
    given = (name or "").strip()
    return check_name(given or DEFAULT_VENMO_NAME)


class AddVenmoConnection:
    """`VNM-R01`, `R02`, `SYN-R06`: a Venmo connection by file, from a name alone."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, name: str | None = None) -> Connection:
        """The connection and the one account it reports, or the refusal of a viewer or a room."""
        require_an_owner(viewer)
        now = self._clock.now()
        connection = new_connection(
            id=new_id(self._clock),
            household_id=viewer.household_id,
            name=the_name(name),
            service=VENMO,
            way=Way.FILE,
            created_by_member_id=viewer.member_id,
            now=now,
        )
        async with self._database.repositories() as repositories:
            # `SYN-R06`: Venmo's own room, read before anything is written, so a household at its
            # number of Venmo connections stores nothing at all.
            require_room_for_another(
                await repositories.connections.count_live(viewer.household_id, service=VENMO),
                service=VENMO,
            )
            # `SYN-R58`: no credential, so the column is NULL and the row's own check agrees.
            await repositories.connections.add(connection, access_url=None)
            # `VNM-R02`: the one account the connection reports is written in the same transaction
            # as the connection, so a Venmo connection is never one with nothing to map.
            await repositories.reported.record(
                connection.id,
                accounts=[
                    the_account_a_file_connection_reports(
                        id=new_id(self._clock), connection_id=connection.id, at=now
                    )
                ],
            )
        return connection
