"""Household and identity: the six tables of slice 1.2.

Revision ID: 0001_household_and_identity
Revises:
Create Date: 2026-11-29

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/identity/adapters/tables.py`, and
`backend/tests/integration/identity/test_schema.py` writes its rows through that metadata against a
database this revision built, so the two drift apart only if a test says so.

Two of the constraints are the reason this slice exists, and neither is something Alembic's
autogenerate would have written:

- `uq_households_one_household`, a unique index over a constant expression, which is what makes a
  second household impossible (`IDN-R01`, `IDN-R04`);
- `members_keep_an_active_owner`, a deferred constraint trigger, which is what makes a household
  without an `ACTIVE` `OWNER` impossible (`IDN-R07`).

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0001_household_and_identity"
down_revision: str | None = None
branch_labels: str | None = None
depends_on: str | None = None

HOUSEHOLDS = "households"
MEMBERS = "members"
SESSIONS = "sessions"
INVITES = "invites"
RESETS = "resets"
AUDIT_EVENTS = "audit_events"

# `IDN-R07` as DDL. `id` is one string in both statements, so the function and the trigger cannot
# drift apart. The trigger is deferred, which is what lets ownership move inside one transaction.
KEEP_AN_ACTIVE_OWNER_FUNCTION = """
CREATE OR REPLACE FUNCTION spendle_keep_an_active_owner() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    home uuid := COALESCE(NEW.household_id, OLD.household_id);
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM members
        WHERE household_id = home AND role = 'OWNER' AND status = 'ACTIVE'
    ) THEN
        RAISE EXCEPTION 'a household keeps one active Owner (IDN-R07)'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END
