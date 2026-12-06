"""The narration area's own tables, as the application sees them (`PLAN.md` section 3).

Two tables, from slice 10.2's revision, and each holds a rule the schema keeps rather than a rule in
Python:

- **`narration_settings`** (`LLM-R01`, `LLM-R03`): one row per household — the switch, the base URL,
  the model, the daily limit and the key's ciphertext, and nothing else. The switch is off in a new
  install (`enabled` defaults to false), the limit is at least one (a limit of zero is another way
  of saying off, and the switch already says it), and narration cannot be *on* with no base URL or
  no model: `LLM-R06` reaches a provider through both, so a row claiming otherwise is a row the
  application could only fail to honour.
- **`narration_calls`** (`LLM-R24`, `LLM-R25`): the record one call leaves — its time, the member,
  the model, the token counts, the outcome, the reason where there is one, and a fingerprint of the
  payload. **Neither the payload nor the narration has a column**, which is what makes `LLM-R24`'s
  second half true by construction rather than by a writer remembering.

**The keys that leave this area are the migration's.** Both tables point at `households`, and a call
record points at `members` — two other areas' tables. A `ForeignKey` to another area's metadata
cannot be resolved without importing that area, which the layering rule of `PLAN.md` section 3
forbids (`tests/unit/test_layering.py`), so those columns are declared here without a key and
`FOREIGN_KEYS` below is the list the migration creates. The schema test reads the same keys back
from PostgreSQL, so a missing or a stray one fails the suite rather than a route that trusted it.

The migration is the schema's history and this module is the application's view of it, so the tables
are written twice. `tests/integration/narration/test_schema.py` writes its rows through this
metadata against a database the migration built, and fails the moment the two disagree.
"""

from __future__ import annotations

import sqlalchemy as sa

from spendle.narration.domain.calls import CallOutcome
from spendle.narration.domain.settings import DEFAULT_DAILY_LIMIT

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)

#: `LLM-R24`: the three words a call's outcome may be, taken from the domain's own enum rather than
#: written here again, so the record's vocabulary lives in one place.
OUTCOME_IN = ", ".join(f"'{outcome.value}'" for outcome in CallOutcome)
#: What counts as blank: `btrim` on its own trims spaces, and the reasons a call failed with can
#: hold any whitespace (slice 2.2 found exactly that, and every area since writes the whitespace it
#: means).
WHITESPACE = "E' \\\\t\\\\n\\\\r\\\\f'"


def not_blank(column: str) -> str:
    """A check that a column holds more than whitespace."""
    return f"btrim({column}, {WHITESPACE}) <> ''"


def is_trimmed(column: str) -> str:
    """A check that a column is stored as the rule left it, with no surrounding whitespace."""
    return f"btrim({column}, {WHITESPACE}) = {column}"


#: `(table, column, the column it points at, on delete)`: every key the tables themselves carry. The
#: three over `households` and `members` cannot appear as `ForeignKey`s in this module (see the
#: docstring above), so the migration writes them and this list is what the schema test checks the
#: database against.
FOREIGN_KEYS: tuple[tuple[str, str, str, str], ...] = (
    ("narration_settings", "household_id", "households.id", "RESTRICT"),
    ("narration_calls", "household_id", "households.id", "RESTRICT"),
    ("narration_calls", "member_id", "members.id", "RESTRICT"),
    ("narration_answers", "household_id", "households.id", "RESTRICT"),
    ("narration_answers", "member_id", "members.id", "RESTRICT"),
)

