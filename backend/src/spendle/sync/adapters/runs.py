"""The record of each run, as the schema holds it (`SYN-R27`, `SYN-R47` to `SYN-R49`).

One row per run, written twice: `begin` writes the connection and the start before the bank is
called, and `finish` completes the same row when the run ends — inside the transaction that holds
what the run stored (`SPD-R26`), so a run and what it did cannot become one without the other.

**The refusal is the schema's.** `SYN-R27` is a partial unique index over the runs that have not
ended, so a second `begin` for a connection that already has one in progress is refused by
PostgreSQL; what is here is the translation of that refusal into the domain's own
(`SyncAlreadyRunning`), which is the only integrity error the insert can raise. The read is
`SYN-R48`'s: the runs of one connection that ended, newest first, at most as many as the caller
asks for.
"""

from __future__ import annotations

from datetime import datetime
from typing import cast

import sqlalchemy as sa
from sqlalchemy import RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.sync.adapters import tables
from spendle.sync.domain.errors import SyncAlreadyRunning
from spendle.sync.domain.runs import RunCounts, RunInProgress, RunOutcome, SyncRun


class SqlSyncRuns:
    """The run history, as the schema holds it."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def begin(self, run: RunInProgress) -> None:
        """`SYN-R27`: the run's start, and no end — the row a second sync is refused by."""
        try:
            await self._connection.execute(
                sa.insert(tables.sync_runs).values(
                    id=run.id,
                    connection_id=run.connection_id,
                    started_at=run.started_at,
                    ended_at=None,
                    outcome=None,
                )
            )
        except IntegrityError as refused:
            # `SYN-R27`: the row's own partial unique index, read as the rule it holds. Nothing
            # else can be violated here — every other column of the row has a default — so a second
            # sync meeting a first is what this is.
            raise SyncAlreadyRunning() from refused

    async def finish(self, run: SyncRun) -> None:
        """`SYN-R47`: the run's end — its outcome, its counts and, when it failed, its sentence.

        The outcome is written from the record's own enum, so the two words the schema allows and
        the two the domain knows cannot drift apart, and a run that succeeded writes no error text
        at all rather than an empty one.
        """
        written = await self._connection.execute(
            sa.update(tables.sync_runs)
            .where(tables.sync_runs.c.id == run.id)
            .values(
                ended_at=run.ended_at,
                outcome=run.outcome.value,
                transactions_added=run.counts.added,
                transactions_updated=run.counts.updated,
                transactions_duplicate=run.counts.duplicate,
                transactions_rejected=run.counts.rejected,
                snapshots_written=run.counts.snapshots,
                changed_at_bank=run.counts.changed_at_bank,
                withdrawn_at_bank=run.counts.withdrawn_at_bank,
                before_the_switch=run.counts.before_the_switch,
                error_text=run.error_text,
            )
        )
        if written.rowcount != 1:
            # Not a refusal: a run is finished exactly once, by the act that began it. Nothing else
            # can reach this, so it says which row went missing rather than answering a client about
            # a request that was never made.
            raise RuntimeError(f"no run in progress to finish: {run.id}")

    async def recent_for(self, connection_id: str, *, limit: int) -> list[SyncRun]:
        """`SYN-R48`: one connection's runs that ended, newest first, at most `limit` of them."""
        found = await self._connection.execute(
            sa.select(tables.sync_runs)
            .where(
                tables.sync_runs.c.connection_id == connection_id,
                tables.sync_runs.c.ended_at.is_not(None),
            )
            .order_by(tables.sync_runs.c.started_at.desc(), tables.sync_runs.c.id.desc())
            .limit(limit)
        )
        return [_a_run(row) for row in found.mappings()]

    async def skipped_before_the_switch(self, connection_id: str) -> int:
        """`SYN-R63`: the sum of `before_the_switch` over this connection's runs, or zero."""
        found = await self._connection.execute(
            sa.select(sa.func.coalesce(sa.func.sum(tables.sync_runs.c.before_the_switch), 0)).where(
                tables.sync_runs.c.connection_id == connection_id
            )
        )
        return int(found.scalar_one())

    async def last_started_at(self, connection_id: str) -> datetime | None:
        """`SYN-R22`: the start of this connection's newest run that has ended, or nothing.

        One column of one row, narrowed and ordered the way the history is (`SYN-R48`), so the
        moment the hour is measured from is the moment the last finished run began. A run still
        going is left out, because a second sync of a connection being synced is `SYN-R27`'s refusal
        rather than the hour's.
        """
        found = await self._connection.execute(
            sa.select(tables.sync_runs.c.started_at)
            .where(
                tables.sync_runs.c.connection_id == connection_id,
                tables.sync_runs.c.ended_at.is_not(None),
            )
            .order_by(tables.sync_runs.c.started_at.desc(), tables.sync_runs.c.id.desc())
            .limit(1)
        )
        row = found.first()
        return None if row is None else cast(datetime, row[0])


def _a_run(row: RowMapping) -> SyncRun:
    """One stored row as the record the domain reads (`SYN-R47`).

    The counts and the outcome are read from the columns the rule names, so a run the reader answers
    with is the same record a sync made rather than a second shape of it.
    """
    return SyncRun(
        id=str(row["id"]),
        connection_id=str(row["connection_id"]),
        started_at=row["started_at"],
        ended_at=row["ended_at"],
        outcome=RunOutcome(row["outcome"]),
        counts=RunCounts(
            added=row["transactions_added"],
            updated=row["transactions_updated"],
            duplicate=row["transactions_duplicate"],
            rejected=row["transactions_rejected"],
            snapshots=row["snapshots_written"],
            changed_at_bank=row["changed_at_bank"],
            withdrawn_at_bank=row["withdrawn_at_bank"],
            before_the_switch=row["before_the_switch"],
        ),
        error_text=row["error_text"],
    )
