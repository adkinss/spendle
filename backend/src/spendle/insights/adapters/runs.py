"""The engine's own runs, as the schema holds them (`INS-R09`, `INS-R10`).

One row per rule per run: `record` is what a run leaves behind, in the transaction that holds
what it found (`SPD-R26`), and `the_last_run_at` is what the day's job reads to know whether
today's run has happened. They are the two halves of one fact, which is the shape
`spendle.sync.adapters.runs` has, and for the same reason: "once a day" is read from the act's
own row rather than from a scheduler's note (`SYN-R21`).

**A rule that failed is recorded, and so is one that did not.** `INS-R10` is about silence: a
rule that said nothing must not be read as having nothing to say, so a run writes a row for
every rule it asked and carries the reason where there was one. Which rows are one run is the
instant's, and nothing here compares runs by it: the day's arithmetic asks whether a run is at
or after today's hour (`spendle.insights.domain.the_day`), and two runs at one instant are two
runs.

The ids a write mints come from the clock, as every id does (`SPD-R05`), exactly as the store mints
the ids of the evidence rows it writes.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.insights.adapters import tables
from spendle.insights.domain.engine import RuleReport
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id


class SqlInsightRuns:
    """`INS-R09`, `INS-R10`: the record of each run, as this area's own table holds it."""

    def __init__(self, connection: AsyncConnection, *, clock: Clock) -> None:
        self._connection = connection
        self._clock = clock

    async def record(self, *, household_id: str, reports: Sequence[RuleReport]) -> None:
        """`INS-R10`: one row per rule this run asked, with the reason where a rule failed."""
        ran_at = self._clock.now()
        rows = [
            {
                "id": new_id(self._clock),
                "household_id": household_id,
                "rule": report.rule,
                "ran_at": ran_at,
                "failure": None if report.failure is None else report.failure.reason,
            }
            for report in reports
        ]
        if rows:
            await self._connection.execute(sa.insert(tables.insight_runs).values(rows))

    async def the_last_run_at(self, household_id: str) -> datetime | None:
        """`INS-R09`: this household's newest report's instant, or nothing when there is none."""
        found = await self._connection.execute(
            sa.select(sa.func.max(tables.insight_runs.c.ran_at)).where(
                tables.insight_runs.c.household_id == household_id
            )
        )
        last: datetime | None = found.scalar_one()
        return last
