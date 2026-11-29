"""The fixed clock (PLAN.md section 4, the third named fake): the seam that pins "now".

The application reads the current instant from a clock object rather than the system time, so a
forecast horizon, a sync window or a month boundary can be tested exactly (`FCT-R03`, `SPD-R05`).
This is the object the tests hand it.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo


class FixedClock:
    """A clock that stands still until it is moved."""

    def __init__(self, now: datetime) -> None:
        if now.tzinfo is None:
            raise ValueError("the fixed clock must be given an instant with a zone")
        self._now = now.astimezone(UTC)

    @classmethod
    def at(
        cls,
        year: int,
        month: int,
        day: int,
        hour: int = 12,
        minute: int = 0,
        second: int = 0,
        *,
        time_zone: str = "UTC",
    ) -> FixedClock:
        """An instant written in a named zone, kept in UTC, which is how it is stored."""
        return cls(datetime(year, month, day, hour, minute, second, tzinfo=ZoneInfo(time_zone)))

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        self._now += delta

    def set(self, now: datetime) -> None:
        if now.tzinfo is None:
            raise ValueError("the fixed clock must be given an instant with a zone")
        self._now = now.astimezone(UTC)
