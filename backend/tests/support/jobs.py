"""The worker's pass, and the rows it leaves (`PLAN.md` section 4, slice 9.3).

A scheduled run is the worker's own, so a test drives it the way the process does: `a_worker` builds
the day's work through `spendle.entrypoints.worker.build_the_days_work`, over the real database and
against the fake bank of `003` section 4, and `a_pass` is one pass of it. `job_run_rows` reads back
what a pass recorded, which is `OPS-R15`'s record and `OPS-R13`'s evidence of how many runs there
were.

Two things a caller can hand in, both seams the process itself has: the clock, so a pass is made at
an instant a test chooses (`FCT-R03`), and the sleeper, so a run's retry waits are recorded rather
than spent (`SYN-R42`). A test that needs two workers builds two of these: each is a composition of
its own, with its own engines and its own lock, exactly as two processes are.

**Where a pass puts the backup it takes** (`OPS-R17`, slice 9.4). `OPS-R12`'s schedule includes the
backup and the retention pass, and a pass at the backup hour would otherwise write into `/backups` —
the container's mount point, which no test process has. So `backup_dir` is a parameter, defaulting
to a directory of the project's own under the system's temporary one (**D28**), and `BACKUP_DIR` is
the setting it becomes.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

import sqlalchemy as sa

from spendle.entrypoints.worker import TheDaysWork, build_the_days_work
from spendle.operations.adapters import tables
from spendle.operations.domain.jobs import JobOutcome
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.log_detail import LogDetail
from spendle.sync.application.retrying import Sleeper
from tests.support import api
from tests.support.database import TestDatabase

#: Where a pass writes a backup unless a test names a directory of its own (`OPS-R17`, D26): the
#: project's own directory under the system's temporary one, so two projects being tested at the
#: same time never mix their files (**D28**).
A_TEST_BACKUP_DIRECTORY = Path(tempfile.gettempdir()) / "Spendle" / "test-backups"


def a_worker(
    database: TestDatabase,
    *,
    clock: Clock,
    sleeper: Sleeper | None = None,
    backup_dir: Path | None = None,
    detail: LogDetail | None = None,
    **environment: str,
) -> TheDaysWork:
    """`OPS-R12`: the day's work as the worker builds it, with the fake bank reachable."""
    return build_the_days_work(
        api.settings_for(
            database,
            SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1",
            BACKUP_DIR=str(backup_dir or A_TEST_BACKUP_DIRECTORY),
            **environment,
        ),
        clock=clock,
        sleeper=sleeper,
        detail=detail,
    )


async def a_pass(
    database: TestDatabase,
    *,
    clock: Clock,
    sleeper: Sleeper | None = None,
    backup_dir: Path | None = None,
    detail: LogDetail | None = None,
    **environment: str,
) -> tuple[JobOutcome, ...]:
    """`OPS-R12` to `OPS-R15`: one pass of the worker, and what it came to for each job."""
    return await a_worker(
        database, clock=clock, sleeper=sleeper, backup_dir=backup_dir, detail=detail, **environment
    )()


async def job_run_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every run a pass recorded (`OPS-R15`), oldest first and by job within one instant."""
    async with database.connect() as connection:
        found = await connection.execute(sa.select(tables.job_runs))
        return sorted(
            (dict(row) for row in found.mappings()),
            key=lambda row: (row["started_at"], str(row["job"])),
        )
