"""Where an imported row came from: `ACC-R48`'s two columns on `transactions`, added by slice 2.8.

Revision ID: 0007_a_row_remembers_its_import
Revises: 0006_a_category_excludes_a_split
Create Date: 2026-11-30

`ACC-R48` says an import records its origin as `IMPORT` with the file's name and the importing
member, and `ACC-S46` reads those facts back off every row it stored. The origin already had a
column; the file and the member had none, and `store` writes both, so this revision adds them.
`0004` built the table and `0006` is the last revision to touch it, which is why this is the fourth
small one rather than a change to the table's first version: a migration that has run somewhere is
history.

The key to `members` is created here rather than declared on the table, for the reason `tables.py`
records: `members` belongs to the identity area, and a `ForeignKey` to it cannot appear in this
area's metadata without importing that area, which the layering rule forbids. `FOREIGN_KEYS` in that
module names it, and the schema test reads it back from PostgreSQL.

Three checks come with the columns, and they are the half of `ACC-R48` the schema can hold — facts
about one row. A file's name belongs to an imported row and to no other; the name and the member
travel together, because a row that names the file but not who imported it answers half a question;
and neither is ever blank, so no row says it came from a file with no name. What the schema cannot
say is that an *imported* row has one: that is the importing use case's, and
`tests/integration/accounts/test_csv_import.py` reads each stored row back to prove it.

A downgrade is refused (`OPS-R08`), as every revision in this chain is.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0007_a_row_remembers_its_import"
down_revision: str | None = "0006_a_category_excludes_a_split"
branch_labels: str | None = None
depends_on: str | None = None

# What counts as blank, exactly as `tables.py` defines it: `btrim` on its own trims spaces, and a
# file's name of a tab is no name at all.
WHITESPACE = "E' \\t\\n\\r\\f'"


def upgrade() -> None:
    """`ACC-R48`: the two facts an imported row carries about where it came from."""
    op.add_column("transactions", sa.Column("import_file_name", sa.Text(), nullable=True))
    op.add_column(
        "transactions", sa.Column("imported_by_member_id", sa.Uuid(as_uuid=False), nullable=True)
    )
    op.create_check_constraint(
        op.f("ck_transactions_a_file_name_comes_from_an_import"),
        "transactions",
        "import_file_name IS NULL OR origin = 'IMPORT'",
    )
    op.create_check_constraint(
        op.f("ck_transactions_import_file_name_is_not_blank"),
        "transactions",
        f"import_file_name IS NULL OR btrim(import_file_name, {WHITESPACE}) <> ''",
    )
    op.create_check_constraint(
        op.f("ck_transactions_an_import_names_its_file_and_its_importer"),
        "transactions",
        "(import_file_name IS NULL) = (imported_by_member_id IS NULL)",
    )
    op.create_foreign_key(
        op.f("fk_transactions_imported_by_member_id"),
        "transactions",
        "members",
        ["imported_by_member_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
