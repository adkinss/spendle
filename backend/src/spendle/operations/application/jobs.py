"""The worker's pass: `OPS-R12` to `OPS-R15`, as one pass over the jobs a root hands in.

Four things happen around each job, in this order, and the order is the design:

1. **Whether it is owed** (`OPS-R14`): the hour this job is timed by, in the household's own zone,
   read against the record of this job's last run — `spendle.operations.domain.jobs` for the rule
   and for which of the household's two hours times which job (`OPS-R16`), and the household
   crossing for the hours themselves.
2. **The lock** (`OPS-R13`): a job another worker is running is passed over with the reason, and the
   pass goes on to the next one. Nothing is waited for and nothing is run twice.
3. **The work** (`OPS-R12`): whatever the job is, awaited.
4. **The record** (`OPS-R15`): the name, the two instants, and the words of the failure where there
   was one — and a failure does not stop the pass, because the next job is somebody else's business.

**A job's own answer belongs to the job.** The pass awaits the work and ignores what came back: a
sync's answer is the run it made (`SYN-R47`) and the engine's is what its day came to (`INS-R09`),
and each is read by the area that made it. What is recorded here is the invocation, which is the
machinery's own fact — and it is what keeps this file free of every job's domain.

**A failure is caught, and that is the requirement.** The sync's own pass raises what it does not
recognise, deliberately (`SYN-R28`: a swallowed database failure would describe a healthy household
while nothing was working). `OPS-R15` says the opposite about a job: a failing job "SHALL be
recorded with its time, its name and its error, and SHALL NOT stop the worker". So every failure is
caught, recorded with its own words, logged with its traceback (`OPS-R37`), and the pass goes on.

**A job that was not run leaves no record.** Before the hour, held by another worker, or already run
today: none of them is a run, so none of them is a row — the record says a run happened, and only a
run does.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from spendle.operations.application.ports import (
    JobLock,
    JobsDatabase,
    JobWork,
    TheHouseholdToScheduleFor,
)
from spendle.operations.domain.jobs import (
    JobName,
    JobOutcome,
    JobRun,
    NotRun,
    TheHouseholdsHours,
    the_reason_it_is_not_owed,
    the_words_of_a_failure,
)
from spendle.shared.domain.clock import Clock

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScheduledJob:
    """`OPS-R12`: one job of a pass — the name the record keeps, and the work that is the job."""

    name: JobName
    work: JobWork


class RunTheScheduledJobs:
    """`OPS-R12` to `OPS-R15`: one pass over the household's scheduled jobs, in the order given."""

    def __init__(
        self,
        *,
        jobs: Sequence[ScheduledJob],
        database: JobsDatabase,
        household: TheHouseholdToScheduleFor,
        lock: JobLock,
        clock: Clock,
    ) -> None:
        """The jobs to run, and everything a pass reads or writes around them.

        The jobs are handed in rather than built here, because which jobs a worker runs is the
        composition root's to know (`PLAN.md` section 3): this file names `OPS-R12`'s machinery and
        no area's use case, so the sync and the engine arrive as work and nothing else.
        """
        self._jobs = tuple(jobs)
        self._database = database
        self._household = household
        self._lock = lock
        self._clock = clock

    async def __call__(self) -> tuple[JobOutcome, ...]:
        """`OPS-R12`: every job of the schedule, and what came of each one.

        An instance nobody has set up has nothing to run and nothing to read: the crossing answers
        nothing, and the pass returns nothing rather than failing, because the worker is up from the
        moment the stack is (`restart: unless-stopped`) and setup may not have happened yet.
        """
        now = self._clock.now()
        answer = await self._household.the_one()
        if answer is None:
            return ()
        zone, sync_hour, backup_hour = answer
        hours = TheHouseholdsHours(zone=zone, sync_hour=sync_hour, backup_hour=backup_hour)

        outcomes: list[JobOutcome] = []
        for job in self._jobs:
            reason = the_reason_it_is_not_owed(
                now,
                zone=hours.zone,
                hour=hours.hour_of(job.name),
                last_run_at=await self._the_last_run_at(job.name),
            )
            if reason is not None:
                outcomes.append(JobOutcome(job=job.name, skipped=reason))
                continue
            async with self._lock.held(job.name) as got:
                if not got:
                    outcomes.append(JobOutcome(job=job.name, skipped=NotRun.ALREADY_RUNNING))
                    continue
                outcomes.append(await self._run(job))
        return tuple(outcomes)

    async def _the_last_run_at(self, job: JobName) -> datetime | None:
        """`OPS-R14`: when this job last ran, in a transaction of its own."""
        async with self._database.repositories() as repositories:
            return await repositories.job_runs.the_last_run_at(job)

    async def _run(self, job: ScheduledJob) -> JobOutcome:
        """`OPS-R12`, `OPS-R15`: the job's work, and the record of the run it made.

        The two instants are the clock's, read either side of the work, so the record holds the
        run's own beginning and end rather than the pass's (`FCT-R03`). The row is written
        afterwards, in a transaction of its own, so a run that failed is still written down. A
        failure in *that* write is not caught: a pass that cannot record what it did has nothing
        left to say.
        """
        started_at = self._clock.now()
        failure: str | None = None
        try:
            await job.work()
        except Exception as caught:
            failure = the_words_of_a_failure(caught)
            logger.warning(
                "a scheduled job failed",
                exc_info=True,
                extra={"fields": {"job": job.name.value, "failure": failure}},
            )
        run = JobRun(
            job=job.name,
            started_at=started_at,
            finished_at=self._clock.now(),
            failure=failure,
        )
        async with self._database.repositories() as repositories:
            await repositories.job_runs.record(run)
        return JobOutcome(job=job.name, run=run)
