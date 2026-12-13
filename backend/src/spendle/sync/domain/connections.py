"""Who may make, change and delete a connection (`SYN-R01`), and what one is (`SYN-R07`, `R08`).

Only an Owner, and an active one: the role is `IDN-R07`'s, and a deactivated member holds no session
to make a request with (`IDN-R44`), so the viewer a route resolves is always an active member's and
the rule left to state is the role.

It is stated once, here, so every act on a connection — the claim, the mapping, the disconnect and
the manual sync — is refused in the same words (`IDN-R50`).

`SYN-R07`'s record and the two facts about a connection's *life* are here as well. A connection has
a name, a state (`SYN-R29`) and the times of its last successful sync and its last attempt; the one
thing it does **not** carry is the credential. The Access URL is stored encrypted (`SYN-R09`) and is
never part of the record a rule reads or a response writes, so a rule that held one could leak it by
accident (`SYN-R11`); the repository is the only thing that ever sees it, on the way in and on the
way out to a call.

The **service** (`SYN-R53`) and the **way** (`SYN-R58`) are the two facts about how a connection
reads, and neither has a default here: both are set when the connection is made and never
afterwards, so a builder that filled either in for its caller could make a connection that reads a
way nobody chose. A connection by `FILE` holds no credential at all, which is the schema's own rule
as well as this one's.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from spendle.shared.domain.errors import Forbidden, ValidationFailed
from spendle.shared.domain.viewer import Role, Viewer
from spendle.sync.domain.errors import TooManyConnections
from spendle.sync.domain.services import Service, limit_for
from spendle.sync.domain.states import AttemptOutcome, ConnectionState
from spendle.sync.domain.ways import Way

#: `SYN-R07`: how long a connection's name may be, which is the same shape an account's name has.
NAME_MAX_LENGTH = 64


def require_an_owner(viewer: Viewer) -> None:
    """`SYN-R01`, `IDN-R50`: only an active Owner manages a connection, and the refusal says so."""
    if viewer.role is not Role.OWNER:
        raise Forbidden("Only an Owner can manage connections.", viewer.role)


@dataclass(frozen=True)
class Connection:
    """`SYN-R07`: the facts of a connection, and never its credential.

    The credential is deliberately absent. It is the whole secret of a connection (`SYN-R09`) and
    every place a record can go — a response, a log line, an audit record — is one `SYN-R11` forbids
    it to be; keeping it out of the record is what makes that true by construction rather than by
    everyone remembering.
    """

    id: str
    household_id: str
    name: str
    #: `SYN-R53`: the service it was made with. It is set when the connection is made and is never
    #: changed afterwards, so no act on a connection writes it and no edit offers it.
    service: Service
    #: `SYN-R58`: the way it reads, set when it is made and never changed afterwards, exactly as the
    #: service is. It decides whether the connection holds a credential at all, which is why the
    #: record of a connection by file has none to leak.
    way: Way
    state: ConnectionState
    created_by_member_id: str
    created_at: datetime
    #: `SYN-R07`: the time of the last *successful* sync, which no run has reached yet.
    last_successful_sync_at: datetime | None = None
    #: `SYN-R07`, `SPD-R05`: the time of the last attempt and what it came to.
    last_attempt_at: datetime | None = None
    last_attempt_outcome: AttemptOutcome | None = None

    @property
    def is_live(self) -> bool:
        """Whether this connection still counts against `SYN-R06`: a removed one does not."""
        return self.state is not ConnectionState.DISCONNECTED

    @property
    def reads_by_sync(self) -> bool:
        """`SYN-R58`: whether this connection holds a credential and is read on a schedule."""
        return self.way is Way.SYNC


def require_room_for_another(held: int, *, service: Service) -> None:
    """`SYN-R06`: a household holds at most its service's number of that service's connections.

    The number is the service's own (`SYN-R53`), so the room one service's connections fill is not
    the room of another's, and the refusal names the service and its number so a screen can say
    which one is full and make room in it. The refusal happens before anything is read from the bank
    or written down, which is what makes "nothing is stored" a fact of the code's shape rather than
    a promise a test takes on trust.
    """
    if held >= limit_for(service):
        raise TooManyConnections(service, limit_for(service))


def check_name(name: str, *, max_length: int = NAME_MAX_LENGTH) -> str:
    """`SYN-R07`: a connection has a name, and it is neither blank nor longer than a name may be."""
    trimmed = name.strip()
    if not trimmed:
        raise ValidationFailed("A connection needs a name.")
    if len(trimmed) > max_length:
        raise ValidationFailed(f"A connection's name is at most {max_length} characters.")
    return trimmed


def new_connection(
    *,
    id: str,
    household_id: str,
    name: str,
    service: Service,
    way: Way,
    created_by_member_id: str,
    now: datetime,
    state: ConnectionState = ConnectionState.ACTIVE,
    last_attempt_outcome: AttemptOutcome | None = None,
    last_attempt_at: datetime | None = None,
) -> Connection:
    """`SYN-R07`, `SYN-R08`, `SYN-R53`, `SYN-R58`: a connection as the act that makes one makes it.

    The state and the attempt facts arrive together, because a claim validates the new connection
    with one call (`SYN-R08`) and what that call came to is the state it is stored in
    (`SYN-R32`, `SYN-R33`): a valid token and a working bank leave it `ACTIVE`, and a bank that
    answers `402` or `403` leaves it in the state the Owner has to act on. The service and the way
    arrive with it and have no default: each is a fact of the connection rather than a choice, and a
    builder that filled either in for its caller could give a PayPal claim a SimpleFIN connection,
    or a credential to one that reads files.
    """
    return Connection(
        id=id,
        household_id=household_id,
        name=check_name(name),
        service=service,
        way=way,
        state=state,
        created_by_member_id=created_by_member_id,
        created_at=now,
        last_attempt_at=last_attempt_at,
        last_attempt_outcome=last_attempt_outcome,
    )
