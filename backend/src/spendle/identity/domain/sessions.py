"""Sessions, their lifetimes, and the token a use must carry: `IDN-R38` to `IDN-R41`.

A session lives 14 days without use and 30 days in total, whichever comes first, so it ends at
whichever of those instants arrives first. Every use goes through `touch`, which moves the last-seen
time and leaves the total lifetime exactly where it was.

A request that changes data must also carry the session's own token (`IDN-R41`), which
`require_the_session_token` checks. Only a hash of that token was stored when the session was made,
so the check hashes what arrived and compares the two: the token itself is nowhere in the database,
and a request that cannot repeat what the sign-in handed out is refused.
"""

from __future__ import annotations

import hmac
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from spendle.identity.domain.errors import CrossSiteRefused, SessionExpired
from spendle.identity.domain.tokens import token_hash

IDLE_LIMIT = timedelta(days=14)
ABSOLUTE_LIMIT = timedelta(days=30)


@dataclass(frozen=True)
class Session:
    """A signed-in browser: `IDN-R38`."""

    id: str
    household_id: str
    member_id: str
    token_hash: str
    csrf_hash: str
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime


def new_session(
    *,
    id: str,
    household_id: str,
    member_id: str,
    token_hash: str,
    csrf_hash: str,
    now: datetime,
) -> Session:
    """A session as signing in creates it: seen once, good for `ABSOLUTE_LIMIT` at the outside."""
    return Session(
        id=id,
        household_id=household_id,
        member_id=member_id,
        token_hash=token_hash,
        csrf_hash=csrf_hash,
        created_at=now,
        last_seen_at=now,
        expires_at=now + ABSOLUTE_LIMIT,
    )


def has_ended(session: Session, now: datetime) -> bool:
    """`IDN-R40`: ended by idleness or by age, whichever comes first."""
    return now >= session.last_seen_at + IDLE_LIMIT or now >= session.expires_at


def require_live(session: Session, now: datetime) -> None:
    """Refuse a session that has ended (`IDN-R40`)."""
    if has_ended(session, now):
        raise SessionExpired()


def touch(session: Session, now: datetime) -> Session:
    """What a use does: record it, without extending the session's total lifetime (`IDN-R40`)."""
    require_live(session, now)
    return replace(session, last_seen_at=now)


def require_the_session_token(session: Session, *, csrf_token: str | None, key: bytes) -> None:
    """`IDN-R41`: refuse a request that changes data without this session's own token.

    What the sign-in handed the browser is a token; what the row kept is a hash of it (`IDN-R38`).
    So the check hashes what the header carried, with the same secret, and compares the two without
    regard to how long either takes. A request from a page on another origin cannot put the value in
    the header at all, which is the property the requirement is after.
    """
    arrival = token_hash(csrf_token or "", key=key)
    if not hmac.compare_digest(arrival, session.csrf_hash):
        raise CrossSiteRefused()
