"""Plaid is a fourth service, and a household holds one set of its keys: `SYN-R53`, `PLD-R01`.

Revision ID: 0032_plaid_service_and_keys
Revises: 0031_a_connection_can_be_venmo
Create Date: 2026-12-15

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/sync/adapters/tables.py`, and
`backend/tests/integration/sync/test_schema.py` writes its rows through that metadata against a
database this revision built, so the two drift apart only if a test says so.

**Why this exists.** Plaid is the fourth service a connection can be made with
(`specs/016-plaid.md`, `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`,
D73), and `0031` wrote the check that holds the column to the list this version knows as
`'SIMPLEFIN', 'PAYPAL', 'VENMO'`. A Plaid connection is unstoreable until the list holds it, so the
check is dropped and recreated with all four words: the same shape, the same name, one more value.

**A new table, `plaid_keys`.** The household's client ID and secret are one set for the whole
household (`PLD-R01`), so they are not a column of a connection. The household is the primary key,
which makes "at most one set" the row's own rule. The two values are one encrypted text
(`PLD-R02`); the time of the last check and the member who made it are what the Plaid page is told
(`PLD-R21`). Both keys to other areas' tables are written here and listed in
`spendle.sync.adapters.tables.FOREIGN_KEYS`, which the schema test reads back from PostgreSQL.

**The name is short on purpose.** `alembic_version.version_num` is a `varchar` of 32 (`OPS-R07`):
`0032_plaid_service_and_keys` is 27 characters.

No row is touched, and a downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0032_plaid_service_and_keys"
down_revision: str | None = "0031_a_connection_can_be_venmo"
branch_labels: str | None = None
depends_on: str | None = None

CONNECTIONS = "connections"
PLAID_KEYS = "plaid_keys"
#: `SYN-R53`: the services this version knows, written out as a snapshot of the schema's history
#: must be. The application's copy is `spendle.sync.domain.services`, and the recreated check is what
#: holds the two together: a service the domain does not hold cannot be stored.
SERVICES = "'SIMPLEFIN', 'PAYPAL', 'VENMO', 'PLAID'"
#: `SYN-R53`: the check this revision restates. Dropped and recreated rather than widened in place,
#: because a check constraint cannot be altered.
THE_SERVICE_CHECK = "ck_connections_service_is_one_spendle_knows"
#: The characters a trimmed value may not be made of, as the other revisions write it.
WHITESPACE = "E' \\t\\n\\r\\f'"


def upgrade() -> None:
    """`SYN-R53`: the list restated to hold four services, and the household's keys' table.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies
    the naming convention of `spendle.sync.adapters.tables` to a name that is already final.
    """
    op.drop_constraint(op.f(THE_SERVICE_CHECK), CONNECTIONS, type_="check")
    op.create_check_constraint(op.f(THE_SERVICE_CHECK), CONNECTIONS, f"service IN ({SERVICES})")
    op.create_table(
        PLAID_KEYS,
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("encrypted_keys", sa.Text(), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("checked_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.CheckConstraint(
            f"btrim(encrypted_keys, {WHITESPACE}) <> ''",
            name=op.f("ck_plaid_keys_stored_keys_are_not_blank"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_plaid_keys_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["checked_by_member_id"],
            ["members.id"],
            name=op.f("fk_plaid_keys_checked_by_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("household_id", name=op.f("pk_plaid_keys")),
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
