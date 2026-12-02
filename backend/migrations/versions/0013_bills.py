"""Bills: the five tables of slice 5.2, and the keys that hold them to other areas.

Revision ID: 0013_bills Revises: 0012_category_source_and_changes Create Date: 2026-12-02

This is the schema's history, so it is a snapshot: it is never edited once it has been applied,
and the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/bills/adapters/tables.py`, and
`tests/integration/bills/test_schema.py` writes its rows through that metadata, against a database
this revision built, so the two drift apart only if a test says so.

Four rules of `specs/005-bills.md` are the reason this slice exists, and all four are things a
table constraint can express:

- `uq_bill_candidates_one_candidate_per_group`, over the merchant, the account and the cadence,
  which is what makes a run of detection that finds the same group again write that row rather
  than a second one (`BIL-R07`);
- `uq_bill_dismissals_one_dismissal_per_group`, the same key over the record of a member's no, so
  a group is away or it is not rather than away as often as it was dismissed (`BIL-R12`);
- the words and the amounts a bill may hold — two kinds, three states, `BIL-R02`'s five cadences
  when it holds one at all, a description and a match text with something in them, an amount that
  is not nought and a tolerance in the room `BIL-R23` allows (`BIL-R10`, `BIL-R13`);
- `uq_bill_occurrences_one_occurrence_a_date`, one occurrence per bill per date, because a bill
  that fell due twice on one day would be one date counted twice (`BIL-R16`, `BIL-R29`).

**The keys these tables need are the ones `PLAN.md` section 3 leaves to a migration.** They point
at `households` and `members` (identity), at `accounts` and `transactions` (accounts), at
`categories` (`004`) and at each other, and an area's metadata may not name another area's table —
so `FOREIGN_KEYS` in `spendle.bills.adapters.tables` is the list this revision writes.

**One of them is a question rather than a rule, and the migration says so where it is written.**
`fk_bills_category_id` is `ON DELETE SET NULL`: `CAT-R08` moves the transactions, the split parts
and the rules that name a category, and it counts them through a port the accounts area satisfies,
which knows nothing of a bill. A `RESTRICT` here would make the category screen's own delete fail
with a key violation — a `500` rather than a sentence (`SPD-R27`) — so the category is cleared
from the bills that named it instead, and the amendment that would let the act move them is
proposed in `docs/amendments/005-bills-and-a-category-delete.md`. `ON DELETE RESTRICT` is what
every other key here is, each for a reason this file's own comments give.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0013_bills"
down_revision: str | None = "0012_category_source_and_changes"
branch_labels: str | None = None
depends_on: str | None = None

BILL_CANDIDATES = "bill_candidates"
BILLS = "bills"
BILL_OCCURRENCES = "bill_occurrences"
BILL_DISMISSALS = "bill_dismissals"
BILL_PRICE_HISTORY = "bill_price_history"

# The words the checks allow, written out as a snapshot of the schema's history must be:
# `BIL-R10`'s two kinds and three states, and the five cadences of `BIL-R02`.
KINDS = "'BILL', 'SUBSCRIPTION'"
STATES = "'CONFIRMED', 'PAUSED', 'DISMISSED'"
CADENCES = "'WEEKLY', 'FORTNIGHTLY', 'MONTHLY', 'QUARTERLY', 'ANNUAL'"
# What counts as blank, for the reason `0004` records: PostgreSQL's `btrim` trims spaces alone,
# and the domain strips every kind of whitespace, so a check written against spaces alone would
# store a description of a tab.
WHITESPACE = "E' \\t\\n\\r\\f'"
# The caps `ACC-R19` puts on the two texts a member types, which `BIL-R10`'s description and match
# text follow; and `BIL-R23`'s room around an expected amount, nought meaning an exact match.
DESCRIPTION_MAX_LENGTH = 200
MATCH_TEXT_MAX_LENGTH = 200
MOST_AMOUNT_TOLERANCE_PERCENT = 100


def upgrade() -> None:
    """The five tables, their checks, their keys and the two indexes the reads use.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies
    the naming convention of `spendle.bills.adapters.tables` to a name that is already final.
    """
    # `BIL-R07`: the candidates first, because `bills.candidate_id` points at them.
    op.create_table(
        BILL_CANDIDATES,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("merchant", sa.Text(), nullable=False),
        sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("cadence", sa.Text(), nullable=False),
        sa.Column("day", sa.Integer(), nullable=True),
        sa.Column("expected_amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("occurrences", sa.Integer(), nullable=False),
        sa.Column("last_posted_date", sa.Date(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"btrim(merchant, {WHITESPACE}) <> ''",
            name=op.f("ck_bill_candidates_the_merchant_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"cadence IN ({CADENCES})", name=op.f("ck_bill_candidates_cadence_is_one_of_five")
        ),
        sa.CheckConstraint(
            "day IS NULL OR day BETWEEN 1 AND 31",
            name=op.f("ck_bill_candidates_the_day_is_a_day_of_a_month"),
        ),
        sa.CheckConstraint(
            "expected_amount_minor <> 0",
            name=op.f("ck_bill_candidates_the_amount_is_not_nought"),
        ),
        sa.CheckConstraint(
            "occurrences >= 2", name=op.f("ck_bill_candidates_a_candidate_is_worth_proposing")
        ),
        sa.CheckConstraint(
            "last_seen_at >= first_seen_at",
            name=op.f("ck_bill_candidates_a_run_is_not_before_the_first"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_bill_candidates_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_bill_candidates_account_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bill_candidates")),
        # `BIL-R07`: one candidate per merchant, account and cadence, however often detection
        # runs.
        sa.UniqueConstraint(
            "household_id",
            "merchant",
            "account_id",
            "cadence",
            name=op.f("uq_bill_candidates_one_candidate_per_group"),
        ),
    )

    op.create_table(
        BILLS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("expected_amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("cadence", sa.Text(), nullable=True),
        sa.Column("next_due_date", sa.Date(), nullable=False),
        sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("category_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("match_text", sa.Text(), nullable=False),
        sa.Column("amount_tolerance_percent", sa.Integer(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False, server_default=sa.text("'CONFIRMED'")),
        sa.Column("candidate_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.CheckConstraint(
            f"description = btrim(description, {WHITESPACE})"
            f" AND char_length(description) BETWEEN 1 AND {DESCRIPTION_MAX_LENGTH}",
            name=op.f("ck_bills_the_description_shape"),
        ),
        sa.CheckConstraint(
            f"match_text = btrim(match_text, {WHITESPACE})"
            f" AND char_length(match_text) BETWEEN 1 AND {MATCH_TEXT_MAX_LENGTH}",
            name=op.f("ck_bills_the_match_text_shape"),
        ),
        sa.CheckConstraint(f"kind IN ({KINDS})", name=op.f("ck_bills_kind_is_one_of_two")),
        sa.CheckConstraint(
            "expected_amount_minor <> 0", name=op.f("ck_bills_the_amount_is_not_nought")
        ),
        sa.CheckConstraint(
            f"cadence IS NULL OR cadence IN ({CADENCES})",
            name=op.f("ck_bills_cadence_is_one_of_five"),
        ),
        sa.CheckConstraint(
            f"amount_tolerance_percent BETWEEN 0 AND {MOST_AMOUNT_TOLERANCE_PERCENT}",
            name=op.f("ck_bills_the_tolerance_is_a_percentage"),
        ),
        sa.CheckConstraint(f"state IN ({STATES})", name=op.f("ck_bills_state_is_one_of_three")),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_bills_household_id"),
            ondelete="RESTRICT",
        ),
        # `ACC-R06` archives an account rather than deleting it, so this key is `RESTRICT`: a bill
        # cannot outlive the account it was entered on.
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_bills_account_id"),
            ondelete="RESTRICT",
        ),
        # The one key that is a question rather than a rule: see this revision's own docstring.
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_bills_category_id"),
            ondelete="SET NULL",
        ),
        # `BIL-R10`: the candidate it came from. The act that dismisses a candidate reads this
        # before removing one, so the row a bill names cannot go while the bill is there.
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            [f"{BILL_CANDIDATES}.id"],
            name=op.f("fk_bills_candidate_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_member_id"],
            ["members.id"],
            name=op.f("fk_bills_created_by_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bills")),
    )

    op.create_table(
        BILL_OCCURRENCES,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("bill_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("expected_amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("paid_transaction_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("skipped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("skipped_by_member_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "expected_amount_minor <> 0",
            name=op.f("ck_bill_occurrences_the_amount_is_not_nought"),
        ),
        sa.CheckConstraint(
            "(skipped_at IS NULL) = (skipped_by_member_id IS NULL)",
            name=op.f("ck_bill_occurrences_a_skip_is_one_act_of_one_member"),
        ),
        sa.ForeignKeyConstraint(
            ["bill_id"],
            [f"{BILLS}.id"],
            name=op.f("fk_bill_occurrences_bill_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["paid_transaction_id"],
            ["transactions.id"],
            name=op.f("fk_bill_occurrences_paid_transaction_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["skipped_by_member_id"],
            ["members.id"],
            name=op.f("fk_bill_occurrences_skipped_by_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bill_occurrences")),
        # `BIL-R16`: a bill falls due once on a date, so one date is one row.
        sa.UniqueConstraint(
            "bill_id", "due_date", name=op.f("uq_bill_occurrences_one_occurrence_a_date")
        ),
    )
    op.create_index("ix_bill_occurrences_bill_id", BILL_OCCURRENCES, ["bill_id"], unique=False)

    op.create_table(
        BILL_DISMISSALS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("merchant", sa.Text(), nullable=False),
        sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("cadence", sa.Text(), nullable=False),
        sa.Column("dismissed_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("restored_by_member_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("restored_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            f"btrim(merchant, {WHITESPACE}) <> ''",
            name=op.f("ck_bill_dismissals_the_merchant_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"cadence IN ({CADENCES})", name=op.f("ck_bill_dismissals_cadence_is_one_of_five")
        ),
        sa.CheckConstraint(
            "(restored_at IS NULL) = (restored_by_member_id IS NULL)",
            name=op.f("ck_bill_dismissals_a_restore_is_one_act_of_one_member"),
        ),
        sa.CheckConstraint(
            "restored_at IS NULL OR restored_at >= dismissed_at",
            name=op.f("ck_bill_dismissals_a_restore_follows_its_dismissal"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_bill_dismissals_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_bill_dismissals_account_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["dismissed_by_member_id"],
            ["members.id"],
            name=op.f("fk_bill_dismissals_dismissed_by_member_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["restored_by_member_id"],
            ["members.id"],
            name=op.f("fk_bill_dismissals_restored_by_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bill_dismissals")),
        # `BIL-R12`: one dismissal per merchant, account and cadence, so dismissing again moves
        # the row.
        sa.UniqueConstraint(
            "household_id",
            "merchant",
            "account_id",
            "cadence",
            name=op.f("uq_bill_dismissals_one_dismissal_per_group"),
        ),
    )

    op.create_table(
        BILL_PRICE_HISTORY,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("bill_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("previous_amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("new_amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("changed_on", sa.Date(), nullable=False),
        sa.Column("transaction_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_by_member_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.CheckConstraint(
            "previous_amount_minor <> 0",
            name=op.f("ck_bill_price_history_the_previous_amount_is_not_nought"),
        ),
        sa.CheckConstraint(
            "new_amount_minor <> 0",
            name=op.f("ck_bill_price_history_the_new_amount_is_not_nought"),
        ),
        sa.CheckConstraint(
            "(accepted_at IS NULL) = (accepted_by_member_id IS NULL)",
            name=op.f("ck_bill_price_history_an_acceptance_is_one_act_of_one_member"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_bill_price_history_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["bill_id"],
            [f"{BILLS}.id"],
            name=op.f("fk_bill_price_history_bill_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name=op.f("fk_bill_price_history_transaction_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["accepted_by_member_id"],
            ["members.id"],
            name=op.f("fk_bill_price_history_accepted_by_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bill_price_history")),
    )
    op.create_index("ix_bill_price_history_bill_id", BILL_PRICE_HISTORY, ["bill_id"], unique=False)


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
