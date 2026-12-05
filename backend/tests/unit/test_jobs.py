"""The worker's jobs as rules: `OPS-R12` to `OPS-R16` (slice 9.3).

Four rules live in `spendle.operations.domain.jobs`, and each is a function of names and instants
rather than of a database:

- **When a job is owed** (`the_reason_it_is_not_owed`, `OPS-R14`): the household's hour, resolved in
  the household's own zone (`OPS-R16`, `SPD-R06`), read against the record of the job's last run. A
  job whose hour passed while the instance was stopped is owed — once — and a job that has run since
  the hour is not owed again until the next day's. The missed *days* are not replayed, which is what
  makes "not many times to catch up" a fact about the rule rather than about a job's patience.
- **The key a job's lock is taken with** (`advisory_key_for`, `OPS-R13`): two workers compute the
  same number from the same name, or they would take two different locks and run the job twice. The
  four keys are pinned below for exactly that reason, and a worker computing a different one would
  fail this file rather than quietly double-run a household's jobs.
- **The words a failure is recorded with** (`the_words_of_a_failure`, `OPS-R15`): what failure it
  was and what it said, because a record a reader cannot act on is not a record. An unexpected
  failure's type is the only thing that names it, so it is kept.
- **The window a missed run is given** (`THE_CATCH_UP_WINDOW`, `OPS-R14`), held here against the
  interval the worker really passes at: a pass that came less often than the window gives would make
  every catch-up late, however correct the rule was.

Nothing here touches a database. What a pass does with these rules — the schedule, the lock and the
record — is `tests/integration/operations/test_the_days_jobs.py`, over the real thing.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from spendle.entrypoints.worker import PASS_SECONDS
from spendle.operations.domain.jobs import (
    THE_CATCH_UP_WINDOW,
    JobName,
    NotRun,
    TheHouseholdsHours,
    advisory_key_for,
    the_reason_it_is_not_owed,
    the_words_of_a_failure,
)
from spendle.shared.domain.errors import CredentialUnreadable

#: The household of these tests: 06:00 is 11:00 UTC in late November, as `SYN-R21`'s own tests say.
NEW_YORK = "America/New_York"
SYNC_HOUR = 6
#: 05:00 where the household is, on the day before the one under test: before its hour.
BEFORE_THE_HOUR = datetime(2026, 11, 27, 10, 0, tzinfo=UTC)
#: 06:00 on 27 November where the household is, and half an hour after it — the hour itself.
THE_HOUR = datetime(2026, 11, 27, 11, 0, tzinfo=UTC)
AFTER_THE_HOUR = datetime(2026, 11, 27, 11, 30, tzinfo=UTC)
#: 09:00 on 28 November where the household is: the day after, four hours after the hour passed.
THE_NEXT_DAY = datetime(2026, 11, 28, 14, 0, tzinfo=UTC)
#: `OPS-R13`: the key every worker computes for each job, which is what makes two of them meet.
THE_KEYS: dict[JobName, int] = {
    JobName.SYNC: 7243949751787095050,
    JobName.INSIGHTS: 8310664757235225651,
    JobName.BACKUP: 448303769090880026,
    JobName.RETENTION: 6811053480203983575,
}


def test_a_job_is_not_owed_before_the_households_hour() -> None:
    """`OPS-R14`, `OPS-R16`: before the hour the day's run has not come, and at it, it has."""
    assert (
        the_reason_it_is_not_owed(BEFORE_THE_HOUR, zone=NEW_YORK, hour=SYNC_HOUR, last_run_at=None)
        is NotRun.BEFORE_THE_HOUR
    )
    assert (
        the_reason_it_is_not_owed(THE_HOUR, zone=NEW_YORK, hour=SYNC_HOUR, last_run_at=None) is None
    )


def test_a_job_that_has_run_since_the_hour_is_not_owed_again() -> None:
    """`OPS-R14`: a pass that comes again the same morning has nothing to do.

    The record settles the day, and a record from *before* the hour does not: what makes today's run
    today's is that it happened at or after the hour the household set.
    """
    reason = the_reason_it_is_not_owed(
        AFTER_THE_HOUR, zone=NEW_YORK, hour=SYNC_HOUR, last_run_at=THE_HOUR
    )

    assert reason is NotRun.ALREADY_RUN_TODAY
    assert (
        the_reason_it_is_not_owed(
            AFTER_THE_HOUR, zone=NEW_YORK, hour=SYNC_HOUR, last_run_at=BEFORE_THE_HOUR
        )
        is None
    )


