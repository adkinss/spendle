"""The categories area's tables, and the constraints that make its rules impossible to break.

`PLAN.md` section 3 puts the SQLAlchemy tables in the area's adapters layer. Slice 4.2 asks for the
two tables of `specs/004-categories.md` — the set of `CAT-R01` and the rules of `CAT-R12` — and
slice 4.4 adds the third, `rule_application_changes`, which is what `CAT-R20` and `CAT-R21` are made
of: the rows an application of a rule changed with the category each had before, so the undo is one
act over one id rather than a guess at what was there. Four of that spec's rules belong to the
schema rather than to a rule in Python, and they are held here:

- **`CAT-R02`**, a name unique in the household without regard to case and across both kinds:
  `name_key` is a generated column, `lower(btrim(name))`, and the key over it is what makes two
  spellings one name.
- **`CAT-R04`**, at most a hundred categories to a household: a deferred constraint trigger, because
  the count is a fact about a group of rows rather than about the row written — and deferring it is
  what lets one commit delete a category and make another.
- **`CAT-R07`**, a kind settled when the category is made: a `BEFORE UPDATE` trigger refuses a
  change of one, which is what makes "its kind never changes" true whatever code runs later.
- **`CAT-R12`**, a priority unique in the household, and at least one condition on every rule.

**The keys that leave this area are the migration's.** `categories` points at `households`, and
`category_rules` at `households`, `categories` and `accounts`: a `ForeignKey` to another area's
metadata cannot be resolved without importing that area, which the layering rule of `PLAN.md`
section 3 forbids (`tests/unit/test_layering.py`). Those columns are declared here without a key,
and `FOREIGN_KEYS` below is the list the migration creates; the schema test reads the same keys
back from PostgreSQL, so a missing or a stray key fails the suite rather than a route trusting it.

Slice 4.2 also gives `transactions.category_id` and `transaction_splits.category_id` the keys `0004`
deferred until this area's table existed. Those two are the accounts area's columns, so they are
listed in `spendle.accounts.adapters.tables.FOREIGN_KEYS` and read back by that area's schema test,
exactly as the keys here are read back by this one.

The migration is the schema's history and this module is the application's view of it, so the tables
are written twice. `tests/integration/categories/test_schema.py` writes its rows through this
metadata against a database the migration built, and fails loudly the moment the two disagree.
"""

from __future__ import annotations

import sqlalchemy as sa

from spendle.categories.domain.categories import (
    NAME_MAX_LENGTH,
    NAME_MIN_LENGTH,
    CategoryColor,
    CategoryKind,
)

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)

KIND_IN = ", ".join(f"'{kind.value}'" for kind in CategoryKind)
COLOR_IN = ", ".join(f"'{color.value}'" for color in CategoryColor)
#: `CAT-R12`: a rule is on or paused, and `CAT-R13` names the three operators a test may use.
RULE_STATES = "'ACTIVE', 'PAUSED'"
TESTS_IN = "'CONTAINS', 'EQUALS', 'STARTS_WITH'"
# What counts as blank. `btrim` on its own trims spaces, and the domain strips every kind of
# whitespace — `check_category_name` calls `strip()` — so a check that only refused spaces would
# store a name of a tab (slice 2.2's own note, `0004`).
WHITESPACE = "E' \\t\\n\\r\\f'"


def not_blank(column: str) -> str:
    """A check that a column, when it holds anything at all, holds more than whitespace."""
    return f"btrim({column}, {WHITESPACE}) <> ''"


# The name is stored as it will be compared, so the length rule and the key are the same characters.
NAME_SHAPE = (
    f"name = btrim(name, {WHITESPACE})"
    f" AND char_length(name) BETWEEN {NAME_MIN_LENGTH} AND {NAME_MAX_LENGTH}"
)
#: `CAT-R37`: the name setup recorded for a category, held to the same shape a name is.
THE_RECORDED_NAME_INDEX = "uq_categories_the_name_setup_recorded"
RECORDED_NAME_SHAPE = (
    f"default_name IS NULL OR (default_name = btrim(default_name, {WHITESPACE})"
    f" AND char_length(default_name) BETWEEN {NAME_MIN_LENGTH} AND {NAME_MAX_LENGTH})"
)

