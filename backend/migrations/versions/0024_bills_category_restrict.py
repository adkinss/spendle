"""The category a bill names: the key refuses a delete the move did not take with it (`CAT-R08`).

Revision ID: 0024_bills_category_restrict
Revises: 0023_narration_answers
Create Date: 2026-12-08

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application.

**Why this exists.** `0013` created `fk_bills_category_id` as `ON DELETE SET NULL`, and said why:
at that point `CAT-R08` moved the transactions, the split parts and the rules that named a
category, and nothing in `004` or `005` said what a category's delete should do with a bill — a
bill is the fourth kind of row that can name one (`BIL-R10`), and the port the categories area
counted through knew nothing of this area's tables. The user answered the question on 2026-12-08,
choosing Reading A of `docs/amendments/005-bills-and-a-category-delete.md`: `CAT-R08` names bills
as well, so a delete moves them with everything else, counted and moved through
`spendle.categories.application.ports.CategorisedBills` — satisfied by this area's own
`SqlBillsForCategories`, over the deleting transaction's connection (`SPD-R26`).

The key therefore becomes `RESTRICT`, like every other key in this area. What that buys is the
failure being loud: with the move in place the ordinary delete never meets the key, so the only
way to reach it is a move a later change forgot, and a forgotten move is then a failed statement
rather than a category quietly vanishing off a bill. A bill may still carry no category
(`BIL-R10`); that is what the delete leaves when the member chooses uncategorized.

**`0013` is not edited.** `OPS-R08` refuses a downgrade, so a change of behaviour is an upgrade that
drops the key and creates it again, which is what this revision does. Nothing else about the table
moves: no column, no index and no row.
"""

from __future__ import annotations

from alembic import op

revision: str = "0024_bills_category_restrict"
down_revision: str | None = "0023_narration_answers"
branch_labels: str | None = None
depends_on: str | None = None

BILLS = "bills"
CATEGORIES = "categories"
THE_KEY = "fk_bills_category_id"


def upgrade() -> None:
    """`CAT-R08`: the key a category delete is held by, as every other key in this area is."""
    op.drop_constraint(THE_KEY, BILLS, type_="foreignkey")
    op.create_foreign_key(
        THE_KEY,
        BILLS,
        CATEGORIES,
        ["category_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
