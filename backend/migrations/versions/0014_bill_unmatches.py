"""Bills: the pairs a member has unmatched, and the key that makes one row one answer.

Revision ID: 0014_bill_unmatches Revises: 0013_bills Create Date: 2026-12-02

Slice 5.4 is matching a payment to a due date, and `BIL-R26` gives a member the other answer:
unlink a transaction from a date by hand. `BIL-R27` is what that has to mean afterwards — the
transaction is not matched to *that bill* again — so the refusal is a fact about a pair, and this
is the table it lives in. It is the sixth table of `specs/005-bills.md` and the only one slice 5.4
adds.

Two columns point at other areas' rows — the bill and the transaction — so the keys are written
here rather than in `spendle.bills.adapters.tables`, exactly as `0013` wrote the five tables' keys
and for the same reason: an area's metadata may not name another area's table.
`uq_bill_unmatches_one_ refusal_per_pair` is the one rule this table holds as a constraint: a
member who unlinks a pair, links it again (`BIL-R26`'s other half, slice 5.6) and unlinks it once
more records that pair again rather than a second refusal, so "is this pair unmatched?" is one
row's answer rather than a list's — the shape `uq_bill_dismissals_one_dismissal_per_group` has
over a group.

Every key is `ON DELETE RESTRICT`. `ACC-R20`'s delete is a marker rather than a removal, so a row
a member unmatched stays where they left it; a bill the row names cannot go while the refusal is
there, which is the same rule `fk_bills_candidate_id` holds for a candidate.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0014_bill_unmatches"
down_revision: str | None = "0013_bills"
branch_labels: str | None = None
depends_on: str | None = None

BILL_UNMATCHES = "bill_unmatches"


def upgrade() -> None:
    """The table, its key, its four foreign keys and the index the matching read uses.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies
    the naming convention of the metadata it is handed to a name that is already final.
    """
    op.create_table(
        BILL_UNMATCHES,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("bill_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("transaction_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("unmatched_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("unmatched_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_bill_unmatches_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["bill_id"],
            ["bills.id"],
            name=op.f("fk_bill_unmatches_bill_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name=op.f("fk_bill_unmatches_transaction_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["unmatched_by_member_id"],
            ["members.id"],
            name=op.f("fk_bill_unmatches_unmatched_by_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bill_unmatches")),
        # `BIL-R27`: one refusal per pair, so unlinking the same pair again moves the row.
        sa.UniqueConstraint(
            "bill_id",
            "transaction_id",
            name=op.f("uq_bill_unmatches_one_refusal_per_pair"),
        ),
    )
    op.create_index("ix_bill_unmatches_bill_id", BILL_UNMATCHES, ["bill_id"], unique=False)


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
