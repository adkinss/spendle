"""The operations area's own tables, as the application sees them (`PLAN.md` section 3).

Two tables, one from each of this phase's last two slices, and each holds a rule the schema keeps
rather than a function in Python:

- **`job_runs`** (slice 9.3, `OPS-R15`): one row per run of one job — the name, the instant it
  began, the instant it ended, and the words it failed with where it failed. The name is one of
  `OPS-R12`'s four and nothing else (`job_is_one_of_four`), a failure is words rather than a blank,
  because a record of a failure that cannot be told apart from a record of a run is no record at
  all, and a run does not end before it began, because those two instants are the row's content.
- **`migration_records`** (slice 9.2, `OPS-R07`): the ledger of the revisions a database has been
  brought to. `revision` is the primary key, of the shape Alembic's own `version_num` allows, so
  the same migration recorded twice is refused by the schema rather than by a reader who remembers
  to look. Slice 9.2 wrote the table in a migration and nothing declared it here; slice 9.3 adds
  the declaration, because `tests/integration/operations/test_schema.py` is where this area's
  tables are held against the migrations that made them.

**The application may read this area's tables and may not rewrite them.** The grants of the
migration step give every right to the application's role and then take back what an append-only
table should not have (`adapters/migrating.py`): a job's record and the ledger are both the
instance's history, and neither of them is the application's to edit or to delete.

The migration is the schema's history and this module is the application's view of it, so the two
are written twice. A migration that drifts from this file fails the schema test rather than a later
read.
"""

from __future__ import annotations

import sqlalchemy as sa

from spendle.operations.domain.jobs import JobName

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)

# The words the check allows, taken from `OPS-R12`'s own list rather than written here again, so the
# four jobs' names live in one place and the schema cannot drift from the enum.
JOB_IN = ", ".join(f"'{job.value}'" for job in JobName)
# What counts as blank, for the reason `0004` records: PostgreSQL's `btrim` trims spaces alone, and
# the words a failure is recorded with could hold any whitespace.
WHITESPACE = "E' \\t\\n\\r\\f'"
#: The longest revision Alembic's own `version_num` holds (`0018`'s bound).
A_REVISION_IS_AT_MOST = 32


def not_blank(column: str) -> str:
    """A check that a column holds more than whitespace."""
    return f"btrim({column}, {WHITESPACE}) <> ''"


# `OPS-R15`: one run of one job. The row is written once, when the run has ended, so it holds both
# instants and the outcome rather than being a record a reader has to watch change.
job_runs = sa.Table(
    "job_runs",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("job", sa.Text, nullable=False),
    sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("finished_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("failure", sa.Text, nullable=True),
    sa.CheckConstraint(f"job IN ({JOB_IN})", name="job_is_one_of_four"),
    sa.CheckConstraint(f"failure IS NULL OR {not_blank('failure')}", name="a_failure_is_not_blank"),
    sa.CheckConstraint("finished_at >= started_at", name="the_run_ends_after_it_began"),
)

# `OPS-R14`: the one read is a job's newest run, once a pass — the job for the filter, the instant
# for the answer.
sa.Index("ix_job_runs_job_started_at", job_runs.c.job, job_runs.c.started_at)

# `OPS-R07`: one row per revision this database has been brought to, written by the migration step.
# The revision is the whole of the row's identity, which is what makes recording the same arrival
# twice a refusal rather than a second line.
migration_records = sa.Table(
    "migration_records",
    metadata,
    sa.Column("revision", sa.Text, primary_key=True),
    sa.Column("applied_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint(
        f"revision = btrim(revision, {WHITESPACE})"
        f" AND char_length(revision) BETWEEN 1 AND {A_REVISION_IS_AT_MOST}",
        name="a_revision_is_a_revision",
    ),
)
