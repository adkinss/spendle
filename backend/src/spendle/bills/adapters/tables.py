"""The bills area's six tables, and the constraints that make its rules impossible to break.

`PLAN.md` section 3 puts the SQLAlchemy tables in the area's adapters layer. Slice 5.2 asks for
the five of `specs/005-bills.md` — the bills of `BIL-R10`, the occurrences of `BIL-R16`, the
candidates of `BIL-R07`, the dismissals of `BIL-R11` and `BIL-R12`, and the price history of
`BIL-R34` — and slice 5.4 adds the sixth, the pairs a member has unmatched (`BIL-R26`, `BIL-R27`).
Five of that spec's rules belong to the schema rather than to a rule in Python, so they are held
here:

- **`BIL-R07`**, one candidate per merchant, account and cadence: the unique key over those three,
  which is what makes a run that finds the same group again write *that row* rather than a second
  one.
- **`BIL-R12`**, one dismissal per merchant, account and cadence: the same key again, over the
  record of the member's no, so a group is away or it is not rather than away as often as it was
  dismissed.
- **`BIL-R10`, `BIL-R13`**, the words and the amounts a bill may hold: the kind and the state from
  the requirement's own lists, the cadence from `BIL-R02`'s five when it holds one at all, a
  description and a match text with something in them, an amount that is not nought, and a
  tolerance in the room `BIL-R23` allows.
- **`BIL-R16`**, one occurrence per bill per date: a bill that fell due twice on one day would be
  one date counted twice by the forecast and by the upcoming list (`BIL-R29`, `BIL-R33`).
- **`BIL-R27`**, one refusal per bill and transaction: a member who unlinks a pair, links it again
  and unlinks it once more records that pair again rather than a second refusal, so "is this pair
  unmatched?" is one row's answer.

**The keys that leave this area are the migration's.** These tables point at `households` and
`members` (the identity area), at `accounts` and `transactions` (the accounts area) and at
`categories` (`004`): a `ForeignKey` to another area's metadata cannot be resolved without
importing that area, which the layering rule of `PLAN.md` section 3 forbids
(`tests/unit/test_layering.py`). Those columns are declared here without a key, and `FOREIGN_KEYS`
below is the list the migration creates; the schema test reads the same keys back from PostgreSQL,
so a missing or a stray one fails the suite rather than an act trusting it.

**One key was this slice's open question, and it is `bills.category_id` — answered on 2026-12-08.**
`CAT-R08` moves the transactions, the split parts, the rules and the bills that name a category: the
fourth kind was added by the user's Reading A of
`docs/amendments/005-bills-and-a-category-delete.md`, so a category's delete moves a bill's category
with everything else. What counts and moves it is
`spendle.categories.application.ports.CategorisedBills`, satisfied by this area's own
`spendle.bills.adapters.categorised`. The key is therefore `ON DELETE RESTRICT`, like every other
key here: the ordinary delete never meets it, so the only way to reach it is a move a later change
forgot, and a forgotten move is then a failed statement rather than a category quietly vanishing off
a bill. A bill may still carry no category (`BIL-R10`) — that is what the delete leaves when the
member chooses uncategorized, and what `migration 0024` re-creates the key for.

The migration is the schema's history and this module is the application's view of it, so the
tables are written twice. `tests/integration/bills/test_schema.py` writes its rows through this
metadata against a database the migration built, and fails loudly the moment the two disagree.
"""

from __future__ import annotations

import sqlalchemy as sa

from spendle.bills.domain.bills import (
    DESCRIPTION_MAX_LENGTH,
    LEAST_AMOUNT_TOLERANCE_PERCENT,
    MATCH_TEXT_MAX_LENGTH,
    MOST_AMOUNT_TOLERANCE_PERCENT,
    BillKind,
    BillState,
)
from spendle.bills.domain.detection import SPACING

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)

KIND_IN = ", ".join(f"'{kind.value}'" for kind in BillKind)
STATE_IN = ", ".join(f"'{state.value}'" for state in BillState)
CADENCE_IN = ", ".join(f"'{cadence.value}'" for cadence in SPACING)
# What counts as blank, for the reason `0004` records: PostgreSQL's `btrim` trims spaces alone,
# and the domain strips every kind of whitespace, so a check written against spaces alone would
# store a description of a tab (slice 2.2's own note).
WHITESPACE = "E' \\t\\n\\r\\f'"


