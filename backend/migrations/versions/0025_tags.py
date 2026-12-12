"""Tags, and the tags a transaction carries: the two tables of slice 16.3.

Revision ID: 0025_tags Revises: 0024_bills_category_restrict Create Date: 2026-12-10

This is the schema's history, so it is a snapshot: it is never edited once it has been applied,
and the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/tags/adapters/tables.py`, and
`backend/tests/integration/tags/test_schema.py` writes its rows through that metadata, against a
database this revision built, so the two drift apart only if a test says so.

**`tags` is the household's own set** (`TAG-R01`). Four of `013`'s rules are the reason it
exists, and none of them is something Alembic's autogenerate would have written:

- `uq_tags_the_name_of_a_household`, over a generated key, which makes a name unique in the
  household without regard to case (`TAG-R02`) — and the key spans every scope, so a global tag
  holds a name against a category's tag, because the set is one set (`TAG-R13`);
- `ck_tags_name_shape`, which is `TAG-R02`'s alphabet and length as one pattern over the whole
  name, so a space, a full stop or a newline cannot be stored whatever writes it;
- `ck_tags_color_comes_from_the_palette`, which is `TAG-R03`'s eight slots and nothing else;
- `fk_tags_category_id`, which refuses the delete of a category a tag still names. `TAG-R18`'s
  act is to move the tags tied to a category to the delete's target, or to make them global when
  the target is uncategorized, and *then* to remove the category, in one commit (`SPD-R26`).
  `RESTRICT` is what makes a forgotten move a failed statement rather than a category quietly
  taking its tags with it — and every transaction carrying one would lose it.

**`transaction_tags` is the join** (`TAG-R09`): which tags a transaction carries, and when each
was put there. The pair is its primary key, so a transaction carries a tag at most once whatever
writes it (`SPD-R19`), and `added_at` is the order the pills are drawn in (`TAG-S11`).
`fk_transaction_tags_tag_id` is `RESTRICT` for the same reason as the category's key above:
`TAG-R08`'s delete removes the rows that carry the tag and then the tag itself, in one commit,
so a delete that forgot the removal fails loudly instead of quietly vanishing from transactions
nobody counted (`SPD-R25`).

**The two counts are the acts'.** `TAG-R05`'s two hundred tags and `TAG-R09`'s twenty to a
transaction are refused by the code — `check_room_for_another` in the domain, and the read slice
16.5 writes — because the checklist for slice 16.3 names two constraints. `CAT-R04`'s count is a
deferred constraint trigger, and either of these could be one; that is a revision of its own.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0025_tags"
down_revision: str | None = "0024_bills_category_restrict"
branch_labels: str | None = None
depends_on: str | None = None

TAGS = "tags"
TRANSACTION_TAGS = "transaction_tags"
HOUSEHOLDS = "households"
CATEGORIES = "categories"
TRANSACTIONS = "transactions"

# The words the checks allow, written out as a snapshot of the schema's history must be.
# `TAG-R03`'s palette is the eight slots of the approved token sheet, which `CAT-R05` names as
# well.
COLORS = "'chart-1', 'chart-2', 'chart-3', 'chart-4', 'chart-5', 'chart-6', 'chart-7', 'chart-8'"
#: `TAG-R02`: the four kinds of character a name may hold, and the length of one.
ALPHABET = "A-Za-z0-9_-"
NAME_SHAPE = f"name ~ '^[{ALPHABET}]{{1,30}}$'"


def upgrade() -> None:
    """The two tables, their checks and keys, and the index a tag's delete reads through.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic
    applies the naming convention of `spendle.tags.adapters.tables` to a name that is already
    final.
    """
    op.create_table(
        TAGS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("name_key", sa.Text(), sa.Computed("lower(name)", persisted=True)),
        sa.Column("category_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("color", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(NAME_SHAPE, name=op.f("ck_tags_name_shape")),
        sa.CheckConstraint(
            f"color IN ({COLORS})", name=op.f("ck_tags_color_comes_from_the_palette")
        ),
        # The key to the household, which the application's metadata cannot hold.
        sa.ForeignKeyConstraint(
            ["household_id"],
            [f"{HOUSEHOLDS}.id"],
            name=op.f("fk_tags_household_id"),
            ondelete="RESTRICT",
        ),
        # `TAG-R18`: the tags are moved before the category goes, and this is what says so.
        sa.ForeignKeyConstraint(
            ["category_id"],
            [f"{CATEGORIES}.id"],
            name=op.f("fk_tags_category_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tags")),
        # `TAG-R02`: one name per household, compared without regard to case and across every
        # scope.
        sa.UniqueConstraint(
            "household_id", "name_key", name=op.f("uq_tags_the_name_of_a_household")
        ),
    )

    op.create_table(
        TRANSACTION_TAGS,
        sa.Column("transaction_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("tag_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        # `TAG-R08`: the rows are removed before the tag goes, and this is what says so.
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            [f"{TRANSACTIONS}.id"],
            name=op.f("fk_transaction_tags_transaction_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"],
            [f"{TAGS}.id"],
            name=op.f("fk_transaction_tags_tag_id"),
            ondelete="RESTRICT",
        ),
        # `TAG-R09`: the pair is the record, so a transaction carries a tag at most once.
        sa.PrimaryKeyConstraint("transaction_id", "tag_id", name=op.f("pk_transaction_tags")),
    )
    # `TAG-R08`: the count and the delete both read the rows by the tag, which the pair's key
    # does not serve: a transaction's tags are that key's first column, a tag's transactions its
    # second.
    op.create_index(op.f("ix_transaction_tags_tag_id"), TRANSACTION_TAGS, ["tag_id"], unique=False)


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
