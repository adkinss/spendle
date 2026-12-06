"""The narration a member was given, kept so it can be reused: `LLM-R18`, `LLM-R22` (slice 10.4).

Revision ID: 0023_narration_answers
Revises: 0022_narration
Create Date: 2026-12-06

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application.

**Why this exists.** `LLM-R18` makes an identical request — the same figures, the same date and the
same member — reuse *a stored answer* for twenty-four hours rather than call the provider again, and
`LLM-R24` says the record each call leaves holds **neither the payload nor the narration**. A reuse
therefore needs the answer itself somewhere, and that somewhere is this table: what a call leaves is
a row of `narration_calls`, and what a member is given is a row here.

- **`narration_answers`** — one row per narration a member was given.
  - `id`, uuid, the primary key, minted by the use case from the clock (`SPD-R09`).
  - `household_id` and `member_id`: `LLM-R17` makes a narration the description of one member's
    figures, and `LLM-R18` makes a reuse the same member's, so both are what a read is scoped by.
  - `made_at`, timestamptz: when the answer was made, which is what `LLM-R22` shows a reader and
    what the twenty-four hour window of `LLM-R18` is measured from. A reuse keeps it rather than
    moving it.
  - `model`, text: the model that wrote it, which `LLM-R22` shows beside the time.
  - `text`, text: the narration itself. `LLM-R24` keeps it out of the call record; it is here, where
    the member it was made for reads it.
  - `prompt_tokens` and `completion_tokens`, integers, nullable: what the call cost, or nothing when
    the provider reported no usage — the same absence the call record makes.
  - `payload_fingerprint`, text: the SHA-256 of the body it was built from (`D34`, `LLM-R15`), which
    is what a reuse matches on and what makes the body reproducible without the body being kept.
  - Checks: the text, the model and the fingerprint are not blank, and neither count is negative.

**The keys to other areas' tables.** The table points at `households` and `members`; `ON DELETE
RESTRICT`, like the sync area's, because neither a household nor a member is something the
application deletes. `spendle.narration.adapters.tables` declares the same two in `FOREIGN_KEYS`,
and `tests/integration/narration/test_schema.py` reads them back from PostgreSQL.

**The application may read it and add to it, and may not rewrite it.** The grants of the migration
step give the application's role every right on every table and then take `UPDATE` and `DELETE` off
this one beside the trail (`IDN-R52`), the ledger (`OPS-R07`), the worker's own runs (`OPS-R15`) and
the record each call leaves (`LLM-R24`): a narration is what a provider said when it was asked, and
the application that showed it is not the thing that edits it.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0023_narration_answers"
down_revision: str | None = "0022_narration"
branch_labels: str | None = None
depends_on: str | None = None

ANSWERS = "narration_answers"


def upgrade() -> None:
    """`LLM-R18`, `LLM-R22`: the narration a member was given, which a reuse and a read answer."""
    op.create_table(
        ANSWERS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("made_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True),
        sa.Column("completion_tokens", sa.Integer(), nullable=True),
        sa.Column("payload_fingerprint", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_narration_answers")),
        sa.ForeignKeyConstraint(
            ["household_id"],
            [f"{HOUSEHOLDS}.id"],
            name=op.f("fk_narration_answers_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["member_id"],
            [f"{MEMBERS}.id"],
            name=op.f("fk_narration_answers_member_id"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"btrim(text, {WHITESPACE}) <> ''",
            name=op.f("ck_narration_answers_a_stored_narration_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"btrim(model, {WHITESPACE}) <> ''",
            name=op.f("ck_narration_answers_the_model_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"btrim(payload_fingerprint, {WHITESPACE}) <> ''",
            name=op.f("ck_narration_answers_the_fingerprint_is_not_blank"),
        ),
        sa.CheckConstraint(
            "(prompt_tokens IS NULL OR prompt_tokens >= 0)"
            " AND (completion_tokens IS NULL OR completion_tokens >= 0)",
            name=op.f("ck_narration_answers_a_narration_counts_nothing_negative"),
        ),
    )
    # `LLM-R18`, `LLM-R22`: a reuse looks for one member's newest answer for one body and a read
    # looks for one member's newest answer at all, so both are served by the member and the instant.
    op.create_index(
        op.f("ix_narration_answers_household_id_member_id_made_at"),
        ANSWERS,
        ["household_id", "member_id", "made_at"],
        unique=False,
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )


HOUSEHOLDS = "households"
MEMBERS = "members"
# What counts as blank, for the reason `0004` records: PostgreSQL's `btrim` trims spaces alone.
WHITESPACE = "E' \\\\\\\\t\\\\\\\\n\\\\\\\\r\\\\\\\\f'"