def not_blank(column: str) -> str:
    """A check that a column, when it holds anything at all, holds more than whitespace."""
    return f"btrim({column}, {WHITESPACE}) <> ''"


def text_shape(column: str, *, longest: int) -> str:
    """`BIL-R10`: a text stored as it will be compared, and no longer than the field allows."""
    return (
        f"{column} = btrim({column}, {WHITESPACE})"
        f" AND char_length({column}) BETWEEN 1 AND {longest}"
    )


#: `(table, column, the column it points at, on delete)`: every key these tables themselves carry.
#:
#: The ones over another area's tables cannot appear as `ForeignKey`s in this module (see the
#: docstring above), so the migration writes them and this list is what the schema test checks the
#: database against.
FOREIGN_KEYS: tuple[tuple[str, str, str, str], ...] = (
    ("bills", "household_id", "households.id", "RESTRICT"),
    # `BIL-R10`: an optional account. `ACC-R06` archives an account rather than deleting it, and
    # this key refusing the delete is the schema's half of that: a bill cannot outlive the account
    # it is on.
    ("bills", "account_id", "accounts.id", "RESTRICT"),
    # `CAT-R08`, `BIL-R10`: an optional category, and `RESTRICT` like every other key here since the
    # user's Reading A of 2026-12-08 — a category's delete moves the bills that name it, so a move a
    # later change forgot fails loudly rather than quietly nulling this column.
    ("bills", "category_id", "categories.id", "RESTRICT"),
    # `BIL-R10`: the candidate it came from. The act that dismisses a candidate reads this key's
    # rule before removing one, so the row a bill names cannot go while the bill is there.
    ("bills", "candidate_id", "bill_candidates.id", "RESTRICT"),
    ("bills", "created_by_member_id", "members.id", "RESTRICT"),
    ("bill_occurrences", "bill_id", "bills.id", "RESTRICT"),
    ("bill_occurrences", "paid_transaction_id", "transactions.id", "RESTRICT"),
    ("bill_occurrences", "skipped_by_member_id", "members.id", "RESTRICT"),
    ("bill_candidates", "household_id", "households.id", "RESTRICT"),
    ("bill_candidates", "account_id", "accounts.id", "RESTRICT"),
    ("bill_dismissals", "household_id", "households.id", "RESTRICT"),
    ("bill_dismissals", "account_id", "accounts.id", "RESTRICT"),
    ("bill_dismissals", "dismissed_by_member_id", "members.id", "RESTRICT"),
    ("bill_dismissals", "restored_by_member_id", "members.id", "RESTRICT"),
    ("bill_price_history", "household_id", "households.id", "RESTRICT"),
    ("bill_price_history", "bill_id", "bills.id", "RESTRICT"),
    ("bill_price_history", "transaction_id", "transactions.id", "RESTRICT"),
    ("bill_price_history", "accepted_by_member_id", "members.id", "RESTRICT"),
    # `BIL-R27`: the refusal `BIL-R26`'s unlink leaves. The transaction's key is `RESTRICT` like
    # every other here, and `ACC-R20`'s delete is a marker rather than a removal, so a row a
    # member unmatched cannot be taken out from under the refusal either.
    ("bill_unmatches", "household_id", "households.id", "RESTRICT"),
    ("bill_unmatches", "bill_id", "bills.id", "RESTRICT"),
    ("bill_unmatches", "transaction_id", "transactions.id", "RESTRICT"),
    ("bill_unmatches", "unmatched_by_member_id", "members.id", "RESTRICT"),
)

