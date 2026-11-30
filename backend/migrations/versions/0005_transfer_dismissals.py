"""The dismissal of a suggested transfer pair: slice 2.5's one new table.

Revision ID: 0005_transfer_dismissals
Revises: 0004_accounts_and_transactions
Create Date: 2026-11-29

`ACC-R30` says the system suggests a transfer link and that a suggestion is accepted or dismissed by
a member. Accepting it is the link `ACC-R27` already makes, and `0004` holds the table for that. A
*dismissal* had nowhere to live until this revision: it is not a link (nothing is linked), not a
delete and not a flag on either transaction, because it is a fact about the **pair**. So the answer
a member gives is stored as the pair, the member and the instant, and a suggestion is offered only
for a pair no member has answered about.

The table is written the same way its neighbours are: the pair is unique whichever way round it is
written down, through an index over `least`/`greatest`, and the two ends must be two different
transactions, which is a check because it can be read from the row. The keys to `households` and
`members` leave this area, exactly as `0004` records: the household a dismissal belongs to is the one
behind its two transactions, and `dismissed_by_member_id` names a member without carrying a key to
the identity area's table.

A downgrade is refused (`OPS-R08`), as every revision in this chain is.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0005_transfer_dismissals"
down_revision: str | None = "0004_accounts_and_transactions"
branch_labels: str | None = None
depends_on: str | None = None

TRANSFER_DISMISSALS = "transfer_dismissals"
TRANSACTIONS = "transactions"


def upgrade() -> None:
    """Create the dismissal table of `ACC-R30`."""
    op.create_table(
        TRANSFER_DISMISSALS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("transaction_a_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("transaction_b_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("dismissed_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "transaction_a_id <> transaction_b_id",
            name=op.f("ck_transfer_dismissals_a_dismissal_is_about_two_transactions"),
        ),
        sa.ForeignKeyConstraint(
            ["transaction_a_id"],
            [f"{TRANSACTIONS}.id"],
            name=op.f("fk_transfer_dismissals_transaction_a_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_b_id"],
            [f"{TRANSACTIONS}.id"],
            name=op.f("fk_transfer_dismissals_transaction_b_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transfer_dismissals")),
    )
    # One pair, one answer, whichever way round the pair was written down.
    op.create_index(
        op.f("uq_transfer_dismissals_the_pair"),
        TRANSFER_DISMISSALS,
        [
            sa.text("least(transaction_a_id, transaction_b_id)"),
            sa.text("greatest(transaction_a_id, transaction_b_id)"),
        ],
        unique=True,
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
