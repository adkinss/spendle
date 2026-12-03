"""Insights: the three tables of slice 7.2, and the keys that hold them to other areas.

Revision ID: 0015_insights Revises: 0014_bill_unmatches Create Date: 2026-12-03

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/insights/adapters/tables.py`, and
`tests/integration/insights/test_schema.py` writes its rows through that metadata, against a
database this revision built, so the two drift apart only if a test says so.

`007` puts five of its rules here rather than in a function, and all five are things a constraint
can express:

- `INS-R01` with `SPD-R19`, one insight per household per deduplication key, which is what makes a
  run that reaches the same finding again write *that row* rather than a second one;
- `INS-R02`, an evidence row that names one of three kinds, carries a reference that resolves and a
  label a member reads, and carries a date exactly when it names a transaction;
- `INS-R04`, an estimate that is a positive figure with the period it is for — never one without the
  other, and never nought, because an estimate is money a member has not spent (`SPD-R23`);
- `INS-R22` with `INS-R24`, one state per member per insight, carrying the time it was set, the
  evidence it was set against, and a window of at most ninety days when it is a snooze;
- `INS-R12`, a withdrawal that is a time written on the row rather than a deletion, which the
  evidence's and the states' own keys insist on.

**Open is the absence of a state row.** `INS-R22` names three states, and the two a member takes an
act to reach are the two this table holds: a row is what a dismissal or a snooze leaves, and an
insight nobody has acted on is open. That is the same answer as storing a third word, because
`INS-R23` and `INS-R24` return an insight to open by moving that row or by letting its window pass,
and neither needs a row to exist first.

**The keys these tables need are the ones `PLAN.md` section 3 leaves to a migration.** They point at
`households` and `members` (the identity area) and at each other, and an area's metadata may not
name another area's table — so `FOREIGN_KEYS` in `spendle.insights.adapters.tables` is the list this
revision writes. Every one of them is `ON DELETE RESTRICT`: an insight is withdrawn and kept rather
than removed (`INS-R12`), a member is deactivated rather than deleted, and the household goes only
when everything in it does.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0015_insights"
down_revision: str | None = "0014_bill_unmatches"
branch_labels: str | None = None
depends_on: str | None = None

INSIGHTS = "insights"
INSIGHT_EVIDENCE = "insight_evidence"
INSIGHT_STATES = "insight_states"

# The words the checks allow, written out as a snapshot of the schema's history must be:
# `INS-R06`'s six rules, `INS-R01`'s three severities and three confidences, `INS-R02`'s three
# kinds of row and `INS-R04`'s two periods.
RULES = (
    "'PRICE_INCREASED', 'DUPLICATE_SUBSCRIPTION', 'CATEGORY_ABOVE_USUAL',"
    " 'BILL_EARLIER_OR_EXTRA', 'NEW_REPEATING_CHARGE', 'BANK_FEES'"
)
SEVERITIES = "'INFO', 'WARNING', 'ALERT'"
CONFIDENCES = "'LOW', 'MEDIUM', 'HIGH'"
KINDS = "'TRANSACTION', 'BILL', 'MONTH'"
PERIODS = "'MONTH', 'ONE_PAYMENT'"
# The two states a member takes an act to reach (`INS-R22`); open is no row at all.
STATES = "'DISMISSED', 'SNOOZED'"
# What counts as blank, for the reason `0004` records: PostgreSQL's `btrim` trims spaces alone, and
# the domain strips every kind of whitespace, so a check written against spaces alone would store a
# reason of a tab.
WHITESPACE = "E' \\t\\n\\r\\f'"
# `INS-R24`: a snooze's window is at most ninety days, measured in seconds so the check is the same
# whatever the zone does to a day's length.
MOST_SNOOZE_SECONDS = 90 * 24 * 60 * 60


def not_blank(column: str) -> str:
    """A check that a column holds more than whitespace."""
    return f"btrim({column}, {WHITESPACE}) <> ''"


def upgrade() -> None:
    """The three tables, their checks, their keys and the index the reads use.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies
    the naming convention of `spendle.insights.adapters.tables` to a name that is already final.
    """
    # `INS-R01`: the finding itself, with every fact the requirement names and the two the next
    # run and a read lean on — its deduplication key and the fingerprint of its evidence.
    op.create_table(
        INSIGHTS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("rule", sa.Text(), nullable=False),
        sa.Column("severity", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Text(), nullable=False),
        sa.Column("confidence_measure", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("estimate_minor", sa.BigInteger(), nullable=True),
        sa.Column("estimate_period", sa.Text(), nullable=True),
        sa.Column("dedup_key", sa.Text(), nullable=False),
        sa.Column("evidence_fingerprint", sa.Text(), nullable=False),
        sa.Column("raised_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(f"rule IN ({RULES})", name=op.f("ck_insights_rule_is_one_of_six")),
        sa.CheckConstraint(
            f"severity IN ({SEVERITIES})", name=op.f("ck_insights_severity_is_one_of_three")
        ),
        sa.CheckConstraint(
            f"confidence IN ({CONFIDENCES})", name=op.f("ck_insights_confidence_is_one_of_three")
        ),
        sa.CheckConstraint(
            not_blank("confidence_measure"), name=op.f("ck_insights_the_measure_is_not_blank")
        ),
        sa.CheckConstraint(
            not_blank("explanation"), name=op.f("ck_insights_the_explanation_is_not_blank")
        ),
        sa.CheckConstraint(not_blank("dedup_key"), name=op.f("ck_insights_the_key_is_not_blank")),
        sa.CheckConstraint(
            not_blank("evidence_fingerprint"), name=op.f("ck_insights_the_fingerprint_is_not_blank")
        ),
        # `INS-R04`: an estimate is money a member has not spent (`SPD-R23`), never nought and
        # never a cost, and it is always labelled with the period it is for (`INS-R18`).
        sa.CheckConstraint(
            "estimate_minor IS NULL OR estimate_minor > 0",
            name=op.f("ck_insights_an_estimate_is_a_saving"),
        ),
        sa.CheckConstraint(
            f"estimate_period IS NULL OR estimate_period IN ({PERIODS})",
            name=op.f("ck_insights_the_period_is_one_of_two"),
        ),
        sa.CheckConstraint(
            "(estimate_minor IS NULL) = (estimate_period IS NULL)",
            name=op.f("ck_insights_an_estimate_has_its_period"),
        ),
        sa.CheckConstraint(
            "updated_at >= raised_at", name=op.f("ck_insights_the_update_follows_the_raising")
        ),
        # `INS-R12`: the withdrawal is a time on the row, and it comes after the raising.
        sa.CheckConstraint(
            "withdrawn_at IS NULL OR withdrawn_at >= raised_at",
            name=op.f("ck_insights_the_withdrawal_follows_the_raising"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_insights_household_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insights")),
        # `INS-R01` with `SPD-R19`: one insight per household per deduplication key, however often
        # the rules run.
        sa.UniqueConstraint(
            "household_id", "dedup_key", name=op.f("uq_insights_one_insight_per_key")
        ),
    )

    # `INS-R02`: the rows the finding rests on, one row per insight per kind and reference, so a
    # run that re-reads the same transaction leaves one row rather than a list of copies.
    op.create_table(
        INSIGHT_EVIDENCE,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("insight_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("reference", sa.Text(), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("on_date", sa.Date(), nullable=True),
        sa.CheckConstraint(
            f"kind IN ({KINDS})", name=op.f("ck_insight_evidence_kind_is_one_of_three")
        ),
        # Section 2's own definition: a transaction's row carries its date, and a bill's or a
        # month's does not — the month's reference is the period it covers.
        sa.CheckConstraint(
            "(kind = 'TRANSACTION') = (on_date IS NOT NULL)",
            name=op.f("ck_insight_evidence_a_transaction_carries_its_date"),
        ),
        sa.CheckConstraint(
            not_blank("reference"), name=op.f("ck_insight_evidence_the_reference_resolves")
        ),
        sa.CheckConstraint(
            not_blank("label"), name=op.f("ck_insight_evidence_the_label_is_not_blank")
        ),
        sa.ForeignKeyConstraint(
            ["insight_id"],
            [f"{INSIGHTS}.id"],
            name=op.f("fk_insight_evidence_insight_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insight_evidence")),
        # `INS-R02`: one row per insight per kind and reference, however often a rule re-reads it.
        sa.UniqueConstraint(
            "insight_id",
            "kind",
            "reference",
            name=op.f("uq_insight_evidence_one_row_per_reference"),
        ),
    )

    # `INS-R22`: one member's act on one insight — the state, the time it was set, the reason where
    # there is one, the window a snooze hides it for, and the fingerprint of the evidence the member
    # acted against, which is what `INS-R23` reads to bring a finding back.
    op.create_table(
        INSIGHT_STATES,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("insight_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("set_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("snoozed_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("evidence_fingerprint", sa.Text(), nullable=False),
        sa.CheckConstraint(
            f"state IN ({STATES})", name=op.f("ck_insight_states_state_is_one_of_two")
        ),
        sa.CheckConstraint(
            "(state = 'SNOOZED') = (snoozed_until IS NOT NULL)",
            name=op.f("ck_insight_states_a_snooze_carries_its_window"),
        ),
        # `INS-R24`: hidden until the window expires, which is after the moment it was set and at
        # most ninety days later.
        sa.CheckConstraint(
            "snoozed_until IS NULL OR (snoozed_until > set_at"
            f" AND EXTRACT(EPOCH FROM (snoozed_until - set_at)) <= {MOST_SNOOZE_SECONDS})",
            name=op.f("ck_insight_states_a_snooze_is_at_most_ninety_days"),
        ),
        sa.CheckConstraint(
            f"reason IS NULL OR {not_blank('reason')}",
            name=op.f("ck_insight_states_a_reason_is_not_blank"),
        ),
        sa.CheckConstraint(
            not_blank("evidence_fingerprint"),
            name=op.f("ck_insight_states_the_fingerprint_is_not_blank"),
        ),
        sa.ForeignKeyConstraint(
            ["insight_id"],
            [f"{INSIGHTS}.id"],
            name=op.f("fk_insight_states_insight_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["member_id"],
            ["members.id"],
            name=op.f("fk_insight_states_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insight_states")),
        # `INS-R22`: one state per member per insight, so a member who acts twice has one row.
        sa.UniqueConstraint(
            "insight_id", "member_id", name=op.f("uq_insight_states_one_state_per_member")
        ),
    )
    # `INS-R26`, `INS-R28`: a member's own states are read for every list and every count, and the
    # unique key above is over the insight first.
    op.create_index("ix_insight_states_member_id", INSIGHT_STATES, ["member_id"], unique=False)


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
