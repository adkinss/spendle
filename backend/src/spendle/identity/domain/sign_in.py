"""Sign-in failures and the lockout they lead to: `IDN-R35`.

A failed sign-in is kept with two facts and the instant it happened: the login name that was typed,
which need not belong to anybody, and the client address it came from. Five of them for one name
inside `FAILURE_WINDOW` lock that name, five from one address lock that address, and a locked
attempt is refused with the one generic message of `IDN-R34`.

The lock needs no second write and no stored state: the window *is* the lock. Once the fifth
failure is fifteen minutes old it has left the window, so the lock clears on its own, which is what
`IDN-R35` promises. A locked attempt is deliberately not recorded as another failure: doing that
would move the window forward with every attempt, and the lock would never clear.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

#: `IDN-R35`: how many failures, and the span they are counted inside.
MAX_FAILURES = 5
FAILURE_WINDOW = timedelta(minutes=15)


@dataclass(frozen=True)
class SignInAttempt:
    """One failed sign-in: what was typed, where from, and when (`IDN-R35`)."""

    id: str
    login_key: str
    client_address: str
    at: datetime


def new_attempt(*, id: str, login_key: str, client_address: str, now: datetime) -> SignInAttempt:
    """A failure as the refusal happens, ready to be counted against the next attempt."""
    return SignInAttempt(id=id, login_key=login_key, client_address=client_address, at=now)


def recent_failures(attempts: Sequence[SignInAttempt], *, now: datetime) -> list[SignInAttempt]:
    """The failures still inside the window, which are the only ones that count.

    A failure exactly `FAILURE_WINDOW` old has left it, so the fifth failure stops locking a name
    fifteen minutes after it happened, to the second.
    """
    return [attempt for attempt in attempts if now - attempt.at < FAILURE_WINDOW]


def locks_the_login_name(
    attempts: Sequence[SignInAttempt], *, login_key: str, now: datetime
) -> bool:
    """`IDN-R35`: five failures for this login name, inside the window."""
    return _failures(attempts, now=now, login_key=login_key) >= MAX_FAILURES


def locks_the_address(
    attempts: Sequence[SignInAttempt], *, client_address: str, now: datetime
) -> bool:
    """`IDN-R35`: five failures from this client address, whatever the names."""
    return _failures(attempts, now=now, client_address=client_address) >= MAX_FAILURES


def is_locked(
    attempts: Sequence[SignInAttempt], *, login_key: str, client_address: str, now: datetime
) -> bool:
    """`IDN-R35`: either counter is at five, and a locked attempt is refused."""
    return locks_the_login_name(attempts, login_key=login_key, now=now) or locks_the_address(
        attempts, client_address=client_address, now=now
    )


def _failures(
    attempts: Sequence[SignInAttempt],
    *,
    now: datetime,
    login_key: str | None = None,
    client_address: str | None = None,
) -> int:
    """How many recent failures are of one login name, or from one address, or both."""
    return sum(
        1
        for attempt in recent_failures(attempts, now=now)
        if (login_key is None or attempt.login_key == login_key)
        and (client_address is None or attempt.client_address == client_address)
    )