$$
"""

KEEP_AN_ACTIVE_OWNER_TRIGGER = """
CREATE CONSTRAINT TRIGGER members_keep_an_active_owner
    AFTER INSERT OR UPDATE OR DELETE ON members
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION spendle_keep_an_active_owner()
"""


def upgrade() -> None:
    """The six tables, their constraints, and the trigger that holds `IDN-R07`.

    Every constraint name below is wrapped in `op.f`, which marks it as the final name. Without it
    Alembic applies the naming convention of `spendle.identity.adapters.tables`, and a name written
    out in full here came back doubled — `ck_sessions_ck_sessions_...` — so the same constraint had
    one name in a migrated database and another in one built from the metadata.
    """
    op.create_table(
        HOUSEHOLDS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("currency", sa.Text(), server_default=sa.text("'USD'"), nullable=False),
        sa.Column("time_zone", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("btrim(name) <> ''", name=op.f("ck_households_name_is_not_blank")),
        sa.CheckConstraint(
            "btrim(time_zone) <> ''", name=op.f("ck_households_time_zone_is_not_blank")
        ),
        sa.CheckConstraint("currency = 'USD'", name=op.f("ck_households_currency_is_usd")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_households")),
    )
    # `IDN-R01`, `IDN-R04`: one household per instance. A unique index over a constant expression
    # admits exactly one row, whatever the application tries.
    op.create_index(
        "uq_households_one_household",
        HOUSEHOLDS,
        [sa.literal_column("(true)")],
        unique=True,
    )

    op.create_table(
        MEMBERS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("login_name", sa.Text(), nullable=False),
        sa.Column("login_key", sa.Text(), sa.Computed("lower(login_name)", persisted=True)),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default=sa.text("'ACTIVE'"), nullable=False),
        sa.Column("time_zone", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "login_name ~ '^[A-Za-z0-9._-]{3,64}$'", name=op.f("ck_members_login_name_shape")
        ),
        sa.CheckConstraint(
            "btrim(display_name) <> ''", name=op.f("ck_members_display_name_is_not_blank")
        ),
        sa.CheckConstraint(
            "password_hash LIKE '$argon2id$%'", name=op.f("ck_members_password_is_an_argon2id_hash")
        ),
        sa.CheckConstraint(
            "role IN ('OWNER', 'MEMBER', 'VIEWER')", name=op.f("ck_members_role_is_one_of_three")
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'DEACTIVATED')", name=op.f("ck_members_status_is_one_of_two")
        ),
        sa.CheckConstraint(
            "(status = 'DEACTIVATED') = (deactivated_at IS NOT NULL)",
            name=op.f("ck_members_deactivation_and_its_time_agree"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            [f"{HOUSEHOLDS}.id"],
            name=op.f("fk_members_household_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_members")),
        sa.UniqueConstraint(
            "household_id", "login_key", name=op.f("uq_members_household_login_key")
        ),
    )

    op.create_table(
        SESSIONS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("csrf_hash", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "last_seen_at >= created_at", name=op.f("ck_sessions_a_use_is_not_before_creation")
        ),
        sa.CheckConstraint(
            "expires_at > created_at", name=op.f("ck_sessions_a_session_expires_after_it_is_made")
        ),
        sa.CheckConstraint(
            "expires_at <= created_at + interval '30 days'",
            name=op.f("ck_sessions_a_session_never_outlives_its_total_lifetime"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            [f"{HOUSEHOLDS}.id"],
            name=op.f("fk_sessions_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["member_id"],
            [f"{MEMBERS}.id"],
            name=op.f("fk_sessions_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_sessions_token_hash")),
    )

    op.create_table(
        INVITES,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("created_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("state", sa.Text(), server_default=sa.text("'PENDING'"), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "role IN ('MEMBER', 'VIEWER')", name=op.f("ck_invites_an_invitation_is_not_ownership")
        ),
        sa.CheckConstraint(
            "state IN ('PENDING', 'ACCEPTED', 'REVOKED', 'EXPIRED')",
            name=op.f("ck_invites_state_is_one_of_four"),
        ),
        sa.CheckConstraint(
            "(state = 'ACCEPTED') = (accepted_at IS NOT NULL)",
            name=op.f("ck_invites_acceptance_and_its_time_agree"),
        ),
        sa.CheckConstraint(
            "expires_at = created_at + interval '7 days'",
            name=op.f("ck_invites_an_invitation_expires_in_seven_days"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            [f"{HOUSEHOLDS}.id"],
            name=op.f("fk_invites_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_member_id"],
            [f"{MEMBERS}.id"],
            name=op.f("fk_invites_created_by_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invites")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_invites_token_hash")),
    )

    op.create_table(
        RESETS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("created_by_member_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "expires_at = created_at + interval '1 hour'",
            name=op.f("ck_resets_a_reset_expires_in_an_hour"),
        ),
        sa.CheckConstraint(
            "used_at IS NULL OR used_at >= created_at",
            name=op.f("ck_resets_a_reset_is_used_after_it_is_made"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            [f"{HOUSEHOLDS}.id"],
            name=op.f("fk_resets_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["member_id"], [f"{MEMBERS}.id"], name=op.f("fk_resets_member_id"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_member_id"],
            [f"{MEMBERS}.id"],
            name=op.f("fk_resets_created_by_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_resets")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_resets_token_hash")),
    )

    op.create_table(
        AUDIT_EVENTS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("acting_member_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("details", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.ForeignKeyConstraint(
            ["household_id"],
            [f"{HOUSEHOLDS}.id"],
            name=op.f("fk_audit_events_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["acting_member_id"],
            [f"{MEMBERS}.id"],
            name=op.f("fk_audit_events_acting_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_events")),
    )

    # `IDN-R07`: the function first, then the trigger that calls it. One statement each, because a
    # PostgreSQL driver sends one statement at a time.
    op.execute(KEEP_AN_ACTIVE_OWNER_FUNCTION)
    op.execute(KEEP_AN_ACTIVE_OWNER_TRIGGER)


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses.

    The refusal is deliberate rather than lazy. Reversing this revision would drop every member row,
    and a schema half-reversed is worse than one that is one revision behind: the operator is told
    to go forward, which is the supported way.
    """
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
