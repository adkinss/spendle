"""Connections, what they report, and the record of each run: slice 3.4's three tables.

Revision ID: 0008_connections_and_sync
Revises: 0007_a_row_remembers_its_import
Create Date: 2026-11-30

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/sync/adapters/tables.py`, and
`backend/tests/integration/sync/test_schema.py` writes its rows through that metadata against a
database this revision built, so the two drift apart only if a test says so.

Three of the constraints are the reason this slice exists, and none of them is something Alembic's
autogenerate would have written:

- `ck_connections_a_removed_connection_holds_no_credential`, which is what makes "disconnecting
  deletes the stored credential in the same transaction" (`SYN-R12`) a fact of the row: the state
  and the presence of the ciphertext are one statement, so a commit that marked a connection removed
  and left its credential behind would not be a state the database could hold.
- `uq_sync_runs_one_run_in_progress_per_connection`, a partial unique index over the runs that have
  not ended, which is `SYN-R27`: a second sync for a connection while one is running is unstoreable
  rather than merely refused by code that remembered to look.
- `uq_connection_accounts_one_reported_account_per_linked_account`, the partial unique index that
  makes one reported account map to exactly one Spendle account (`SYN-R18`).

The keys to `households`, `members` and `accounts` leave this area, exactly as `0004` records: one
area's metadata may not import another's, so the migration writes them by hand and
`FOREIGN_KEYS` in `spendle/sync/adapters/tables.py` is the list the schema test reads back.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0008_connections_and_sync"
down_revision: str | None = "0007_a_row_remembers_its_import"
branch_labels: str | None = None
depends_on: str | None = None

CONNECTIONS = "connections"
CONNECTION_ACCOUNTS = "connection_accounts"
SYNC_RUNS = "sync_runs"

# The words the checks allow, written out as a snapshot of the schema's history must be.
STATES = "'ACTIVE', 'NEEDS_ATTENTION', 'PAYMENT_DUE', 'NEEDS_REATTACH', 'DISCONNECTED'"
OUTCOMES = (
    "'SUCCEEDED', 'PAYMENT_REQUIRED', 'CREDENTIAL_REFUSED', 'REFUSED', 'UNAVAILABLE', 'UNREADABLE'"
)
MAPPING_STATES = "'UNMAPPED', 'MAPPED', 'IGNORED'"
RUN_OUTCOMES = "'SUCCEEDED', 'FAILED'"
NAME_MAX = 64
# What counts as blank, exactly as `spendle.sync.adapters.tables` defines it.
WHITESPACE = "E' \\t\\n\\r\\f'"


def upgrade() -> None:
    """The three tables, their checks and their indexes.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies
    the naming convention of `spendle.sync.adapters.tables` to a name that is already final.
    """
    op.create_table(
        CONNECTIONS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        # `SYN-R09`, `SYN-R12`: the one place the credential is kept, encrypted; NULL once removed.
        sa.Column("encrypted_access_url", sa.Text(), nullable=True),
        sa.Column("state", sa.Text(), nullable=False, server_default=sa.text("'ACTIVE'")),
        sa.Column("created_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_successful_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_attempt_outcome", sa.Text(), nullable=True),
        sa.CheckConstraint(
            f"name = btrim(name, {WHITESPACE}) AND char_length(name) BETWEEN 1 AND {NAME_MAX}",
            name=op.f("ck_connections_name_shape"),
        ),
        sa.CheckConstraint(
            f"state IN ({STATES})", name=op.f("ck_connections_state_is_one_of_five")
        ),
        sa.CheckConstraint(
            f"last_attempt_outcome IS NULL OR last_attempt_outcome IN ({OUTCOMES})",
            name=op.f("ck_connections_an_attempt_outcome_is_one_of_six"),
        ),
        sa.CheckConstraint(
            "(last_attempt_at IS NULL) = (last_attempt_outcome IS NULL)",
            name=op.f("ck_connections_an_attempt_carries_its_time_and_its_outcome"),
        ),
        sa.CheckConstraint(
            f"encrypted_access_url IS NULL OR btrim(encrypted_access_url, {WHITESPACE}) <> ''",
            name=op.f("ck_connections_a_stored_credential_is_not_blank"),
        ),
        sa.CheckConstraint(
            "(state = 'DISCONNECTED') = (encrypted_access_url IS NULL)",
            name=op.f("ck_connections_a_removed_connection_holds_no_credential"),
        ),
        # The keys that leave this area, which the application's metadata cannot hold.
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_connections_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_member_id"],
            ["members.id"],
            name=op.f("fk_connections_created_by_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_connections")),
    )

    op.create_table(
        CONNECTION_ACCOUNTS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("connection_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("source_account_id", sa.Text(), nullable=False),
        sa.Column("conn_id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("currency", sa.Text(), nullable=False),
        sa.Column("spendle_account_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("state", sa.Text(), nullable=False, server_default=sa.text("'UNMAPPED'")),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"btrim(source_account_id, {WHITESPACE}) <> ''",
            name=op.f("ck_connection_accounts_source_account_id_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"btrim(currency, {WHITESPACE}) <> ''",
            name=op.f("ck_connection_accounts_currency_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"state IN ({MAPPING_STATES})",
            name=op.f("ck_connection_accounts_state_is_one_of_three"),
        ),
        sa.CheckConstraint(
            "(state = 'MAPPED') = (spendle_account_id IS NOT NULL)",
            name=op.f("ck_connection_accounts_a_mapped_account_names_the_account_it_feeds"),
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            [f"{CONNECTIONS}.id"],
            name=op.f("fk_connection_accounts_connection_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["spendle_account_id"],
            ["accounts.id"],
            name=op.f("fk_connection_accounts_spendle_account_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_connection_accounts")),
        sa.UniqueConstraint(
            "connection_id",
            "source_account_id",
            name=op.f("uq_connection_accounts_one_reported_account_is_one_source_account"),
        ),
    )
    op.create_index(
        op.f("uq_connection_accounts_one_reported_account_per_linked_account"),
        CONNECTION_ACCOUNTS,
        ["spendle_account_id"],
        unique=True,
        postgresql_where=sa.text("spendle_account_id IS NOT NULL"),
    )

    op.create_table(
        SYNC_RUNS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("connection_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("outcome", sa.Text(), nullable=True),
        sa.Column("transactions_added", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "transactions_updated", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "transactions_duplicate", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "transactions_rejected", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("snapshots_written", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("error_text", sa.Text(), nullable=True),
        sa.CheckConstraint(
            f"outcome IS NULL OR outcome IN ({RUN_OUTCOMES})",
            name=op.f("ck_sync_runs_outcome_is_one"),
        ),
        sa.CheckConstraint(
            "ended_at IS NULL OR ended_at >= started_at",
            name=op.f("ck_sync_runs_a_run_ends_after_it_starts"),
        ),
        sa.CheckConstraint(
            "(outcome IS NULL) = (ended_at IS NULL)",
            name=op.f("ck_sync_runs_an_outcome_and_an_end_travel_together"),
        ),
        sa.CheckConstraint(
            "transactions_added >= 0 AND transactions_updated >= 0"
            " AND transactions_duplicate >= 0 AND transactions_rejected >= 0"
            " AND snapshots_written >= 0",
            name=op.f("ck_sync_runs_a_run_counts_nothing_negative"),
        ),
        sa.CheckConstraint(
            f"error_text IS NULL OR btrim(error_text, {WHITESPACE}) <> ''",
            name=op.f("ck_sync_runs_an_error_text_is_not_blank"),
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            [f"{CONNECTIONS}.id"],
            name=op.f("fk_sync_runs_connection_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sync_runs")),
    )
    # `SYN-R27`: at most one run in progress per connection, so a second is unstoreable.
    op.create_index(
        op.f("uq_sync_runs_one_run_in_progress_per_connection"),
        SYNC_RUNS,
        ["connection_id"],
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL"),
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
