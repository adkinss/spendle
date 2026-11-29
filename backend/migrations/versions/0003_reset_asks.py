"""Reset asks and reset requests: the two halves of `IDN-R31`.

Revision ID: 0003_reset_asks
Revises: 0002_sign_in_attempts
Create Date: 2026-11-29

A member who cannot sign in asks for a reset without being signed in, and there is no email anywhere
(`D3`), so the ask has to be kept twice over in two different shapes:

- `reset_asks` is the *counter*: one row per ask, naming the address it came from and nothing else.
  Three an hour from one address is the limit, and the count must not be able to answer whether a
  login name exists — that is the promise the identical answer makes — so this table names no
  member, exactly as `sign_in_attempts` names none for `IDN-R35`.
- `reset_requests` is the *state*: one pending row per member, which is what every active Owner sees
  and what an Owner turns into a link. It names the member, because the Owner's screen shows which
  member asked and when.

Slice 1.2's progress note said this revision was coming: the plan's list for that slice named
neither `IDN-R35`'s counters nor `IDN-R31`'s asks, so 1.4 and 1.7 add their own.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0003_reset_asks"
down_revision: str | None = "0002_sign_in_attempts"
branch_labels: str | None = None
depends_on: str | None = None

RESET_ASKS = "reset_asks"
RESET_REQUESTS = "reset_requests"


def upgrade() -> None:
    """The two tables, their shape checks, and the two indexes that answer the two questions.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies
    the naming convention of `spendle.identity.adapters.tables` to a name that is already final.
    """
    op.create_table(
        RESET_ASKS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("client_address", sa.Text(), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "btrim(client_address) <> ''",
            name=op.f("ck_reset_asks_client_address_is_not_blank"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reset_asks")),
    )
    op.create_index(
        op.f("ix_reset_asks_client_address_requested_at"),
        RESET_ASKS,
        ["client_address", "requested_at"],
    )

    op.create_table(
        RESET_REQUESTS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fulfilled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "fulfilled_at IS NULL OR fulfilled_at >= requested_at",
            name=op.f("ck_reset_requests_a_request_is_answered_after_it_is_made"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_reset_requests_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["member_id"],
            ["members.id"],
            name=op.f("fk_reset_requests_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reset_requests")),
    )
    # One pending request per member: a partial unique index, so an answered one leaves the member
    # free to ask again while a second unanswered one cannot be stored at all.
    op.create_index(
        op.f("uq_reset_requests_one_pending_request_for_a_member"),
        RESET_REQUESTS,
        ["member_id"],
        unique=True,
        postgresql_where=sa.text("fulfilled_at IS NULL"),
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