#: `(table, column, the column it points at, on delete)`: every key the tables themselves carry.
#:
#: The ones over `households` and `accounts` cannot appear as `ForeignKey`s in this module (see the
#: docstring above), so the migration writes them and this list is what the schema test checks the
#: database against.
FOREIGN_KEYS: tuple[tuple[str, str, str, str], ...] = (
    ("categories", "household_id", "households.id", "RESTRICT"),
    ("category_rules", "household_id", "households.id", "RESTRICT"),
    ("category_rules", "category_id", "categories.id", "RESTRICT"),
    ("category_rules", "account_id", "accounts.id", "RESTRICT"),
    # `CAT-R20`, `CAT-R21`: what an application of a rule changed. Five of these are the facts of
    # one act — the household, the rule, the category it gave and the two members and instants of
    # the act and its undo — and the sixth is the row it changed, which is the accounts area's
    # (`ACC-R18`).
    ("rule_application_changes", "household_id", "households.id", "RESTRICT"),
    ("rule_application_changes", "rule_id", "category_rules.id", "RESTRICT"),
    ("rule_application_changes", "category_id", "categories.id", "RESTRICT"),
    ("rule_application_changes", "previous_category_id", "categories.id", "RESTRICT"),
    ("rule_application_changes", "transaction_id", "transactions.id", "RESTRICT"),
    ("rule_application_changes", "applied_by_member_id", "members.id", "RESTRICT"),
)

