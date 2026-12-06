"""The narration's settings and the record each call leaves: `LLM-R03`, `LLM-R24` (slice 10.2).

Revision ID: 0022_narration
Revises: 0021_a_household_log_detail
Create Date: 2026-12-06

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application.

**Why this exists.** `LLM-R03` makes the base URL, the model name, the API key and a daily limit
settings an Owner changes, and `D31` puts them in the database with the environment's own values as
the seed a new household starts with. Until this revision they existed only as `.env.example` lines,
which is a deployer's value rather than an Owner's. `LLM-R10` makes the limit something the *server*
enforces, so the count it is enforced by has to live somewhere too: `LLM-R24` already asks for a
record of each call, and that is what the second table is.

- **`narration_settings`** — one row per household, keyed by the household, because `LLM-R01`'s
  switch is one per household and `IDN-R04` gives this instance one household.
  - `enabled`, boolean, not null, defaulting to false: `LLM-R01`'s switch, off in every new install.
  - `base_url` and `model`, text, not null, defaulting to the empty string: empty is what "not set
    yet" is, which is how a household that has never changed a setting is read (`D31`).
  - `api_key_encrypted`, text, nullable: `LLM-R08`'s ciphertext, written by the cipher of
    `shared/adapters/encryption.py`, and NULL until an Owner saves a key.
  - `daily_limit`, integer, not null, defaulting to 20: `LLM-R03`'s default, with a check that it is
    at least one, because a limit of zero is another way of saying off and the switch already
    says it.
  - Two more checks: narration cannot be `enabled` with no base URL or no model — `LLM-R06` reaches
    a provider through both — and the address and the model are stored trimmed, as the rules
    leave them.
- **`narration_calls`** — one row per call: the instant, the household, the member the narration was
  built for, the model, the two token counts where the provider reported any, the outcome, the
  reason where there is one, and a fingerprint of the payload. `LLM-R24` says the row holds
  **neither the payload nor the narration**, and that is a fact of this table rather than of a
  writer: there is no column for either. The three outcomes are `SUCCEEDED`, `DISCARDED` and
  `FAILED` — the words the approved `calls.html` draws — and the counts are never negative.

**The keys to other areas' tables.** Both tables point at `households`, and a call record points at
`members`; `ON DELETE RESTRICT`, like the sync area's, because neither a household nor a member is
something the application deletes. `spendle.narration.adapters.tables` declares the same three in
`FOREIGN_KEYS`, and `tests/integration/narration/test_schema.py` reads them back from PostgreSQL.

**The application may read both tables and may not rewrite the record.** The grants of the migration
step give the application's role every right on every table and then take `UPDATE` and `DELETE` off
the record of what a call came to, beside the trail (`IDN-R52`), the ledger (`OPS-R07`) and the
worker's own runs (`OPS-R15`): a record of a call is the instance's history, and the application
that is being observed is not the thing that edits it. The settings table is an Owner's to change
and is granted like any other.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0022_narration"
down_revision: str | None = "0021_a_household_log_detail"
branch_labels: str | None = None
depends_on: str | None = None

SETTINGS = "narration_settings"
CALLS = "narration_calls"
HOUSEHOLDS = "households"
MEMBERS = "members"
#: `LLM-R03`: the daily limit a household starts with, which is `.env.example`'s `LLM_DAILY_LIMIT`.
DEFAULT_DAILY_LIMIT = 20
#: `LLM-R24`: the three words a call's outcome may be, written out here because a migration is a
#: snapshot and does not import the application.
THE_THREE_OUTCOMES = ("SUCCEEDED", "DISCARDED", "FAILED")
OUTCOME_IN = ", ".join(f"'{outcome}'" for outcome in THE_THREE_OUTCOMES)
# What counts as blank, for the reason `0004` records: PostgreSQL's `btrim` trims spaces alone.
WHITESPACE = "E' \\\\t\\\\n\\\\r\\\\f'"


def upgrade() -> None:
    """`LLM-R03`, `LLM-R24`: the narration's settings, and the record each call leaves."""
    op.create_table(
        SETTINGS,
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("base_url", sa.Text, nullable=False, server_default=sa.text("''")),
        sa.Column("model", sa.Text, nullable=False, server_default=sa.text("''")),
        sa.Column("api_key_encrypted", sa.Text, nullable=True),
        sa.Column(
            "daily_limit",
            sa.Integer,
            nullable=False,
            server_default=sa.text(str(DEFAULT_DAILY_LIMIT)),
        ),
        sa.PrimaryKeyConstraint("household_id", name=op.f("pk_narration_settings")),
        sa.ForeignKeyConstraint(
            ["household_id"],
            [f"{HOUSEHOLDS}.id"],
            name=op.f("fk_narration_settings_household_id"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "daily_limit >= 1", name=op.f("ck_narration_settings_the_limit_is_at_least_one")
        ),
        sa.CheckConstraint(
            "NOT enabled OR (base_url <> '' AND model <> '')",
            name=op.f("ck_narration_settings_turning_it_on_needs_an_address_and_a_model"),
        ),
        sa.CheckConstraint(
            f"btrim(base_url, {WHITESPACE}) = base_url",
            name=op.f("ck_narration_settings_a_base_url_is_stored_trimmed"),
        ),
        sa.CheckConstraint(
            f"btrim(model, {WHITESPACE}) = model",
            name=op.f("ck_narration_settings_a_model_name_is_stored_trimmed"),
        ),
        sa.CheckConstraint(
            f"api_key_encrypted IS NULL OR btrim(api_key_encrypted, {WHITESPACE}) <> ''",
            name=op.f("ck_narration_settings_a_stored_key_is_not_blank"),
        ),
    )
    op.create_table(
        CALLS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True),
        sa.Column("completion_tokens", sa.Integer(), nullable=True),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("payload_fingerprint", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_narration_calls")),
        sa.ForeignKeyConstraint(
            ["household_id"],
            [f"{HOUSEHOLDS}.id"],
            name=op.f("fk_narration_calls_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["member_id"],
            [f"{MEMBERS}.id"],
            name=op.f("fk_narration_calls_member_id"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"outcome IN ({OUTCOME_IN})",
            name=op.f("ck_narration_calls_the_outcome_is_one_of_three"),
        ),
        sa.CheckConstraint(
            f"btrim(model, {WHITESPACE}) <> ''",
            name=op.f("ck_narration_calls_the_model_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"btrim(payload_fingerprint, {WHITESPACE}) <> ''",
            name=op.f("ck_narration_calls_the_fingerprint_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"reason IS NULL OR btrim(reason, {WHITESPACE}) <> ''",
            name=op.f("ck_narration_calls_a_reason_is_not_blank"),
        ),
        sa.CheckConstraint(
            "(prompt_tokens IS NULL OR prompt_tokens >= 0)"
            " AND (completion_tokens IS NULL OR completion_tokens >= 0)",
            name=op.f("ck_narration_calls_a_call_counts_nothing_negative"),
        ),
    )
    # `LLM-R10`, `LLM-R24`: the day's count is a household's window, and the records are listed by
    # time, so both reads are served by the household and the instant together.
    op.create_index(
        op.f("ix_narration_calls_household_id_at"),
        CALLS,
        ["household_id", "at"],
        unique=False,
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
