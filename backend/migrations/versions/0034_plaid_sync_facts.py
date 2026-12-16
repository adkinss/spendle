"""What a Plaid sync keeps: the account's facts, the run's two counts and a row's bank mark.

Revision ID: 0034_plaid_sync_facts
Revises: 0033_plaid_items
Create Date: 2026-12-16

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/sync/adapters/tables.py` and
`spendle/accounts/adapters/tables.py`, and the integration tests write their rows through that
metadata against a database this revision built.

Three changes, and each is one requirement of `specs/016-plaid.md` or `specs/002`:

- `connection_accounts` gains `institution`, `mask`, `kind` and `subtype` (`PLD-R12`), all
  optional, because only Plaid gives them and every row stored before this revision has none.
- `sync_runs` gains `changed_at_bank` and `withdrawn_at_bank` (`PLD-R16`), counts that default to
  zero for every run already stored, with a check that neither is negative.
- `transactions` gains `bank_mark` and `bank_marked_at` (`ACC-R18`, `ACC-R80`, the amendment of
  2026-12-16): `CHANGED` or `WITHDRAWN` and the time a sync saw it. The two travel together, and
  only a row of origin `SYNC` has a mark.

No row is touched, and a downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0034_plaid_sync_facts"
down_revision: str | None = "0033_plaid_items"
branch_labels: str | None = None
depends_on: str | None = None

CONNECTION_ACCOUNTS = "connection_accounts"
SYNC_RUNS = "sync_runs"
TRANSACTIONS = "transactions"
#: `ACC-R80`: the two words a mark may be, written out as a snapshot of the schema's history must be.
MARKS = "'CHANGED', 'WITHDRAWN'"


def upgrade() -> None:
    """`PLD-R12`, `PLD-R16`, `ACC-R80`: the columns, and the checks that keep them honest."""
    for column in ("institution", "mask", "kind", "subtype"):
        op.add_column(CONNECTION_ACCOUNTS, sa.Column(column, sa.Text(), nullable=True))
    for column in ("changed_at_bank", "withdrawn_at_bank"):
        op.add_column(
            SYNC_RUNS,
            sa.Column(column, sa.Integer(), nullable=False, server_default=sa.text("0")),
        )
    op.create_check_constraint(
        op.f("ck_sync_runs_a_bank_count_is_not_negative"),
        SYNC_RUNS,
        "changed_at_bank >= 0 AND withdrawn_at_bank >= 0",
    )
    op.add_column(TRANSACTIONS, sa.Column("bank_mark", sa.Text(), nullable=True))
    op.add_column(
        TRANSACTIONS, sa.Column("bank_marked_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_check_constraint(
        op.f("ck_transactions_bank_mark_is_one_of_two"),
        TRANSACTIONS,
        f"bank_mark IS NULL OR bank_mark IN ({MARKS})",
    )
    op.create_check_constraint(
        op.f("ck_transactions_a_mark_and_its_time_travel_together"),
        TRANSACTIONS,
        "(bank_mark IS NULL) = (bank_marked_at IS NULL)",
    )
    op.create_check_constraint(
        op.f("ck_transactions_only_a_synced_row_is_marked"),
        TRANSACTIONS,
        "bank_mark IS NULL OR origin = 'SYNC'",
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
