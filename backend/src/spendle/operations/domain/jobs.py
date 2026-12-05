"""The worker's jobs: `OPS-R12` to `OPS-R16`, as rules about names and instants.

`OPS-R12` names four jobs a worker runs, and this module is the part of that which needs no
database: which jobs there are, when one is owed, the key two workers take the same job's lock
with, and the words a failure is recorded with. What a pass *does* with all four is
`spendle.operations.application.jobs`.

**When a job is owed** (`OPS-R14`). The household sets an hour and lives in a zone (`OPS-R16`,
`OPS-R32`), so "today's run" is that hour on the household's own day — `today_at`, the same boundary
`SYN-R21` and `INS-R09` resolve their days with, which is why one morning cannot be two. A job is
owed when that instant has come and the record of its last run is older than it. Two things follow,
and both are the requirement's: a job whose hour passed while the instance was stopped is owed,
because its record is older than today's hour; and it is owed *once*, because the run that catches
it up is itself at or after the hour, so every later pass finds the day done. Nothing here counts
the days an instance was down — the hour measured against is today's — which is what stops a
catch-up turning into a replay of the days nobody was watching.

**The lock's key** (`OPS-R13`). Two workers have to arrive at the same number for the same job, or
they would take two locks and run one household's job twice. So the key is derived from the job's
own name rather than kept in a table two releases could let drift, the name is hashed with a prefix
of this application's own so no other advisory lock can collide with it, and the first eight bytes
of the digest are read as the signed 64-bit integer PostgreSQL's advisory locks take.

**A failure's words** (`OPS-R15`). A refusal of ours is a sentence already; a failure nobody
expected has nothing but its type to name it. Both are recorded, and neither is guessed at.

Nothing here reads a clock or a row: every function is handed the instants and the record it is
about, which is what makes `FCT-R03`'s seam the only source of "now" in the application.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from spendle.shared.domain.timezone import Zone, today_at

#: `OPS-R14`: how long after the next start a run it missed has to happen. The rule itself needs no
#: window — a job whose hour has passed is owed until it has run — but the worker's own interval is
#: measured against this one, and `tests/unit/test_jobs.py` is where the two are held together.
THE_CATCH_UP_WINDOW = timedelta(minutes=15)
#: What a lock's key is derived with, so that no other feature's advisory lock can be a job's.
LOCK_PREFIX = "spendle:job:"
#: How much of the digest becomes the key: PostgreSQL's advisory locks take a 64-bit integer.
KEY_BYTES = 8


class JobName(StrEnum):
    """`OPS-R12`: the four jobs a worker runs, named as `OPS-R15`'s record names them.

    All four are here although this slice's schedule holds two of them, because the *record* is what
    holds the list: the names arrive with the migration that allows them, and the backup and the
    retention pass arrive with their own work in slice 9.4.
    """

    SYNC = "SYNC"
    INSIGHTS = "INSIGHTS"
    BACKUP = "BACKUP"
    RETENTION = "RETENTION"


class NotRun(StrEnum):
    """Why a job was not run (`OPS-R13`, `OPS-R14`)."""

    #: `OPS-R14`: today's hour has not come yet.
    BEFORE_THE_HOUR = "BEFORE_THE_HOUR"
    #: `OPS-R14`: the job has run at or since today's hour, so the day is done.
    ALREADY_RUN_TODAY = "ALREADY_RUN_TODAY"
    #: `OPS-R13`: another worker is running this job, so this attempt does nothing rather than wait.
    ALREADY_RUNNING = "ALREADY_RUNNING"


@dataclass(frozen=True)
class JobRun:
    """`OPS-R15`: one run of one job as the record holds it: what, when, and how it went."""

    job: JobName
    started_at: datetime
    finished_at: datetime
    #: The words it failed with, or nothing at all for a run that finished (`OPS-R15`).
    failure: str | None = None


@dataclass(frozen=True)
class JobOutcome:
    """`OPS-R12` to `OPS-R15`: what one pass of the worker came to for one job.

    A run, or the reason there was none — which is the shape `SynchroniseConnection`'s own pass
    answers with (`sync.domain.schedule.DailyRun`), one level up: a job that was passed over is a
    fact worth reading, and the reason says which of the rules stopped it.
    """

    job: JobName
    #: The run it made, where it made one.
    run: JobRun | None = None
    #: Why it did not run, where it did not (`OPS-R13`, `OPS-R14`).
    skipped: NotRun | None = None


@dataclass(frozen=True)
class TheHouseholdsHours:
    """`OPS-R16`: the household's zone, and the hour each of the four jobs is timed by.

    `OPS-R32` names two hours rather than four, so where the two are mapped onto the jobs is a rule
    and it is here: the sync and the insights run at the household's **sync hour** — the engine is
    about the data a sync stores, so a run at the hour the data arrives is a run over the day it
    belongs to — and the backup and the retention pass are timed by the **backup hour**, which is
    the backup's own (`PLAN.md` section 7, slice 7.4g3's decision).
    """

    zone: Zone
    sync_hour: int
    backup_hour: int

    def hour_of(self, job: JobName) -> int:
        """`OPS-R16`: the hour this job's time is computed from, in this household's zone.

        Every name in `JobName` is asked by `tests/unit/test_jobs.py`, so a job added without a
        decision about which hour times it fails a test rather than quietly running at the backup's.
        """
        return self.sync_hour if job in TIMED_BY_THE_SYNC_HOUR else self.backup_hour


#: `OPS-R32`, `OPS-R16`: the two jobs of the four that run at the household's sync hour.
TIMED_BY_THE_SYNC_HOUR = (JobName.SYNC, JobName.INSIGHTS)


def the_reason_it_is_not_owed(
    now: datetime, *, zone: Zone, hour: int, last_run_at: datetime | None
) -> NotRun | None:
    """`OPS-R14`, `OPS-R16`: why today's run of this job is not owed, or nothing when it is.

    The same two reasons `INS-R09`'s own day has — the hour has not come, or the record has reached
    it — asked of a different record: that one is the engine's runs, and this is the job's own. It
    is stated here rather than shared with either area, for the two reasons the machinery may not
    reach into another area's domain (`PLAN.md` section 3): the record is not the same record — a
    job's run is an invocation the worker made, whatever the job then decided to do about it.

    `last_run_at` is the *last* run, not the last successful one, and that is deliberate: a job that
    failed today has been run today, and `OPS-R15` asks for the failure to be recorded rather than
    retried forever. Tomorrow's hour asks again.
    """
    todays_hour = today_at(now, hour=hour, zone=zone)
    if now < todays_hour:
        return NotRun.BEFORE_THE_HOUR
    if last_run_at is not None and last_run_at >= todays_hour:
        return NotRun.ALREADY_RUN_TODAY
    return None


def advisory_key_for(job: JobName) -> int:
    """`OPS-R13`: the key every worker takes this job's lock with, derived from its name.

    A function of the name alone, so a worker in another process arrives at the same number without
    anything being passed between them, and so that no copy of a key list has to be kept in step. A
    signed 64-bit integer, because that is what `pg_try_advisory_lock` takes.
    """
    digest = hashlib.sha256(f"{LOCK_PREFIX}{job.value}".encode()).digest()
    return int.from_bytes(digest[:KEY_BYTES], "big", signed=True)


def the_words_of_a_failure(failure: BaseException) -> str:
    """`OPS-R15`: a failure as the record keeps it — the kind, and what it said.

    A refusal of this application carries a sentence an operator can act on, and an unexpected
    failure carries a message that means nothing without the kind that raised it
    (`KeyError: 'household_id'`), so both are written down. `exc_info` puts the traceback in the
    worker's log beside it, which is where a stack belongs (`OPS-R37`); the row is one line.
    """
    return f"{type(failure).__name__}: {failure}"