# `BIL-R10`: a candidate, one row per merchant, account and cadence (`BIL-R07`), so the row a run
# writes for a group it has found before is that group's row rather than a second one. It comes
# first because `bills.candidate_id` points at it.
bill_candidates = sa.Table(
    "bill_candidates",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    # `BIL-R01`: the merchant as `ACC-R24` normalizes one, which is what a group is keyed by.
    sa.Column("merchant", sa.Text, nullable=False),
    # `BIL-R01`: the other half of the group's key, and a real account of the household.
    sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=False),
    # `BIL-R02`: the cadence the group's own gaps matched. A candidate always has one: what has no
    # cadence is `BIL-R13`'s one-off, and that is a bill rather than something detection found.
    sa.Column("cadence", sa.Text, nullable=False),
    # `BIL-R03`: the day a monthly family keeps, and nothing for a weekly or fortnightly
    # candidate.
    sa.Column("day", sa.Integer, nullable=True),
    # `BIL-R14`: the group's most recent amount, which a confirmed bill is prefilled with.
    sa.Column("expected_amount_minor", sa.BigInteger, nullable=False),
    # `BIL-R04`: how many occurrences the group held, which is at least the least that cadence
    # needs.
    sa.Column("occurrences", sa.Integer, nullable=False),
    # `BIL-R16`: the group's most recent row, which its cadence steps forward from.
    sa.Column("last_posted_date", sa.Date, nullable=False),
    sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint(not_blank("merchant"), name="the_merchant_is_not_blank"),
    sa.CheckConstraint(f"cadence IN ({CADENCE_IN})", name="cadence_is_one_of_five"),
    sa.CheckConstraint("day IS NULL OR day BETWEEN 1 AND 31", name="the_day_is_a_day_of_a_month"),
    sa.CheckConstraint("expected_amount_minor <> 0", name="the_amount_is_not_nought"),
    sa.CheckConstraint("occurrences >= 2", name="a_candidate_is_worth_proposing"),
    sa.CheckConstraint("last_seen_at >= first_seen_at", name="a_run_is_not_before_the_first"),
    # `BIL-R07`: one candidate per merchant, account and cadence, however often detection runs.
    sa.UniqueConstraint(
        "household_id", "merchant", "account_id", "cadence", name="one_candidate_per_group"
    ),
)

# `BIL-R10`: a bill, with every fact the requirement names, and the state a member has it in.
bills = sa.Table(
    "bills",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("description", sa.Text, nullable=False),
    sa.Column("kind", sa.Text, nullable=False),
    sa.Column("expected_amount_minor", sa.BigInteger, nullable=False),
    # `BIL-R13`: nothing at all for a one-off, which is the one cadence a bill may not hold.
    sa.Column("cadence", sa.Text, nullable=True),
    # `BIL-R10`'s first due date, which `BIL-R19` later names as the next one.
    sa.Column("next_due_date", sa.Date, nullable=False),
    sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=True),
    sa.Column("category_id", sa.Uuid(as_uuid=False), nullable=True),
    # `BIL-R22`: the text a transaction's merchant or description is matched against.
    sa.Column("match_text", sa.Text, nullable=False),
    # `BIL-R23`: the room around the expected amount, in per cent, nought meaning an exact match.
    sa.Column("amount_tolerance_percent", sa.Integer, nullable=False),
    sa.Column("state", sa.Text, nullable=False, server_default=sa.text("'CONFIRMED'")),
    # `BIL-R10`: the candidate it came from, when it came from one.
    sa.Column("candidate_id", sa.Uuid(as_uuid=False), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("created_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.CheckConstraint(
        text_shape("description", longest=DESCRIPTION_MAX_LENGTH), name="the_description_shape"
    ),
    sa.CheckConstraint(
        text_shape("match_text", longest=MATCH_TEXT_MAX_LENGTH), name="the_match_text_shape"
    ),
    sa.CheckConstraint(f"kind IN ({KIND_IN})", name="kind_is_one_of_two"),
    sa.CheckConstraint("expected_amount_minor <> 0", name="the_amount_is_not_nought"),
    sa.CheckConstraint(
        f"cadence IS NULL OR cadence IN ({CADENCE_IN})", name="cadence_is_one_of_five"
    ),
    sa.CheckConstraint(
        f"amount_tolerance_percent BETWEEN {LEAST_AMOUNT_TOLERANCE_PERCENT}"
        f" AND {MOST_AMOUNT_TOLERANCE_PERCENT}",
        name="the_tolerance_is_a_percentage",
    ),
    sa.CheckConstraint(f"state IN ({STATE_IN})", name="state_is_one_of_three"),
)

