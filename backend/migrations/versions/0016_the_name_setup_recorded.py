"""The name setup recorded for a category: `CAT-R37`, slice 7.3's small schema change.

Revision ID: 0016_the_name_setup_recorded
Revises: 0015_insights
Create Date: 2026-12-03

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/categories/adapters/tables.py`, and
`backend/tests/integration/categories/test_schema.py` writes its rows through that metadata, against
a database this revision built, so the two drift apart only if a test says so.

**Why this exists.** `INS-R20` reads spending in "the \"Fees\" category that setup created
(`CAT-R03`), tracked by that category's id so renaming it keeps the rule working", and until this
revision nothing recorded which row setup made as "Fees": the fourteen rows are ordinary, their ids
are minted from the clock, and setup's own audit record names only the household. The amendment the
user approved on 2026-12-03 — `docs/amendments/004-the-name-setup-recorded.md` — adds `CAT-R37`, and
this revision is what it costs:

- **`default_name`**, text and nullable: the name `CAT-R03` gave a row, which survives a rename. It
  is null for every category setup did not make, because `CAT-R37` says every other category records
  nothing — a member-made category has no name setup gave it.
- **a check on its shape**, the one `CAT-R02` holds a name to, written out here: a recorded name is
  not blank, is stored as it is compared, and is at most forty characters.
- **a partial unique index**, `uq_categories_the_name_setup_recorded`, over `(household_id,
  default_name)` where `default_name IS NOT NULL`, which makes the lookup `INS-R20` needs one answer
  rather than a list. Partial, so the null rows — every member-made category — do not collide.

Only setup writes the column (`spendle.categories.adapters.starting`), and only one read reads it
(`spendle.categories.adapters.defaults`), so which categories have a name setup gave them is a fact
about setup's own act rather than about any writer that happens to be passing.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0016_the_name_setup_recorded"
down_revision: str | None = "0015_insights"
branch_labels: str | None = None
depends_on: str | None = None

CATEGORIES = "categories"
# What counts as blank, for the reason `0004` records: PostgreSQL's `btrim` trims spaces alone, and
# the domain strips every kind of whitespace, so a check written against spaces alone would store a
# recorded name of a tab.
WHITESPACE = "E' \\t\\n\\r\\f'"
#: `CAT-R37`: one row per household per name setup gave, and nothing else.
THE_RECORDED_NAME_INDEX = "uq_categories_the_name_setup_recorded"


def upgrade() -> None:
    """The column, its shape, and the partial key over it (`CAT-R37`)."""
    op.add_column(CATEGORIES, sa.Column("default_name", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_categories_the_recorded_name_is_a_name"),
        CATEGORIES,
        "default_name IS NULL"
        f" OR (default_name = btrim(default_name, {WHITESPACE})"
        " AND char_length(default_name) BETWEEN 1 AND 40)",
    )
    # The other names are wrapped in `op.f` for the reason slice 1.2 recorded; this index's name is
    # given in full, so Alembic's convention cannot rewrite it into `ix_categories_...`.
    op.create_index(
        THE_RECORDED_NAME_INDEX,
        CATEGORIES,
        ["household_id", "default_name"],
        unique=True,
        postgresql_where=sa.text("default_name IS NOT NULL"),
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
