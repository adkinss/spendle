"""The day's run: `INS-R09`'s once-a-day moment, and the pass the worker makes for it (`OPS-R12`).

`INS-R09` has the engine run after each successful sync and each import, once a day, and on
demand. This is the day — the second of the four jobs `OPS-R12` names, and the one moment of the
four that no request and no connection brings. What it decides is whether today's run is owed,
which is `spendle.insights.domain.the_day`'s arithmetic over two facts: the household's own
hour, and when its engine last ran (the record every run writes, `INS-R10`).

**The household is read here and read again by the run.** The hour and the zone are this use
case's reading; `RunTheInsights` makes its own, because it is the one use case all four moments
ask and none of them is a special case. Both are reads of one row, and the second is what a run
has always done.

**A pass that runs nothing is an answer.** `DayRun` says which of the three things happened: the run
and its outcome, or the reason today's run was not owed, or neither — where there is no household to
run for (`IDN-R01`), which is the silence every read of this area answers with before setup.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.insights.application.ports import Database, TheHouseholdOfTheDay
from spendle.insights.application.run import RunTheInsights
from spendle.insights.domain.engine import RunOutcome
from spendle.insights.domain.the_day import NotRun, why_not_owed
from spendle.shared.domain.clock import Clock


@dataclass(frozen=True)
class DayRun:
    """`INS-R09`: one pass of the day's run — what it made, or why it made nothing."""

    #: The run's own answer, where the day's run happened. Nothing where it did not.
    outcome: RunOutcome | None = None
    #: `INS-R09`: which of the rule's two reasons stopped it — the hour has not come, or it has run.
    passed_over: NotRun | None = None


class RunTheDaysInsights:
    """`INS-R09`, `OPS-R12`: the household's day's run, once the hour it set has come."""

    def __init__(
        self,
        *,
        database: Database,
        household: TheHouseholdOfTheDay,
        insights: RunTheInsights,
        clock: Clock,
    ) -> None:
        """`INS-R09`: what the pass reads, whom it is for, and the run it asks when it is owed."""
        self._database = database
        self._household = household
        self._insights = insights
        self._clock = clock

    async def __call__(self) -> DayRun:
        """`INS-R09`: today's run where it is owed, and the reason where it is not."""
        now = self._clock.now()
        household = await self._household.the_one()
        if household is None:
            return DayRun()
        household_id, zone, hour = household
        async with self._database.repositories() as repositories:
            last_run_at = await repositories.insight_runs.the_last_run_at(household_id)
        reason = why_not_owed(now, zone=zone, hour=hour, last_run_at=last_run_at)
        if reason is not None:
            return DayRun(passed_over=reason)
        return DayRun(outcome=await self._insights())
