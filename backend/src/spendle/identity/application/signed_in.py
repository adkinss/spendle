"""What signing somebody in produces, whichever route did it: `IDN-R02`, `IDN-R23`, `IDN-R34`.

Setup, sign-in and accepting an invitation all end the same way: the member is signed in, and the
browser is handed a session. They answer with this one record, the routes that answer with it read
the same facts out of it, and they make the session with this one function, so no path can write a
token that is stored unhashed (`IDN-R38`) or forget the per-session token of `IDN-R41`.

`session_token` and `csrf_token` exist here and in no stored row: the session keeps a hash of each.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from spendle.identity.application.ports import Repositories
from spendle.identity.domain.households import Household
from spendle.identity.domain.members import Member
from spendle.identity.domain.sessions import Session, new_session
from spendle.identity.domain.tokens import new_token, token_hash
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id


@dataclass(frozen=True)
class SignedIn:
    """The household, the member, the session, and the two tokens the browser is handed."""

    household: Household
    member: Member
    session: Session
    session_token: str
    csrf_token: str


async def start_session(
    repositories: Repositories,
    *,
    clock: Clock,
    secret: bytes,
    household: Household,
    member: Member,
    now: datetime,
    kind: str,
    details: Mapping[str, object],
) -> SignedIn:
    """`IDN-R38`, `IDN-R41`, `IDN-R51`: a fresh session for a member, and the record of the act.

    The session and the audit record of the act that made it are written together, inside the
    transaction the caller is already in, so no signed-in browser exists without the trail saying
    how it came to be.
    """
    session_token = new_token()
    csrf_token = new_token()
    session = new_session(
        id=new_id(clock),
        household_id=household.id,
        member_id=member.id,
        token_hash=token_hash(session_token, key=secret),
        csrf_hash=token_hash(csrf_token, key=secret),
        now=now,
    )
    await repositories.sessions.add(session)
    await repositories.audit.record(
        id=new_id(clock),
        household_id=household.id,
        acting_member_id=member.id,
        kind=kind,
        at=now,
        details=details,
    )
    return SignedIn(
        household=household,
        member=member,
        session=session,
        session_token=session_token,
        csrf_token=csrf_token,
    )
