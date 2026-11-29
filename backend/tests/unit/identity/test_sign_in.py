"""The lockout rule of `IDN-R35`, over hand-made attempts: slice 1.4.

`IDN-R35` is the one rule in this slice that is arithmetic rather than a lookup: five failures for
one login name within fifteen minutes lock that name, five failures from one client address lock
that address, and each lock clears on its own fifteen minutes after the fifth failure. Nothing here
touches a database or a clock: `is_locked` is handed the failures a request's own name and address
are part of, which is what the repository returns, and the rule about those two dimensions is
decided here.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from spendle.identity.domain.sign_in import (
    FAILURE_WINDOW,
    SignInAttempt,
    is_locked,
    locks_the_address,
    locks_the_login_name,
    new_attempt,
    recent_failures,
)

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
ADDRESS = "203.0.113.7"
ANOTHER_ADDRESS = "198.51.100.9"
SAM = "sam"


def failures(
    count: int,
    *,
    login_key: str = SAM,
    address: str = ADDRESS,
    minutes_ago: int = 0,
) -> list[SignInAttempt]:
    """`count` failures for one login name from one address, all at the same instant."""
    return [
        new_attempt(
            id=f"attempt-{login_key}-{address}-{minutes_ago}-{index}",
            login_key=login_key,
            client_address=address,
            now=NOW - timedelta(minutes=minutes_ago),
        )
        for index in range(count)
    ]


def locked(attempts: Sequence[SignInAttempt], *, now: datetime = NOW) -> bool:
    """Whether this request's own login name or address is locked by `attempts`."""
    return is_locked(attempts, login_key=SAM, client_address=ADDRESS, now=now)


def test_IDN_R35_a_new_attempt_records_the_name_the_address_and_the_instant() -> None:
    """The three facts a failure is counted by: what was typed, and where from."""
    attempt = new_attempt(id="one", login_key=SAM, client_address=ADDRESS, now=NOW)

    assert (attempt.login_key, attempt.client_address, attempt.at) == (SAM, ADDRESS, NOW)


def test_IDN_R35_four_failures_do_not_lock_a_login_name() -> None:
    """`IDN-R35`: it takes five, not four."""
    assert not locked(failures(4))


def test_IDN_R35_five_failures_within_fifteen_minutes_lock_the_login_name() -> None:
    """`IDN-R35`: the fifth failure for one name inside the window is a lockout."""
    assert locks_the_login_name(failures(5), login_key=SAM, now=NOW)
    assert locked(failures(5))


def test_IDN_R35_a_failure_older_than_fifteen_minutes_does_not_count() -> None:
    """`IDN-R35`: the window is fifteen minutes, so a failure before it is not one of the five."""
    held = [*failures(4), *failures(1, minutes_ago=16)]

    assert not locked(held)


def test_IDN_R35_five_failures_from_one_address_lock_it_across_five_names() -> None:
    """`IDN-R35`: the address is counted on its own, so five names from it are one lockout."""
    held = [
        new_attempt(
            id=f"attempt-{index}",
            login_key=f"nobody{index}",
            client_address=ADDRESS,
            now=NOW,
        )
        for index in range(5)
    ]

    assert locks_the_address(held, client_address=ADDRESS, now=NOW)
    assert not locks_the_login_name(held, login_key="nobody0", now=NOW)
    assert locked(held)


def test_IDN_R35_the_lock_clears_fifteen_minutes_after_the_fifth_failure() -> None:
    """`IDN-R35`: the lock clears on its own, and the fifth failure ages out of the window."""
    held = failures(5)

    assert locked(held, now=NOW + FAILURE_WINDOW - timedelta(seconds=1))
    assert not locked(held, now=NOW + FAILURE_WINDOW)


def test_IDN_R35_failures_of_another_name_and_another_address_lock_neither() -> None:
    """`IDN-R35`: the two counters are only ever the ones this request is part of."""
    held = failures(5, login_key="rowena", address=ANOTHER_ADDRESS)

    assert not locked(held)
    assert not locks_the_address(held, client_address=ADDRESS, now=NOW)


def test_only_the_failures_inside_the_window_come_back_as_recent() -> None:
    """The window is applied before anything is counted, which is what the repository queries."""
    held = [*failures(3), *failures(2, minutes_ago=20)]

    recent = recent_failures(held, now=NOW)

    assert len(recent) == 3
    assert all(attempt.at == NOW for attempt in recent)


def test_the_failure_boundary_is_the_first_moment_inside_the_window() -> None:
    """A failure exactly fifteen minutes old has left the window, and one a second newer has not."""
    on_the_edge = [*failures(4), *failures(1, minutes_ago=15)]

    assert not locked(on_the_edge)
    assert len(recent_failures(on_the_edge, now=NOW)) == 4