# `BIL-R16`: one expected date of a confirmed bill. Slices 5.3 to 5.5 write and read it — the
# occurrences a bill computes, the transaction that pays one (`BIL-R22`), and the state a member
# gives one (`BIL-R30`, which is the skip this table holds as a fact rather than derives).
bill_occurrences = sa.Table(
    "bill_occurrences",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("bill_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("due_date", sa.Date, nullable=False),
    # `BIL-R19`, `BIL-R20`: the amount this occurrence expects, which an unpaid one follows its
    # bill in.
    sa.Column("expected_amount_minor", sa.BigInteger, nullable=False),
    # `BIL-R22`, `BIL-R26`: the transaction that pays it, or nothing while it is open.
    sa.Column("paid_transaction_id", sa.Uuid(as_uuid=False), nullable=True),
    # `BIL-R30`: a member's own skip, which is a fact rather than a derived state.
    sa.Column("skipped_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("skipped_by_member_id", sa.Uuid(as_uuid=False), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("expected_amount_minor <> 0", name="the_amount_is_not_nought"),
    sa.CheckConstraint(
        "(skipped_at IS NULL) = (skipped_by_member_id IS NULL)",
        name="a_skip_is_one_act_of_one_member",
    ),
    # `BIL-R16`: a bill falls due once on a date, so one date is one row.
    sa.UniqueConstraint("bill_id", "due_date", name="one_occurrence_a_date"),
)

# `BIL-R11`, `BIL-R12`: one member's no, and the member who took it back. The unique key is what
# makes the six months one row's answer rather than a list's (`BIL-R07`'s shape, over this record
# instead).
bill_dismissals = sa.Table(
    "bill_dismissals",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("merchant", sa.Text, nullable=False),
    sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("cadence", sa.Text, nullable=False),
    sa.Column("dismissed_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("restored_by_member_id", sa.Uuid(as_uuid=False), nullable=True),
    sa.Column("restored_at", sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint(not_blank("merchant"), name="the_merchant_is_not_blank"),
    sa.CheckConstraint(f"cadence IN ({CADENCE_IN})", name="cadence_is_one_of_five"),
    sa.CheckConstraint(
        "(restored_at IS NULL) = (restored_by_member_id IS NULL)",
        name="a_restore_is_one_act_of_one_member",
    ),
    sa.CheckConstraint(
        "restored_at IS NULL OR restored_at >= dismissed_at", name="a_restore_follows_its_dismissal"
    ),
    # `BIL-R12`: one dismissal per merchant, account and cadence, so dismissing again moves the
    # row.
    sa.UniqueConstraint(
        "household_id", "merchant", "account_id", "cadence", name="one_dismissal_per_group"
    ),
)

# `BIL-R26`, `BIL-R27`: one bill's refusal of one transaction, which is what a member's own unlink
# leaves behind. The unique key is the pair, so "has this pair been unmatched?" is one row's
# answer rather than a list's (`BIL-R12`'s shape over a second record).
bill_unmatches = sa.Table(
    "bill_unmatches",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("bill_id", sa.Uuid(as_uuid=False), nullable=False),
    # `BIL-R27`: the transaction the member took off that bill, which stays exactly as it was.
    sa.Column("transaction_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("unmatched_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("unmatched_at", sa.DateTime(timezone=True), nullable=False),
    # `BIL-R27`: one refusal per pair, so unlinking the same pair again moves the row.
    sa.UniqueConstraint("bill_id", "transaction_id", name="one_refusal_per_pair"),
)

# `BIL-R34`: a price that moved, tied to the bill by a member's own act. Slice 5.6 writes and
# reads it; what is here is the record `BIL-R34` names — the old amount, the new one, the date and
# the transaction — and the two columns `BIL-R35`'s acceptance fills in together.
bill_price_history = sa.Table(
    "bill_price_history",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("bill_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("previous_amount_minor", sa.BigInteger, nullable=False),
    sa.Column("new_amount_minor", sa.BigInteger, nullable=False),
    # `BIL-R34`: the date the new price was paid on, which is the transaction's own posted date.
    sa.Column("changed_on", sa.Date, nullable=False),
    sa.Column("transaction_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("accepted_by_member_id", sa.Uuid(as_uuid=False), nullable=True),
    sa.CheckConstraint("previous_amount_minor <> 0", name="the_previous_amount_is_not_nought"),
    sa.CheckConstraint("new_amount_minor <> 0", name="the_new_amount_is_not_nought"),
    sa.CheckConstraint(
        "(accepted_at IS NULL) = (accepted_by_member_id IS NULL)",
        name="an_acceptance_is_one_act_of_one_member",
    ),
)

sa.Index("ix_bill_occurrences_bill_id", bill_occurrences.c.bill_id)
sa.Index("ix_bill_price_history_bill_id", bill_price_history.c.bill_id)
sa.Index("ix_bill_unmatches_bill_id", bill_unmatches.c.bill_id)
