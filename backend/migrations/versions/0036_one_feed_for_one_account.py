"""One feed for one account: the switch-over date of a mapping and the run's count of it.

Revision ID: 0036_one_feed_for_one_account
Revises: 0035_plaid_outcomes
Create Date: 2026-12-16

This is the schema's history, so it is a snapshot: it is never edited once it has been applied. The
application's view of the same schema is `spendle/sync/adapters/tables.py`, and
`tests/integration/sync/test_schema.py` holds the two together.

Two changes, both of `SYN-R62`:

- `connection_accounts` gains `switch_over_date` and `switched_from_connection_id`, both optional,
  because only a mapping made onto an existing account or by a moved feed records them. A check
  makes them a fact of a mapping: an unmapped or ignored row holds neither.
- `sync_runs` gains `before_the_switch`, a count that is zero for every run already stored.

`SYN-R59`'s unique index over the account a mapping names is already the schema's
(`uq_connection_accounts_one_reported_account_per_linked_account`, written for `SYN-R18`), so this
revision adds none: a second mapping onto a fed account is unstoreable already.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0036_one_feed_for_one_account"
down_revision: str | None = "0035_plaid_outcomes"
branch_labels: str | None = None
depends_on: str | None = None

CONNECTION_ACCOUNTS = "connection_accounts"
SYNC_RUNS = "sync_runs"


def upgrade() -> None:
    """`SYN-R62`: the date a feed switched on, who fed before it, and the count of rows it left out."""
    op.add_column(CONNECTION_ACCOUNTS, sa.Column("switch_over_date", sa.Date(), nullable=True))
    op.add_column(
        CONNECTION_ACCOUNTS,
        sa.Column("switched_from_connection_id", sa.Uuid(as_uuid=False), nullable=True),
    )
    op.create_check_constraint(
        op.f("ck_connection_accounts_a_switch_over_belongs_to_a_mapping"),
        CONNECTION_ACCOUNTS,
        "(switch_over_date IS NULL AND switched_from_connection_id IS NULL) OR state = 'MAPPED'",
    )
    op.add_column(
        SYNC_RUNS,
        sa.Column("before_the_switch", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.create_check_constraint(
        op.f("ck_sync_runs_the_switch_count_is_not_negative"),
        SYNC_RUNS,
        "before_the_switch >= 0",
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
