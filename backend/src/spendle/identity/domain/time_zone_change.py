"""`OPS-R33`: what a change of the household's display time zone will move.

`SPD-R06` makes every boundary the household's own midnight, so the zone is not a display
preference: changing it moves the month a late-night transaction belongs to, the instant a job runs
at, and the days-remaining figures a forecast is built from. `OPS-R33` asks the change to be **shown
first**, with those three, and confirmed separately — this module is the "shown first" half: a pure
function of the two zones, the two hours and the instant the question is asked at, and nothing else.

Nothing here writes anything, and nothing here re-describes an instant: the rows are worked out
through the very functions `shared.domain.timezone` already owns — `today_at`, `month_bounds` and
`days_remaining` — so the dialog an Owner reads is the arithmetic the rest of the application runs
on rather than a second version of it that agrees today (`SPD-R36`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from spendle.shared.domain.timezone import (
    YearMonth,
    as_moment,
    days_remaining,
    month_bounds,
    to_local,
    today_at,
)


@dataclass(frozen=True)
class WhatMoves:
    """`OPS-R33`: one thing the change moves, as it is now and as it would be."""

    label: str
    now: str
    then: str


@dataclass(frozen=True)
class _At:
    """A clock answering one instant, so this module reuses `days_remaining` rather than a copy."""

    instant: datetime

    def now(self) -> datetime:
        """The instant the question was asked at."""
        return self.instant


def what_moves(
    *,
    from_zone: str,
    to_zone: str,
    sync_hour: int,
    backup_hour: int,
    at: datetime,
) -> tuple[WhatMoves, ...]:
    """`OPS-R33`: month boundaries, the two job times and the days remaining, old beside new.

    The month and the day are read where the household is, which is why they can move at all: an
    instant just after midnight belongs to the new month in one zone and the old one in the other.
    """
    month = YearMonth.from_date(to_local(at, from_zone).date())
    # One instant, read where each zone is: the month's first moment is the household's own
    # midnight, and the change is that the *same* moment falls a day earlier or later once the zone
    # moves (`SPD-R06`). The approved dialog draws it as a transaction just after a boundary.
    boundary = month_bounds(month, from_zone)[0]
    return (
        WhatMoves(
            label="A payment just after midnight lands in a different month",
            now=as_moment(boundary, from_zone),
            then=as_moment(boundary, to_zone),
        ),
        WhatMoves(
            label="The daily sync hour, in the household's own zone",
            now=_a_job_hour(at, hour=sync_hour, zone=from_zone),
            then=_a_job_hour(at, hour=sync_hour, zone=to_zone),
        ),
        WhatMoves(
            label="The backup hour, in the household's own zone",
            now=_a_job_hour(at, hour=backup_hour, zone=from_zone),
            then=_a_job_hour(at, hour=backup_hour, zone=to_zone),
        ),
        WhatMoves(
            label="Days left in the month",
            now=_days_remaining(month, at, zone=from_zone),
            then=_days_remaining(month, at, zone=to_zone),
        ),
    )


def _a_job_hour(at: datetime, *, hour: int, zone: str) -> str:
    """One job's hour today in `zone`, as the household reads it and as UTC holds it.

    Both halves are the point: the *hour* is the household's own, so it stays 06:00 while the zone
    moves, and the *instant* is what the scheduler stores, so it moves with the offset.
    """
    instant = today_at(at, hour=hour, zone=zone)
    local = to_local(instant, zone)
    utc = instant.astimezone(UTC)
    return (
        f"{local.hour:02d}:{local.minute:02d} {local.tzname()} "
        f"· {utc.hour:02d}:{utc.minute:02d} UTC"
    )


def _days_remaining(month: YearMonth, at: datetime, *, zone: str) -> str:
    """`FCT-R02`: how many days of `month` are still to come where `zone` is (`OPS-R33`)."""
    days = days_remaining(month, _At(at), zone)
    return f"{days} day" if days == 1 else f"{days} days"