def test_a_job_missed_while_the_instance_was_stopped_is_owed_once_and_not_once_an_hour() -> None:
    """`OPS-R14`: the hour passed while nothing was running, so the run is owed — once.

    This is the catch-up, and the second half is what stops it being four runs: once the run has
    happened the record is at or after the hour, so every later pass that morning is told the day is
    done. The rule never counts the days it did not run either — the hour it is measured against is
    today's.
    """
    missed = the_reason_it_is_not_owed(
        THE_NEXT_DAY, zone=NEW_YORK, hour=SYNC_HOUR, last_run_at=THE_HOUR
    )
    caught_up = the_reason_it_is_not_owed(
        THE_NEXT_DAY, zone=NEW_YORK, hour=SYNC_HOUR, last_run_at=THE_NEXT_DAY
    )

    assert missed is None, "a run missed by four hours is not owed"
    assert caught_up is NotRun.ALREADY_RUN_TODAY, "the catch-up would run again and again"


def test_the_hour_is_the_households_own_and_not_utcs() -> None:
    """`OPS-R16`, `SPD-R06`: 06:00 is six in the morning where the household is, whatever UTC says.

    In Auckland the household's morning has already begun while UTC is still on the day before, so a
    rule resolving the hour in UTC would run the day's jobs on the wrong day — which is the whole
    reason the zone is read beside the hour.
    """
    before_the_households_hour = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
    at_the_households_hour = datetime(2026, 11, 28, 17, 0, tzinfo=UTC)

    assert (
        the_reason_it_is_not_owed(
            before_the_households_hour, zone="Pacific/Auckland", hour=6, last_run_at=None
        )
        is NotRun.BEFORE_THE_HOUR
    )
    assert (
        the_reason_it_is_not_owed(
            at_the_households_hour, zone="Pacific/Auckland", hour=6, last_run_at=None
        )
        is None
    )


def test_every_worker_computes_the_same_key_for_the_same_job() -> None:
    """`OPS-R13`: the lock's key is the job's name and nothing else, so two workers meet on it.

    The four keys are written out here rather than computed, and that is the assertion: a worker in
    another process has to arrive at exactly these numbers, or the two would take two locks and run
    one household's job twice. A key is also a signed 64-bit integer, because that is all
    PostgreSQL's advisory locks take.
    """
    for job, key in THE_KEYS.items():
        assert advisory_key_for(job) == key

    assert len(set(THE_KEYS.values())) == len(THE_KEYS), "two jobs share one lock"
    for key in THE_KEYS.values():
        assert -(2**63) <= key < 2**63, f"{key} is not a signed 64-bit integer"


def test_a_failure_is_recorded_with_what_it_was_and_what_it_said() -> None:
    """`OPS-R15`: the error's own sentence, and the kind of error it was.

    A refusal of ours reads as a sentence on its own. A failure nobody expected has nothing worth
    keeping but its type, so both are written down together rather than one without the other.
    """
    refusal = CredentialUnreadable("The stored credential could not be opened.")

    assert the_words_of_a_failure(refusal) == (
        "CredentialUnreadable: The stored credential could not be opened."
    )
    assert the_words_of_a_failure(KeyError("household_id")) == "KeyError: 'household_id'"
    assert the_words_of_a_failure(refusal).strip()


def test_the_pass_comes_oftener_than_the_window_a_missed_run_is_given() -> None:
    """`OPS-R14`: the worker's own interval is inside the fifteen minutes the requirement names.

    The window is what a missed run is given from the next start, so a pass coming less often than
    that would leave a catch-up late for no reason but the loop's own arithmetic. Three passes fit
    inside the window, which is what makes the interval a decision rather than an accident.
    """
    interval = timedelta(seconds=PASS_SECONDS)

    assert interval < THE_CATCH_UP_WINDOW
    assert interval * 3 <= THE_CATCH_UP_WINDOW


def test_the_sync_hour_times_the_sync_and_the_insights_and_the_backup_hour_its_own() -> None:
    """`OPS-R16`, `OPS-R32`: which of the household's two hours times which of the four jobs.

    `OPS-R32` names two hours rather than four, so the assignment is the requirement's own: the
    insights run is about the data a sync stores and keeps the sync hour, and the backup and the
    retention pass are timed by the backup hour. It is asked of every name in the enum, so a job
    added without a decision about its hour fails here rather than quietly running at the sync's.
    """
    hours = TheHouseholdsHours(zone=NEW_YORK, sync_hour=SYNC_HOUR, backup_hour=3)

    assert hours.hour_of(JobName.SYNC) == SYNC_HOUR
    assert hours.hour_of(JobName.INSIGHTS) == SYNC_HOUR
    assert hours.hour_of(JobName.BACKUP) == 3
    assert hours.hour_of(JobName.RETENTION) == 3
    assert {job for job in JobName if hours.hour_of(job) == SYNC_HOUR} == {
        JobName.SYNC,
        JobName.INSIGHTS,
    }
    assert {job for job in JobName if hours.hour_of(job) != SYNC_HOUR} == {
        JobName.BACKUP,
        JobName.RETENTION,
    }