# `LLM-R01`, `LLM-R03`: one row per household, written by the first change an Owner makes.
narration_settings = sa.Table(
    "narration_settings",
    metadata,
    sa.Column("household_id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.text("false")),
    sa.Column("base_url", sa.Text, nullable=False, server_default=sa.text("''")),
    sa.Column("model", sa.Text, nullable=False, server_default=sa.text("''")),
    # `LLM-R08`: the one place the key is kept, encrypted; NULL until an Owner saves one.
    sa.Column("api_key_encrypted", sa.Text, nullable=True),
    sa.Column(
        "daily_limit", sa.Integer, nullable=False, server_default=sa.text(str(DEFAULT_DAILY_LIMIT))
    ),
    # `LLM-R03`: a limit of zero is another way of saying off, and the switch already says it.
    sa.CheckConstraint("daily_limit >= 1", name="the_limit_is_at_least_one"),
    # `LLM-R06`: narration that is on with nothing to call is a feature the application cannot
    # honour.
    sa.CheckConstraint(
        "NOT enabled OR (base_url <> '' AND model <> '')",
        name="turning_it_on_needs_an_address_and_a_model",
    ),
    sa.CheckConstraint(is_trimmed("base_url"), name="a_base_url_is_stored_trimmed"),
    sa.CheckConstraint(is_trimmed("model"), name="a_model_name_is_stored_trimmed"),
    sa.CheckConstraint(
        f"api_key_encrypted IS NULL OR {not_blank('api_key_encrypted')}",
        name="a_stored_key_is_not_blank",
    ),
)

# `LLM-R24`, `LLM-R25`: one row per call, and the row holds neither the payload nor the narration.
narration_calls = sa.Table(
    "narration_calls",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    # `LLM-R17`, `LLM-R24`: the member the narration was built for, which is what a summary is
    # scoped by — a narration describes one member's own figures.
    sa.Column("member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("model", sa.Text, nullable=False),
    # `LLM-R24`: the counts the provider reported, or nothing when it reported none — a provider
    # that did not answer reports no usage at all, and "not reported" is not "none used".
    sa.Column("prompt_tokens", sa.Integer, nullable=True),
    sa.Column("completion_tokens", sa.Integer, nullable=True),
    sa.Column("outcome", sa.Text, nullable=False),
    # `LLM-R20`, `LLM-R25`: the sentence a discarded answer was thrown away for, or what a failed
    # call came to. A successful call has none.
    sa.Column("reason", sa.Text, nullable=True),
    # `LLM-R24`: a fingerprint of the payload, which is what makes what was sent reproducible and
    # readable later (`LLM-R15`) without keeping the body itself.
    sa.Column("payload_fingerprint", sa.Text, nullable=False),
    sa.CheckConstraint(f"outcome IN ({OUTCOME_IN})", name="the_outcome_is_one_of_three"),
    sa.CheckConstraint(f"{not_blank('model')}", name="the_model_is_not_blank"),
    sa.CheckConstraint(f"{not_blank('payload_fingerprint')}", name="the_fingerprint_is_not_blank"),
    sa.CheckConstraint(f"reason IS NULL OR {not_blank('reason')}", name="a_reason_is_not_blank"),
    sa.CheckConstraint(
        "(prompt_tokens IS NULL OR prompt_tokens >= 0)"
        " AND (completion_tokens IS NULL OR completion_tokens >= 0)",
        name="a_call_counts_nothing_negative",
    ),
)

# `LLM-R18`, `LLM-R22`: one row per narration a member was given, which is what a reuse reads and
# what a member reads later. **The body is not here and the narration is not in the call record**:
# `LLM-R24` keeps the payload out of the record of a call, so what this table holds is the answer
# itself with the fingerprint of the body it came from — what was sent is reproducible without being
# kept (`LLM-R15`), and the row that says a call happened says nothing about what was in it.
narration_answers = sa.Table(
    "narration_answers",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    # `LLM-R17`, `LLM-R18`: the member the narration was made for, which is what a reuse and a read
    # are scoped by — an identical body for another member is another narration.
    sa.Column("member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("made_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("model", sa.Text, nullable=False),
    sa.Column("text", sa.Text, nullable=False),
    # `LLM-R24`: the counts the provider reported, or nothing when it reported none.
    sa.Column("prompt_tokens", sa.Integer, nullable=True),
    sa.Column("completion_tokens", sa.Integer, nullable=True),
    sa.Column("payload_fingerprint", sa.Text, nullable=False),
    sa.CheckConstraint(not_blank("text"), name="a_stored_narration_is_not_blank"),
    sa.CheckConstraint(not_blank("model"), name="the_model_is_not_blank"),
    sa.CheckConstraint(not_blank("payload_fingerprint"), name="the_fingerprint_is_not_blank"),
    sa.CheckConstraint(
        "(prompt_tokens IS NULL OR prompt_tokens >= 0)"
        " AND (completion_tokens IS NULL OR completion_tokens >= 0)",
        name="a_narration_counts_nothing_negative",
    ),
)

# `LLM-R10`, `LLM-R24`: the day's count is the household's own window, and the records are listed by
# time, so both reads are served by the household and the instant together.
sa.Index("ix_narration_calls_household_id_at", narration_calls.c.household_id, narration_calls.c.at)
# `LLM-R18`, `LLM-R22`: a reuse looks for one member's newest answer for one body, and a read looks
# for one member's newest answer at all, so both are served by the member and the instant together.
sa.Index(
    "ix_narration_answers_household_id_member_id_made_at",
    narration_answers.c.household_id,
    narration_answers.c.member_id,
    narration_answers.c.made_at,
)
