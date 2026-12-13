"""When the day's sync happens, and how often one may be started: `SYN-R21`, `SYN-R22`, `SYN-R46`.

Two rules, and both are about *when*. A sync runs once a day for each active connection at the
household's sync hour — a rule about the household's own clock, so 06:00 is six in the morning
where the household is, on the household's own day (`SPD-R06`) — and no connection is asked twice
inside an hour, which is the protocol's own limit that `docs/research/discovery.md` records as "at
least an hour between requests" and `SYN-R22` turns into the household's rule. `SYN-R46` decides
where both live: the hour, the daily schedule and the limit are the server's, so a screen may draw
them and may not enforce them.

Nothing here reads a clock of its own. Every function is handed the instant it is about, which is
what makes `FCT-R03`'s seam the only source of "now" in the application.

`NotRun` is why a connection's run did not happen, and the day's job answers with it rather than
throwing refusals away: a pass that started nothing is a fact worth reading, and the two reasons
this module owns — before the hour, and already synced today — are how "once a day" survives a
worker that restarts in the middle of the morning.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from spendle.shared.domain.timezone import today_at
from spendle.sync.domain.errors import SyncTooSoon
from spendle.sync.domain.runs import SyncRun

#: `SYN-R22`: at least an hour between one connection's requests, which is the protocol's own limit.
MANUAL_LIMIT = timedelta(hours=1)


class NotRun(StrEnum):
    """Why a connection's sync did not happen (`SYN-R21`, `R22`, `R26`, `R27`, `R54`).

    Seven words, and each is the rule that stopped it: today's hour has not come, or the connection
    was already synced since it; the state waits for the Owner; the connection is gone; the hour
    between requests has not passed; the previous sync is still running; or the connection reads
    files and is read by an import instead (`SYN-R58`). A word rather than a sentence, because a
    caller branches on it and a screen never shows it — what an Owner reads about a connection is
    its state's own meaning (`SYN-R30`).
    """

    BEFORE_THE_HOUR = "BEFORE_THE_HOUR"
    ALREADY_SYNCED_TODAY = "ALREADY_SYNCED_TODAY"
    WAITS_FOR_THE_OWNER = "WAITS_FOR_THE_OWNER"
    GONE = "GONE"
    TOO_SOON = "TOO_SOON"
    ALREADY_RUNNING = "ALREADY_RUNNING"
    #: `SYN-R54`, `SYN-R58`: a connection that reads files is never owed a run, whatever the hour.
    READS_FILES = "READS_FILES"


@dataclass(frozen=True)
class PassedOver:
    """One connection a pass of the day's work did not sync, and the rule that stopped it."""

    connection_id: str
    reason: NotRun


@dataclass(frozen=True)
class DailyRun:
    """What one pass of the day's work came to (`SYN-R21`, `SYN-R28`).

    Two lists rather than one status. A run is a row a screen reads (`SYN-R47`), and a connection
    that was passed over has no row and a reason instead; between them they account for every
    connection the pass reached, which is what makes "the household's other work went on"
    (`SYN-R28`) a fact about the answer rather than about a line in a log.
    """

    runs: tuple[SyncRun, ...] = ()
    passed_over: tuple[PassedOver, ...] = ()


def next_sync_allowed_at(last_run_at: datetime, *, limit: timedelta = MANUAL_LIMIT) -> datetime:
    """`SYN-R22`: when a connection's next sync is allowed, given when its last run began."""
    return last_run_at + limit


def require_an_hour_has_passed(now: datetime, *, last_run_at: datetime | None, zone: str) -> None:
    """`SYN-R22`, `SYN-R46`: refuse a sync inside the hour, naming when the next one is allowed.

    The hour is measured from the last *run* — the row of `SYN-R47`, which a sync writes and
    nothing else does — rather than from the connection's last attempt, because a validation call
    (`SYN-R08`) is an attempt and not a sync: a connection has been called once to prove its
    credential works, and refusing to sync it for an hour after that would be a limit the spec does
    not have. The moment measured from is the run's *start*, and the hour holds for a run a hand
    started and for one the day's job started, because `SYN-R22`'s rate is per connection. The zone
    is the household's, and it is used for one thing: the sentence names both moments as the
    Owner's own clock shows them.
    """
    if last_run_at is None:
        return
    next_allowed = next_sync_allowed_at(last_run_at)
    if now < next_allowed:
        raise SyncTooSoon(last_run_at=last_run_at, next_allowed_at=next_allowed, zone=zone)


def todays_sync_hour(now: datetime, *, zone: str, sync_hour: int) -> datetime:
    """`SYN-R21`, `SPD-R06`: the instant today's sync is due at, as the household reads the day.

    The arithmetic is `spendle.shared.domain.timezone.today_at`'s, both halves of it, because the
    insights run's own day turns at the household's own hour as well (`INS-R09`, `OPS-R16`) and one
    boundary with two statements is how two schedules come to disagree about a morning.
    """
    return today_at(now, hour=sync_hour, zone=zone)


def why_not_owed(
    now: datetime,
    *,
    zone: str,
    sync_hour: int,
    last_attempt_at: datetime | None,
) -> NotRun | None:
    """`SYN-R21`: why today's run is not owed, or nothing at all when it is.

    The connection's own last attempt is what settles the day, rather than a note that a day was
    dealt with: a worker that restarts, or a pass that runs every few minutes, reads the same fact
    from the same row and starts nothing twice.
    """
    hour = todays_sync_hour(now, zone=zone, sync_hour=sync_hour)
    if now < hour:
        return NotRun.BEFORE_THE_HOUR
    if last_attempt_at is not None and last_attempt_at >= hour:
        return NotRun.ALREADY_SYNCED_TODAY
    return None
