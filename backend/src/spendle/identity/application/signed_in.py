"""What signing somebody in produces, whichever route did it: `IDN-R02`, `IDN-R34`.

Setup and sign-in both end the same way — the member is signed in, and the browser is handed a
session — so both answer with this one record, and the routes that answer with it read the same
facts out of it. `session_token` and `csrf_token` exist here and in no stored row: the session keeps
a hash of each (`IDN-R38`, `IDN-R41`).
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.identity.domain.households import Household
from spendle.identity.domain.members import Member
from spendle.identity.domain.sessions import Session


@dataclass(frozen=True)
class SignedIn:
    """The household, the member, the session, and the two tokens the browser is handed."""

    household: Household
    member: Member
    session: Session
    session_token: str
    csrf_token: str
