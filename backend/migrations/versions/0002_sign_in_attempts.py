"""Sign-in attempts: the failures `IDN-R35` counts.

Revision ID: 0002_sign_in_attempts
Revises: 0001_household_and_identity
Create Date: 2026-11-29

The identity area's seventh table, and the first revision after the one slice 1.2 wrote. `IDN-R35`
counts five failed sign-ins for one login name, and five from one client address, inside a
fifteen-minute window, and a count has to be taken from somewhere: this is where a failure is
written, with the name as it was typed, the address it came from, and the instant it happened.

Nothing here refers to `members`. A failure on a login name that belongs to nobody is still a
failure, and `S32`'s lockout is five of exactly those from one address, so the table names no member
and holds no foreign key. The household is not named either: there is one, and
`uq_households_one_household` is what keeps it single (`IDN-R04`).

Slice 1.2's progress note said this revision was coming: the plan's list for that slice named
neither these counters nor `IDN-R31`'s reset asks, so 1.4 and 1.7 add their own.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0002_sign_in_attempts"
down_revision: str | None = "0001_household_and_identity"
branch_labels: str | None = None
depends_on: str | None = None

SIGN_IN_ATTEMPTS = "sign_in_attempts"


def upgrade() -> None:
    """The table, its two shape checks, and the two indexes the lockout is counted with.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies
    the naming convention of `spendle.identity.adapters.tables` to a name that is already final.
    """
    op.create_table(
        SIGN_IN_ATTEMPTS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("login_key", sa.Text(), nullable=False),
        sa.Column("client_address", sa.Text(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "btrim(login_key) <> ''", name=op.f("ck_sign_in_attempts_login_key_is_not_blank")
        ),
        sa.CheckConstraint(
            "btrim(client_address) <> ''",
            name=op.f("ck_sign_in_attempts_client_address_is_not_blank"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sign_in_attempts")),
    )
    op.create_index(
        op.f("ix_sign_in_attempts_login_key_at"), SIGN_IN_ATTEMPTS, ["login_key", "at"]
    )
    op.create_index(
        op.f("ix_sign_in_attempts_client_address_at"),
        SIGN_IN_ATTEMPTS,
        ["client_address", "at"],
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
