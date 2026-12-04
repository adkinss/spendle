"""The insights area's four tables, and the constraints that make its rules impossible to break.

`PLAN.md` section 3 puts the SQLAlchemy tables in the area's adapters layer. Slice 7.2 asks for the
three of `specs/007-insights.md` — the findings of `INS-R01`, the rows they rest on (`INS-R02`) and
the state each member gives one (`INS-R22`) — and five of that spec's rules belong to the schema
rather than to a function in Python, so they are held here:

- **`INS-R01`** with `SPD-R19`, one insight per household per deduplication key: the unique key over
  those two, which is what makes a run that reaches the same finding again write *that row* rather
  than a second one.
- **`INS-R02`**, an evidence row that names one of three kinds, carries a reference that resolves
  and a label a member reads, and carries a date exactly when it names a transaction: section 2
  makes evidence a transaction's id with its date and amount, a bill's id with its amount, or the
  months an average covers.
- **`INS-R04`**, an estimate that is a positive figure with the period it is for: never one without
  the other, never nought and never a cost, because an estimate is money a member has not spent
  (`SPD-R23`) and never a minus (`SPD-R03`).
- **`INS-R22`** with `INS-R24`, one state per member per insight, carrying the time it was set, the
  fingerprint of the evidence it was set against (`INS-R23`) and — for a snooze — a window that is
  after the moment it was set and at most ninety days later.
- **`INS-R12`**, a withdrawal that is a time written on the row rather than a deletion: the evidence
  and the states point at the insight with a key that refuses a delete, so the record of the act a
  member took cannot be taken out from under them.

Slice 7.4g3 adds the fourth — the engine's own runs (`INS-R09`, `INS-R10`) — and with it the
sixth rule the schema holds rather than a function: a run records one row per rule, under one of
`INS-R06`'s six names, carrying the words a rule failed with where it failed and nothing at all
where it did not.

**Open is the absence of a state row.** `INS-R22` names three states, and the two a member takes an
act to reach are the two this table holds: a row is what a dismissal or a snooze leaves, and an
insight nobody has acted on is open. That is the same answer as storing a third word, because
`INS-R23` and `INS-R24` return an insight to open by moving that row or by letting its window pass,
and neither needs a row to exist first. Slice 7.4 reads a member's list that way.

**The keys that leave this area are the migration's.** These tables point at `households` and
`members` (the identity area): a `ForeignKey` to another area's metadata cannot be resolved without
importing that area, which the layering rule of `PLAN.md` section 3 forbids
(`tests/unit/test_layering.py`). Those columns are declared here without a key, and `FOREIGN_KEYS`
below is the list the migration creates; the schema test reads the same keys back from PostgreSQL,
so a missing or a stray one fails the suite rather than a read trusting it.

The migration is the schema's history and this module is the application's view of it, so the tables
are written twice. `tests/integration/insights/test_schema.py` writes its rows through this metadata
against a database the migration built, and fails loudly the moment the two disagree.
"""

from __future__ import annotations

import sqlalchemy as sa

from spendle.insights.domain.insight import (
    Confidence,
    EstimatePeriod,
    EvidenceKind,
    RuleName,
    Severity,
)
from spendle.insights.domain.states import STORED_STATES, THE_MOST_DAYS_OF_A_SNOOZE

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)

# The words the checks allow, taken from `007`'s own lists rather than written again: `INS-R06`'s
# six rules, `INS-R01`'s three severities and three confidences, `INS-R02`'s three kinds of row and
# `INS-R04`'s two periods.
RULE_IN = ", ".join(f"'{rule.value}'" for rule in RuleName)
SEVERITY_IN = ", ".join(f"'{severity.value}'" for severity in Severity)
CONFIDENCE_IN = ", ".join(f"'{confidence.value}'" for confidence in Confidence)
KIND_IN = ", ".join(f"'{kind.value}'" for kind in EvidenceKind)
PERIOD_IN = ", ".join(f"'{period.value}'" for period in EstimatePeriod)
#: `INS-R22`: the two states a member reaches by an act, which are the only two a row holds — taken
#: from the domain's own `State` rather than written here again, so the three words live in one
#: place.
STATES = tuple(one.value for one in STORED_STATES)
STATE_IN = ", ".join(f"'{state}'" for state in STATES)
# What counts as blank, for the reason `0004` records: PostgreSQL's `btrim` trims spaces alone, and
# the domain strips every kind of whitespace, so a check written against spaces alone would store an
# explanation of a tab.
WHITESPACE = "E' \\t\\n\\r\\f'"
#: `INS-R24`: a snooze's window is at most ninety days, in seconds so the check is the same whatever
#: the zone does to a day's length. The number is the domain's `THE_MOST_DAYS_OF_A_SNOOZE`'s, read
#: here rather than written again, so the rule and this constraint cannot come apart.
MOST_SNOOZE_SECONDS = THE_MOST_DAYS_OF_A_SNOOZE * 24 * 60 * 60