categories = sa.Table(
    "categories",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    # `CAT-R01`: the household, which the migration's key holds to a real one. Nothing here belongs
    # to a member: `CAT-R11` says every member reads the same set, and a column nothing could filter
    # on is that rule written into the schema.
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("name", sa.Text, nullable=False),
    # `CAT-R02`: the name as it is compared, generated so a row cannot disagree with its own name.
    sa.Column("name_key", sa.Text, sa.Computed("lower(btrim(name))", persisted=True)),
    sa.Column("kind", sa.Text, nullable=False),
    sa.Column("color", sa.Text, nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    # `CAT-R37`: the name `CAT-R03` gave this row, which a rename does not move. Null for every
    # category setup did not make, because there is no name setup gave it.
    sa.Column("default_name", sa.Text, nullable=True),
    sa.CheckConstraint(NAME_SHAPE, name="name_shape"),
    sa.CheckConstraint(RECORDED_NAME_SHAPE, name="the_recorded_name_is_a_name"),
    sa.CheckConstraint(f"kind IN ({KIND_IN})", name="kind_is_one_of_two"),
    sa.CheckConstraint(f"color IN ({COLOR_IN})", name="color_comes_from_the_palette"),
    # `CAT-R02`: one name per household, compared without regard to case and across both kinds.
    sa.UniqueConstraint("household_id", "name_key", name="the_name_of_a_household"),
    # `CAT-R37`: one row per household per name setup gave, which is what makes the lookup `INS-R20`
    # needs one answer rather than a list. Partial, so the null rows — every member-made category —
    # do not collide with one another.
    sa.Index(
        THE_RECORDED_NAME_INDEX,
        "household_id",
        "default_name",
        unique=True,
        postgresql_where=sa.text("default_name IS NOT NULL"),
    ),
)

category_rules = sa.Table(
    "category_rules",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    # `CAT-R12`: the category a matching rule assigns. `004`'s own table, so the key is declared
    # here and written by the migration.
    sa.Column("category_id", sa.Uuid(as_uuid=False), nullable=False),
    # `CAT-R12`, `CAT-R15`: the order rules are tried in, lowest first, unique in the household.
    sa.Column("priority", sa.Integer, nullable=False),
    sa.Column("state", sa.Text, nullable=False, server_default=sa.text("'ACTIVE'")),
    # `CAT-R13`: a description test and its text, a payee test and its text, an amount range, and an
    # account. The four are alternatives, each pair moves together, and the checks below say so.
    sa.Column("description_test", sa.Text, nullable=True),
    sa.Column("description_value", sa.Text, nullable=True),
    sa.Column("payee_test", sa.Text, nullable=True),
    sa.Column("payee_value", sa.Text, nullable=True),
    # `SPD-R01`: an amount is a signed integer of minor units, here as everywhere.
    sa.Column("amount_min_minor", sa.BigInteger, nullable=True),
    sa.Column("amount_max_minor", sa.BigInteger, nullable=True),
    sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint(f"state IN ({RULE_STATES})", name="state_is_one_of_two"),
    sa.CheckConstraint(
        f"description_test IS NULL OR description_test IN ({TESTS_IN})",
        name="the_description_test_is_one_of_three",
    ),
    sa.CheckConstraint(
        f"payee_test IS NULL OR payee_test IN ({TESTS_IN})",
        name="the_payee_test_is_one_of_three",
    ),
    sa.CheckConstraint(
        "(description_test IS NULL) = (description_value IS NULL)",
        name="a_description_test_carries_its_text",
    ),
    sa.CheckConstraint(
        "(payee_test IS NULL) = (payee_value IS NULL)",
        name="a_payee_test_carries_its_text",
    ),
    sa.CheckConstraint(
        f"description_value IS NULL OR {not_blank('description_value')}",
        name="the_description_text_is_not_blank",
    ),
    sa.CheckConstraint(
        f"payee_value IS NULL OR {not_blank('payee_value')}",
        name="the_payee_text_is_not_blank",
    ),
    sa.CheckConstraint(
        "amount_min_minor IS NULL"
        " OR amount_max_minor IS NULL"
        " OR amount_min_minor <= amount_max_minor",
        name="the_amount_range_is_the_right_way_round",
    ),
    # `CAT-R12`: at least one condition. An empty rule is not a rule, so it cannot be stored.
    sa.CheckConstraint(
        "description_test IS NOT NULL"
        " OR payee_test IS NOT NULL"
        " OR amount_min_minor IS NOT NULL"
        " OR amount_max_minor IS NOT NULL"
        " OR account_id IS NOT NULL",
        name="a_rule_has_at_least_one_condition",
    ),
    # `CAT-R12`, `CAT-R15`: the priority is the household's, which is what makes the order total.
    sa.UniqueConstraint("household_id", "priority", name="the_priority_of_a_household"),
)


# `CAT-R20`, `CAT-R21`: what an application of a rule changed, so the undo can put it back. The act
# is one id rather than one instant, because an instant is not an identity: two applications in one
# millisecond are two acts, and this table is what tells them apart.
rule_application_changes = sa.Table(
    "rule_application_changes",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("application_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("rule_id", sa.Uuid(as_uuid=False), nullable=False),
    # `CAT-R12`: the category the application gave, which the undo does not need and a reader does.
    sa.Column("category_id", sa.Uuid(as_uuid=False), nullable=False),
    # `CAT-R21`: what the row had before, which is nothing for a row no rule had categorized.
    sa.Column("previous_category_id", sa.Uuid(as_uuid=False), nullable=True),
    # `ACC-R18`: the transaction this change is about; the key to it is in `FOREIGN_KEYS` above.
    sa.Column("transaction_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("applied_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("applied_at", sa.DateTime(timezone=True), nullable=False),
    # `CAT-R21`: the instant the undo happened, or nothing while the application still stands.
    sa.Column("undone_at", sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint(
        "undone_at IS NULL OR undone_at >= applied_at",
        name="an_undo_follows_its_application",
    ),
    # `SPD-R19`: one act over one row is one row here, however often the same application is
    # written.
    sa.UniqueConstraint("application_id", "transaction_id", name="one_row_per_transaction"),
)

sa.Index("ix_rule_application_changes_application_id", rule_application_changes.c.application_id)
