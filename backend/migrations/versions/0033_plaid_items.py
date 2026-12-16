"""A Plaid connection holds its Item's id and its cursor: `PLD-R07`, `PLD-R09`.

Revision ID: 0033_plaid_items
Revises: 0032_plaid_service_and_keys
Create Date: 2026-12-16

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/sync/adapters/tables.py`, and
`backend/tests/integration/sync/test_schema.py` writes its rows through that metadata against a
database this revision built.

**Why a table and not two columns of `connections`.** The Item's id and the cursor belong to the
Plaid service alone (`SYN-R53`). A column on `connections` would be NULL for every SimpleFIN, PayPal
and Venmo row and would need a check that says so; a table of its own has a row for exactly the
connections that have an Item, and the connection is its primary key. The key cascades, because
abandoning a staged connection deletes the row it points at (`SYN-R08`).

No row is touched, and a downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0033_plaid_items"
down_revision: str | None = "0032_plaid_service_and_keys"
branch_labels: str | None = None
depends_on: str | None = None

PLAID_ITEMS = "plaid_items"
#: The characters a trimmed value may not be made of, as the other revisions write it.
WHITESPACE = "E' \\t\\n\\r\\f'"


def upgrade() -> None:
    """`PLD-R07`: the table, with the checks that make a blank Item or cursor unstoreable."""
    op.create_table(
        PLAID_ITEMS,
        sa.Column("connection_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("item_id", sa.Text(), nullable=False),
        sa.Column("cursor", sa.Text(), nullable=True),
        sa.CheckConstraint(
            f"btrim(item_id, {WHITESPACE}) <> ''",
            name=op.f("ck_plaid_items_item_id_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"cursor IS NULL OR btrim(cursor, {WHITESPACE}) <> ''",
            name=op.f("ck_plaid_items_a_cursor_is_not_blank"),
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["connections.id"],
            name=op.f("fk_plaid_items_connection_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("connection_id", name=op.f("pk_plaid_items")),
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
