"""The engine's own runs: `INS-R10`'s record, and the fact `INS-R09`'s "once a day" is read from.

Revision ID: 0017_insight_runs
Revises: 0016_the_name_setup_recorded
Create Date: 2026-12-04

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/insights/adapters/tables.py`, and
`backend/tests/integration/insights/test_schema.py` writes its rows through that metadata, against a
database this revision built, so the two drift apart only if a test says so.

**Why this exists.** `INS-R09` has the engine run "after each successful sync and each import,
and once a day", and until this revision nothing recorded that a run had happened: the three
tables of `0015` hold findings, their evidence and a member's state, and a run that finds
nothing writes nothing at all. The user approved a record of the run on 2026-12-04, and this is
what it costs — one row per rule per run, which is also where `INS-R10`'s failing rule is
written down, the rule of `007` that had nowhere to be recorded before it.

**One row per rule, and the run's instant on every one of them.** `INS-R10` is about silence: a rule
that said nothing must not be read as having nothing to say, so every rule a run asks leaves a row,
and the row carries the reason where the rule failed. Which rows are one run is the instant's — they
are written at one `clock.now()` and nothing compares runs by it; what reads it is the day's
arithmetic, which asks whether a run is at or after today's hour.

- `rule`, text, one of `INS-R06`'s six, checked here as it is on `insights`: a seventh name is
  refused rather than recorded.
- `ran_at`, the instant the run happened, which is what "once a day" is decided from (`INS-R09`).
- `failure`, text and nullable: the words a rule failed with, and nothing at all for a rule that ran
  and had nothing to say. A blank is refused, because a record of whitespace is not a record of
  anything.
- `household_id`, a key to `households` (the identity area) written here, `ON DELETE RESTRICT`, as
  every key of this area's is (`spendle/insights/adapters/tables.py`'s `FOREIGN_KEYS` is this list).
- one index over `(household_id, ran_at)`, which is the one read the day's job makes.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0017_insight_runs"
down_revision: str | None = "0016_the_name_setup_recorded"
branch_labels: str | None = None
depends_on: str | None = None

INSIGHT_RUNS = "insight_runs"
HOUSEHOLDS = "households"
# `INS-R06`: the six rules of version 1, written out as a snapshot of the schema's history must be.
RULES = (
    "'PRICE_INCREASED', 'DUPLICATE_SUBSCRIPTION', 'CATEGORY_ABOVE_USUAL',"
    " 'BILL_EARLIER_OR_EXTRA', 'NEW_REPEATING_CHARGE', 'BANK_FEES'"
)
# What counts as blank, for the reason `0004` records: PostgreSQL's `btrim` trims spaces alone, and
# the domain strips every kind of whitespace, so a check written against spaces alone would store a
# failure of a tab.
WHITESPACE = "E' \\t\\n\\r\\f'"


def not_blank(column: str) -> str:
    """A check that a column holds more than whitespace."""
    return f"btrim({column}, {WHITESPACE}) <> ''"


def upgrade() -> None:
    """The record of each run, its key and the index the one read uses.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies
    the naming convention of `spendle.insights.adapters.tables` to a name that is already final.
    """
    op.create_table(
        INSIGHT_RUNS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("rule", sa.Text(), nullable=False),
        sa.Column("ran_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("failure", sa.Text(), nullable=True),
        sa.CheckConstraint(f"rule IN ({RULES})", name=op.f("ck_insight_runs_rule_is_one_of_six")),
        sa.CheckConstraint(
            f"failure IS NULL OR {not_blank('failure')}",
            name=op.f("ck_insight_runs_a_failure_is_not_blank"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            [f"{HOUSEHOLDS}.id"],
            name=op.f("fk_insight_runs_household_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insight_runs")),
    )
    # `INS-R09`: the day's job reads one household's newest report, once a pass.
    op.create_index(
        op.f("ix_insight_runs_household_id_ran_at"),
        INSIGHT_RUNS,
        ["household_id", "ran_at"],
        unique=False,
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
