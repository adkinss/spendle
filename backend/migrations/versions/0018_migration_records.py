"""The migration step's own ledger: `OPS-R07`, and the record `OPS-S07` reads back.

Revision ID: 0018_migration_records
Revises: 0017_insight_runs
Create Date: 2026-12-05

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application.

**Why this exists.** `OPS-R07` asks a migration to be recorded "with its revision and the time it
was applied", and until this revision the only record was Alembic's own `alembic_version`, which
holds the revision and nothing else. `PLAN.md` section 7 kept saying so — slice 1.2's note ("the
rest of `OPS-R06`/`R07` is Phase 9.2's") and slice 0.5's ("the schema probe is an added element
rather than a rewrite"). Where the rest should live was the user's to choose on 2026-12-05, and the
answer was a revision of its own rather than DDL the step runs outside the chain, so that every
table in this database still arrives by a revision, as the rule of this project says.

**One row per revision this database has been brought to, and never a second one for the same.** The
step writes the row after the migrations have run, with `ON CONFLICT DO NOTHING`: the time kept is
the time of the run that first reached that revision, and a later run leaves it alone, which is what
"applying the same migration twice SHALL change nothing" means for the record (`OPS-S07`). One row
per revision rather than one per run, because this is the history of the schema's arrivals and not a
log of runs — a job's record is `OPS-R15`'s and a later slice's.

- `revision`, text, the primary key, of the same shape Alembic's own `version_num` allows: not
  blank, and between 1 and 32 characters. The bound is Alembic's — `alembic_version.version_num` is
  `varchar(32)`, which this repository has hit twice (`PLAN.md` section 7, slices 3.7 and 6.4) — so
  a longer name is one Alembic could never have written down in the first place.
- `applied_at`, `timestamptz` and not null: the instant the step's own clock read, which is what a
  reader of the ledger orders by, and which a test pins the way every other "now" is pinned
  (`FCT-R03`).

Nothing is keyed to a household: the schema's revision is the instance's fact and the same one for
everybody, exactly as `alembic_version` is.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0018_migration_records"
down_revision: str | None = "0017_insight_runs"
branch_labels: str | None = None
depends_on: str | None = None

MIGRATION_RECORDS = "migration_records"
#: The longest revision id Alembic itself can record, for the reason the docstring gives.
A_REVISION_IS_AT_MOST = 32
# What counts as blank, for the reason `0004` records: PostgreSQL's `btrim` trims spaces alone, and
# the domain strips every kind of whitespace, so a check written against spaces alone would store a
# revision of a tab.
WHITESPACE = "E' \\t\\n\\r\\f'"


def upgrade() -> None:
    """The ledger of the migration step (`OPS-R07`)."""
    op.create_table(
        MIGRATION_RECORDS,
        sa.Column("revision", sa.Text(), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("revision", name=op.f("pk_migration_records")),
        sa.CheckConstraint(
            f"revision = btrim(revision, {WHITESPACE})"
            f" AND char_length(revision) BETWEEN 1 AND {A_REVISION_IS_AT_MOST}",
            name=op.f("ck_migration_records_a_revision_is_a_revision"),
        ),
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
