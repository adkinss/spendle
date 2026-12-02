"""A category remembers how it came to be set, and an application remembers what it changed.

Revision ID: 0012_category_source_and_changes
Revises: 0011_categories_and_rules
Create Date: 2026-12-02

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/accounts/adapters/tables.py` and
`spendle/categories/adapters/tables.py`, and the two areas' schema tests write their rows through
that metadata, against a database this revision built.

**`CAT-R36`, added to `004` on 2026-12-02 by the user's approval of
`docs/amendments/004-categories-a-member-set-it.md`.** `CAT-R17` says a rule never overwrites a
category a member has set and `CAT-R22` says an application of one skips those rows — and until this
revision nothing recorded which categories those were. `transactions.category_source` is that fact:
`MEMBER` when a member's own act set or changed the category (`ACC-R22`), `RULE` when a rule did
(`CAT-R16`, `CAT-R20`), `REVIEWED` when a member left the row uncategorized on purpose (`CAT-R27`,
which slice 4.5 writes), and nothing at all while nothing has set one. Two checks hold the value to
the three words and to the category it describes.

**The rows already stored are treated as a member's.** A category a row carries was written either
by a member or by a rule of slice 4.3, and which one it was is not recoverable from the row.
`MEMBER` is the safe reading of the two: a rule may then not overwrite it, which is the answer that
cannot destroy something a member chose; a row that a rule really did categorize stays as it is
until a member acts.

**`rule_application_changes`** is the second half, and it is what makes `CAT-R21`'s undo one act:
the rows an application changed, with the category each had before and the instant it was undone.
The trail records the act too — the rule, the count and the member, which is what `CAT-R20` asks for
— but the trail cannot be the undo's source, because `IDN-R53` lets only an `ACTIVE` Owner read it.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0012_category_source_and_changes"
down_revision: str | None = "0011_categories_and_rules"
branch_labels: str | None = None
depends_on: str | None = None

TRANSACTIONS = "transactions"
CHANGES = "rule_application_changes"

#: `CAT-R36`: the three ways a category comes to be set, written out as a snapshot must be.
SOURCES = "'MEMBER', 'RULE', 'REVIEWED'"
#: `CAT-R36`: `MEMBER` and `RULE` come with a category and `REVIEWED` comes without one. Written
#: with `IS NULL` and not as an equality of two booleans, because a check that is unknown for a null
#: is a check that passes: an absence of any source is allowed with or without a category.
SOURCE_MATCHES_CATEGORY = (
    "(category_source IS NULL)"
    " OR (category_source IN ('MEMBER', 'RULE') AND category_id IS NOT NULL)"
    " OR (category_source = 'REVIEWED' AND category_id IS NULL)"
)

#: `CAT-R36` read over the rows already stored: a category a row carries was written by a member or
#: by a rule of slice 4.3, and which one is not recoverable from the row. `MEMBER` is the safe
#: reading — a rule may then not overwrite it (`CAT-R17`) — so written out as the one statement this
#: revision runs against the table, rather than built from a string.
BACKFILL = "UPDATE transactions SET category_source = 'MEMBER' WHERE category_id IS NOT NULL"


def upgrade() -> None:
    """The column and its two checks, the rows already stored, and the table the undo reads.

    The checks come after the backfill on purpose: the column's rule is very nearly `NOT NULL` by
    consequence, and writing the existing rows first means the check is added to a table that
    already obeys it. The names are wrapped in `op.f` for the reason slice 1.2 recorded — without it
    Alembic applies the naming convention of the application's metadata to a name that is already
    final.
    """
    op.add_column(TRANSACTIONS, sa.Column("category_source", sa.Text(), nullable=True))
    op.execute(sa.text(BACKFILL))
    op.create_check_constraint(
        op.f("ck_transactions_category_source_is_one_of_three"),
        TRANSACTIONS,
        f"category_source IS NULL OR category_source IN ({SOURCES})",
    )
    op.create_check_constraint(
        op.f("ck_transactions_a_category_source_carries_its_category"),
        TRANSACTIONS,
        SOURCE_MATCHES_CATEGORY,
    )

    op.create_table(
        CHANGES,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        # `CAT-R20`: one act is one id, minted by the act rather than derived from the instant it
        # happened, so the undo names the application it is undoing.
        sa.Column("application_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        # `CAT-R12`: the rule that was applied, and `CAT-R12` again for the category it assigns.
        sa.Column("rule_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("category_id", sa.Uuid(as_uuid=False), nullable=False),
        # `CAT-R21`: what the row carried before, which is nothing for a row no rule had
        # categorized.
        sa.Column("previous_category_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("transaction_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("applied_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=False),
        # `CAT-R21`: the instant the undo happened, or nothing while the application still stands.
        sa.Column("undone_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "undone_at IS NULL OR undone_at >= applied_at",
            name=op.f("ck_rule_application_changes_an_undo_follows_its_application"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_rule_application_changes_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["rule_id"],
            ["category_rules.id"],
            name=op.f("fk_rule_application_changes_rule_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name=op.f("fk_rule_application_changes_transaction_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_rule_application_changes_category_id"),
            ondelete="RESTRICT",
        ),
        # `CAT-R21`: the undo restores this category, so the row it names may not be deleted while
        # one of these names it — the same reason `CAT-R08` gives a transaction's category a key.
        sa.ForeignKeyConstraint(
            ["previous_category_id"],
            ["categories.id"],
            name=op.f("fk_rule_application_changes_previous_category_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["applied_by_member_id"],
            ["members.id"],
            name=op.f("fk_rule_application_changes_applied_by_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rule_application_changes")),
        # `SPD-R19`: one act over one row is one row of this table, however often it is asked — a
        # second write of one application cannot record the same change twice.
        sa.UniqueConstraint(
            "application_id",
            "transaction_id",
            name=op.f("uq_rule_application_changes_one_row_per_transaction"),
        ),
    )
    op.create_index(
        op.f("ix_rule_application_changes_application_id"),
        CHANGES,
        ["application_id"],
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