def not_blank(column: str) -> str:
    """A check that a column holds more than whitespace."""
    return f"btrim({column}, {WHITESPACE}) <> ''"


#: `(table, column, the column it points at, on delete)`: every key these tables themselves carry.
#:
#: All five are `RESTRICT`: an insight is withdrawn and kept rather than removed (`INS-R12`), a
#: member is deactivated rather than deleted, and the household goes only when everything in it
#: does — the record of a run included (`INS-R10`). The ones over another area's tables cannot
#: appear as `ForeignKey`s in this module (see the docstring above), so the migration writes them
#: and this list is what the schema test checks the database against.
FOREIGN_KEYS: tuple[tuple[str, str, str, str], ...] = (
    ("insights", "household_id", "households.id", "RESTRICT"),
    ("insight_evidence", "insight_id", "insights.id", "RESTRICT"),
    ("insight_states", "insight_id", "insights.id", "RESTRICT"),
    ("insight_states", "member_id", "members.id", "RESTRICT"),
    ("insight_runs", "household_id", "households.id", "RESTRICT"),
)

# `INS-R01`: one finding, with every fact the requirement names — its rule, its two words, the
# measure its confidence came from, its sentence, its estimate with the period it is for, its key,
# the fingerprint of its evidence, and the instants a read and a later run lean on.
insights = sa.Table(
    "insights",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("rule", sa.Text, nullable=False),
    sa.Column("severity", sa.Text, nullable=False),
    sa.Column("confidence", sa.Text, nullable=False),
    # `INS-R05`: how sure the rule is, and what that came from, which `INS-R31` prints beside it.
    sa.Column("confidence_measure", sa.Text, nullable=False),
    sa.Column("explanation", sa.Text, nullable=False),
    # `INS-R04`, `INS-R18`: a saving a month, or a single payment; both columns or neither.
    sa.Column("estimate_minor", sa.BigInteger, nullable=True),
    sa.Column("estimate_period", sa.Text, nullable=True),
    # `INS-R01` with `SPD-R19`: the stable identity of the finding, and the half of its uniqueness
    # that is not the household.
    sa.Column("dedup_key", sa.Text, nullable=False),
    # `INS-R11`: the rows the finding was raised against, which is how the next run tells one whose
    # evidence has changed from one that has not moved.
    sa.Column("evidence_fingerprint", sa.Text, nullable=False),
    sa.Column("raised_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    # `INS-R12`: the finding stopped being true, and the row is kept rather than deleted.
    sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint(f"rule IN ({RULE_IN})", name="rule_is_one_of_six"),
    sa.CheckConstraint(f"severity IN ({SEVERITY_IN})", name="severity_is_one_of_three"),
    sa.CheckConstraint(f"confidence IN ({CONFIDENCE_IN})", name="confidence_is_one_of_three"),
    sa.CheckConstraint(not_blank("confidence_measure"), name="the_measure_is_not_blank"),
    sa.CheckConstraint(not_blank("explanation"), name="the_explanation_is_not_blank"),
    sa.CheckConstraint(not_blank("dedup_key"), name="the_key_is_not_blank"),
    sa.CheckConstraint(not_blank("evidence_fingerprint"), name="the_fingerprint_is_not_blank"),
    sa.CheckConstraint(
        "estimate_minor IS NULL OR estimate_minor > 0", name="an_estimate_is_a_saving"
    ),
    sa.CheckConstraint(
        f"estimate_period IS NULL OR estimate_period IN ({PERIOD_IN})",
        name="the_period_is_one_of_two",
    ),
    sa.CheckConstraint(
        "(estimate_minor IS NULL) = (estimate_period IS NULL)", name="an_estimate_has_its_period"
    ),
    sa.CheckConstraint("updated_at >= raised_at", name="the_update_follows_the_raising"),
    sa.CheckConstraint(
        "withdrawn_at IS NULL OR withdrawn_at >= raised_at",
        name="the_withdrawal_follows_the_raising",
    ),
    # `INS-R01` with `SPD-R19`: one insight per household per deduplication key.
    sa.UniqueConstraint("household_id", "dedup_key", name="one_insight_per_key"),
)

# `INS-R02`: one row the finding rests on. It is resolved by its reference and read by its label,
# its amount is signed as it is stored (`SPD-R03`), and its date is there exactly when the row it
# names is a transaction. Slices 7.3 and 7.4 write and read it.
insight_evidence = sa.Table(
    "insight_evidence",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("insight_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("kind", sa.Text, nullable=False),
    # What a read resolves the row by: a transaction's or a bill's id, and a month as `2026-09`.
    sa.Column("reference", sa.Text, nullable=False),
    # How the row is named to a person, which is what a sentence and the evidence page print.
    sa.Column("label", sa.Text, nullable=False),
    sa.Column("amount_minor", sa.BigInteger, nullable=False),
    sa.Column("on_date", sa.Date, nullable=True),
    sa.CheckConstraint(f"kind IN ({KIND_IN})", name="kind_is_one_of_three"),
    sa.CheckConstraint(
        "(kind = 'TRANSACTION') = (on_date IS NOT NULL)", name="a_transaction_carries_its_date"
    ),
    sa.CheckConstraint(not_blank("reference"), name="the_reference_resolves"),
    sa.CheckConstraint(not_blank("label"), name="the_label_is_not_blank"),
    # `INS-R02`: one row per insight per kind and reference, however often a rule re-reads it.
    sa.UniqueConstraint("insight_id", "kind", "reference", name="one_row_per_reference"),
)

# `INS-R22`: one member's act on one insight. Open is no row at all (see the docstring above), so
# the two words here are the two a member reaches by dismissing or snoozing; the reason is the words
# they gave where they gave any, the window is the snooze's own, and the fingerprint is the evidence
# they acted against, which is what `INS-R23` reads to bring a finding back.
insight_states = sa.Table(
    "insight_states",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("insight_id", sa.Uuid(as_uuid=False), nullable=False),
    # `INS-R22`, `INS-R25`: the member whose state this is, which is the one who set it — an act
    # here is a preference about their own view rather than a change to the finding.
    sa.Column("member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("state", sa.Text, nullable=False),
    sa.Column("reason", sa.Text, nullable=True),
    sa.Column("set_at", sa.DateTime(timezone=True), nullable=False),
    # `INS-R24`: when the snooze expires, which only a snooze has.
    sa.Column("snoozed_until", sa.DateTime(timezone=True), nullable=True),
    # `INS-R23`: the finding's evidence as it was when the member acted, so evidence that has moved
    # since is a finding that is open again.
    sa.Column("evidence_fingerprint", sa.Text, nullable=False),
    sa.CheckConstraint(f"state IN ({STATE_IN})", name="state_is_one_of_two"),
    sa.CheckConstraint(
        "(state = 'SNOOZED') = (snoozed_until IS NOT NULL)", name="a_snooze_carries_its_window"
    ),
    sa.CheckConstraint(
        "snoozed_until IS NULL OR (snoozed_until > set_at"
        f" AND EXTRACT(EPOCH FROM (snoozed_until - set_at)) <= {MOST_SNOOZE_SECONDS})",
        name="a_snooze_is_at_most_ninety_days",
    ),
    sa.CheckConstraint(f"reason IS NULL OR {not_blank('reason')}", name="a_reason_is_not_blank"),
    sa.CheckConstraint(not_blank("evidence_fingerprint"), name="the_fingerprint_is_not_blank"),
    # `INS-R22`: one state per member per insight, so a member who acts twice has one row.
    sa.UniqueConstraint("insight_id", "member_id", name="one_state_per_member"),
)

# `INS-R26`, `INS-R28`: a member's own states are read for every list and every count, and the
# unique key above is over the insight first.
sa.Index("ix_insight_states_member_id", insight_states.c.member_id)

# `INS-R10` with `INS-R09`: one rule's report of one run of the engine. A row is the record that the
# rule was asked and what came of asking it — the words it failed with, where it failed — and the
# instant the run happened, which is what "once a day" is decided from: the day's job reads this
# household's newest row (`spendle.insights.domain.the_day`).
insight_runs = sa.Table(
    "insight_runs",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("rule", sa.Text, nullable=False),
    sa.Column("ran_at", sa.DateTime(timezone=True), nullable=False),
    # `INS-R10`: a rule that failed, carrying the words it failed with — or nothing at all for a
    # rule that ran and had nothing to say, so one column answers "it ran" and "how it went" both.
    sa.Column("failure", sa.Text, nullable=True),
    sa.CheckConstraint(f"rule IN ({RULE_IN})", name="rule_is_one_of_six"),
    sa.CheckConstraint(f"failure IS NULL OR {not_blank('failure')}", name="a_failure_is_not_blank"),
)

# `INS-R09`: the one read is a household's newest report, once a pass — the household for the
# filter and the instant for the answer.
sa.Index("ix_insight_runs_household_id_ran_at", insight_runs.c.household_id, insight_runs.c.ran_at)
