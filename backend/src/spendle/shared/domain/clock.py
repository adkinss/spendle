"""The clock: the one place the application asks for the current time.

`SPD-R05` and `FCT-R03`. Every other module reads a `Clock`, so a test can pin the instant, and
`tests/unit/test_time.py` fails the build if any other module reads the system time.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class Clock(Protocol):
    """What the application needs from a clock: the current instant, in UTC."""

    def now(self) -> datetime:
        """The current instant, always with a zone, always in UTC."""
        ...


class SystemClock:
    """The real clock. The only code in the application that reads the system time."""

    def now(self) -> datetime:
        return datetime.now(UTC)
