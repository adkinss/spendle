"""Sessions and their two lifetimes: `IDN-R38` and `IDN-R40` (`PLAN.md` slice 1.1).

A session ends after 14 days without use and after 30 days in total, whichever comes first. Both
limits are measured from pinned instants, at the edge where each turns over, and using a session
moves the last-seen time without ever moving the total lifetime.
"""

from __future__ import annotations

from dataclasses import fields
from datetime import timedelta

import pytest

from spendle.identity.domain.errors import SessionExpired
from spendle.identity.domain.sessions import (
    ABSOLUTE_LIMIT,
    IDLE_LIMIT,
    Session,
    new_session,
    require_live,
    touch,
)
from tests.support.fixed_clock import FixedClock

HOUSEHOLD_ID = "household-1"
MEMBER_ID = "member-sam"
TOKEN_HASH = "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90"
CSRF_HASH = "0f1e2d3c4b5a69788796a5b4c3d2e1f00f1e2d3c4b5a69788796a5b4c3d2e1f0"

CLOCK = FixedClock.at(2026, 11, 15, 12)
MICROSECOND = timedelta(microseconds=1)


def a_session() -> Session:
    """A session as signing in creates it, at a pinned instant."""
    return new_session(
        id="session-1",
        household_id=HOUSEHOLD_ID,
        member_id=MEMBER_ID,
        token_hash=TOKEN_HASH,
        csrf_hash=CSRF_HASH,
        now=CLOCK.now(),
    )


def test_IDN_R38_a_session_holds_the_facts_the_spec_names() -> None:
    """`IDN-R38`: a session holds a member, two hashes and the times that decide its life."""
    session = a_session()
    assert {field.name for field in fields(Session)} == {
        "id",
        "household_id",
        "member_id",
        "token_hash",
        "csrf_hash",
        "created_at",
        "last_seen_at",
        "expires_at",
    }
    assert session.last_seen_at == CLOCK.now()
    assert session.expires_at == CLOCK.now() + ABSOLUTE_LIMIT
    assert session.token_hash != session.csrf_hash


def test_IDN_R40_a_session_ends_after_fourteen_days_without_use() -> None:
    """`IDN-R40`: unused for 14 days, a session is refused from that instant on."""
    session = a_session()
    require_live(session, CLOCK.now() + IDLE_LIMIT - MICROSECOND)
    with pytest.raises(SessionExpired):
        require_live(session, CLOCK.now() + IDLE_LIMIT)


def test_IDN_R40_a_session_ends_thirty_days_after_it_was_created() -> None:
    """`IDN-R40`: used again and again, a session still ends 30 days after it was created.

    The first version of this test made one use at day 29, which is 29 idle days and refused by the
    idle limit long before the total lifetime matters — a wrong test, not wrong code. Using the
    session every ten days is what "used every day" was meant to stand for.
    """
    kept = a_session()
    for days in (10, 20, 29):
        kept = touch(kept, CLOCK.now() + timedelta(days=days))
    require_live(kept, CLOCK.now() + ABSOLUTE_LIMIT - MICROSECOND)
    with pytest.raises(SessionExpired):
        require_live(kept, CLOCK.now() + ABSOLUTE_LIMIT)


def test_IDN_R40_using_a_session_moves_last_seen_and_never_the_expiry() -> None:
    """`IDN-R40`: each use refreshes the last-seen time and leaves the total lifetime alone."""
    session = a_session()
    used_at = CLOCK.now() + timedelta(days=3)
    used = touch(session, used_at)
    assert used.last_seen_at == used_at
    assert used.expires_at == session.expires_at
    assert session.last_seen_at == CLOCK.now()


def test_IDN_R40_a_session_that_has_ended_cannot_be_used() -> None:
    """An ended session is refused when it is used, not renewed."""
    session = a_session()
    with pytest.raises(SessionExpired):
        touch(session, CLOCK.now() + IDLE_LIMIT)
