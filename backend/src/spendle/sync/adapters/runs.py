"""The record of each run, as the schema holds it (`SYN-R47`, `SYN-R49`).

One row per run, written once the run has ended. The counts are the run's own, and the sentence is
the source's when it failed: `SYN-R49` is why there is no transaction description here and no
credential — a run record explains what happened rather than holding a second copy of it. The row is
written by the act that synced, inside the same transaction as the rows the run stored (`SPD-R26`),
so a run and what it did cannot become one without the other.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.sync.adapters import tables
from spendle.sync.domain.runs import SyncRun


class SqlSyncRuns:
    """The run history, as the schema holds it."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def record(self, run: SyncRun) -> None:
        """`SYN-R47`: one finished run — its two times, its outcome, its counts and its sentence.

        The outcome is written from the record's own enum, so the two words the schema allows and
        the two the domain knows cannot drift apart, and a run that succeeded writes no error text
        at all rather than an empty one.
        """
        await self._connection.execute(
            sa.insert(tables.sync_runs).values(
                id=run.id,
                connection_id=run.connection_id,
                started_at=run.started_at,
                ended_at=run.ended_at,
                outcome=run.outcome.value,
                transactions_added=run.counts.added,
                transactions_updated=run.counts.updated,
                transactions_duplicate=run.counts.duplicate,
                transactions_rejected=run.counts.rejected,
                snapshots_written=run.counts.snapshots,
                error_text=run.error_text,
            )
        )
