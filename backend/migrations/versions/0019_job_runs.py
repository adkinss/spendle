"""The record of the worker's jobs: `OPS-R15`, and the rows `OPS-S11` to `S13` read back.

Revision ID: 0019_job_runs
Revises: 0018_migration_records
Create Date: 2026-12-05

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application.

**Why this exists.** `OPS-R15` asks a failing job to be "recorded with its time, its name and its
error", and the same record is what `OPS-R14` reads to know whether today's run of a job has
happened: a job whose hour passed while the instance was stopped is owed one run, and the row of
that run is what stops it happening again on the next pass. `OPS-S11` asks the other way round —
two workers, one sync, one run record — so the row is also the evidence that the second attempt
did nothing.

- `id`, uuid, the primary key, minted from the clock like every id in this application (`SPD-R05`).
- `job`, text, one of the four names `OPS-R12` gives a worker's jobs. The four are written out here
  rather than read from the application, because a migration is a snapshot: the list the *record*
  accepts arrives with this revision, and a later slice that adds a job adds a revision with it.
- `started_at` and `finished_at`, `timestamptz` and not null: the instants the worker read from
  its own clock either side of the work, and a run may not end before it began.
- `failure`, text, nullable: the words the job failed with, or nothing at all for a run that
  finished. A blank is refused, because a reader has to be able to tell a failure from a run.

**The application may read this table and may not rewrite it.** The grants of the migration step
give the application's role every right on every table and then take `UPDATE` and `DELETE` off this
one, beside the trail (`IDN-R52`) and the ledger (`OPS-R07`): a record of what a worker did is the
instance's history, and the application that is being observed is not the thing that edits it.

Nothing is keyed to a household: a job is the instance's, run once for the one household the
instance holds (`IDN-R04`), exactly as the schema's own revision is.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0019_job_runs"
down_revision: str | None = "0018_migration_records"
branch_labels: str | None = None
depends_on: str | None = None

JOB_RUNS = "job_runs"
#: `OPS-R12`: the four jobs a worker runs, in the order the requirement names them.
THE_FOUR_JOBS = ("SYNC", "INSIGHTS", "BACKUP", "RETENTION")
# What counts as blank, for the reason `0004` records: PostgreSQL's `btrim` trims spaces alone.
WHITESPACE = "E' \\t\\n\\r\\f'"
JOB_IN = ", ".join(f"'{job}'" for job in THE_FOUR_JOBS)


def upgrade() -> None:
    """The record of the worker's jobs (`OPS-R15`)."""
    op.create_table(
        JOB_RUNS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("job", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("failure", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_runs")),
        sa.CheckConstraint(f"job IN ({JOB_IN})", name=op.f("ck_job_runs_job_is_one_of_four")),
        sa.CheckConstraint(
            f"failure IS NULL OR btrim(failure, {WHITESPACE}) <> ''",
            name=op.f("ck_job_runs_a_failure_is_not_blank"),
        ),
        sa.CheckConstraint(
            "finished_at >= started_at", name=op.f("ck_job_runs_the_run_ends_after_it_began")
        ),
    )
    # `OPS-R14`: a pass reads one job's newest run, once for each job it is about to run.
    op.create_index(
        op.f("ix_job_runs_job_started_at"), JOB_RUNS, ["job", "started_at"], unique=False
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
