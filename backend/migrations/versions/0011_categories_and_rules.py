"""Categories and rules: the two tables of slice 4.2, and the keys `0004` deferred.

Revision ID: 0011_categories_and_rules
Revises: 0010_a_household_sync_hour
Create Date: 2026-12-01

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/categories/adapters/tables.py`, and
`backend/tests/integration/categories/test_schema.py` writes its rows through that metadata, against
a database this revision built, so the two drift apart only if a test says so.

Four rules of `specs/004-categories.md` are the reason this slice exists, and none of them is
something Alembic's autogenerate would have written:

- `uq_categories_the_name_of_a_household`, over a generated key, which makes a name unique in the
  household without regard to case and across both kinds (`CAT-R02`);
- `categories_stay_within_the_household_limit`, a deferred constraint trigger, which is what makes a
  household hold at most a hundred categories (`CAT-R04`) whatever writes them — and deferring it is
  what lets one commit delete a category and make another, which are two changes to one count;
- `categories_keep_their_kind`, a `BEFORE UPDATE` trigger, which is what makes a category's kind
  settled when it is made (`CAT-R07`): the act is not offered, and the schema does not allow it
  either;
- `uq_category_rules_the_priority_of_a_household`, which is what makes the order rules are tried in
  (`CAT-R15`) total, so "the first match wins" is one answer rather than a tie.

**The keys `0004` deferred arrive here.** `transactions.category_id` and
`transaction_splits.category_id` name a category, and `0004` left them without a key because that
area's table did not exist yet. Both are `ON DELETE RESTRICT`, which is `CAT-R08`'s own rule read as
DDL: a delete moves every transaction and every split part that names it, and *then* removes the
row, so a delete that forgot to move something is refused rather than quietly losing it.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0011_categories_and_rules"
down_revision: str | None = "0010_a_household_sync_hour"
branch_labels: str | None = None
depends_on: str | None = None

CATEGORIES = "categories"
CATEGORY_RULES = "category_rules"
TRANSACTIONS = "transactions"
TRANSACTION_SPLITS = "transaction_splits"

# The words the checks allow: the domain's constants of slice 4.1, written out as a snapshot of the
# schema's history must be. `CAT-R05`'s palette is the eight slots of the approved token sheet.
KINDS = "'INCOME', 'EXPENSE'"
COLORS = "'chart-1', 'chart-2', 'chart-3', 'chart-4', 'chart-5', 'chart-6', 'chart-7', 'chart-8'"
RULE_STATES = "'ACTIVE', 'PAUSED'"
TESTS = "'CONTAINS', 'EQUALS', 'STARTS_WITH'"
# What counts as blank, for the reason `0004` records: PostgreSQL's `btrim` trims spaces alone, and
# the domain strips every kind of whitespace, so a check written against spaces alone would store a
# name or a condition text of a tab.
WHITESPACE = "E' \\t\\n\\r\\f'"

# `CAT-R04` as DDL: the count of a household's categories, read at the commit rather than at the
# statement, so a delete and a create in one transaction are not a hundred and one.
LIMIT_FUNCTION = """
CREATE OR REPLACE FUNCTION spendle_keep_a_household_within_its_category_limit() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    held integer;
BEGIN
    SELECT count(*) INTO held FROM categories WHERE household_id = NEW.household_id;
    IF held > 100 THEN
        RAISE EXCEPTION 'a household holds at most 100 categories (CAT-R04)'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END
$$;
"""

# `CAT-R07` as DDL: the kind is read when the category is made and never afterwards.
KIND_FUNCTION = """
CREATE OR REPLACE FUNCTION spendle_keep_a_categorys_kind() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.kind <> OLD.kind THEN
        RAISE EXCEPTION 'a category''s kind is settled when it is made (CAT-R07)'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;
"""


def upgrade() -> None:
    """The two tables, their checks and keys, the two deferred keys, and the two triggers.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies
    the naming convention of `spendle.categories.adapters.tables` to a name that is already final.
    """
    op.create_table(
        CATEGORIES,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("name_key", sa.Text(), sa.Computed("lower(btrim(name))", persisted=True)),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("color", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"name = btrim(name, {WHITESPACE}) AND char_length(name) BETWEEN 1 AND 40",
            name=op.f("ck_categories_name_shape"),
        ),
        sa.CheckConstraint(f"kind IN ({KINDS})", name=op.f("ck_categories_kind_is_one_of_two")),
        sa.CheckConstraint(
            f"color IN ({COLORS})", name=op.f("ck_categories_color_comes_from_the_palette")
        ),
        # The key to the household, which the application's metadata cannot hold.
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_categories_household_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categories")),
        # `CAT-R02`: one name per household, compared without regard to case and across both kinds.
        sa.UniqueConstraint(
            "household_id",
            "name_key",
            name=op.f("uq_categories_the_name_of_a_household"),
        ),
    )

    op.create_table(
        CATEGORY_RULES,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("category_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False, server_default=sa.text("'ACTIVE'")),
        sa.Column("description_test", sa.Text(), nullable=True),
        sa.Column("description_value", sa.Text(), nullable=True),
        sa.Column("payee_test", sa.Text(), nullable=True),
        sa.Column("payee_value", sa.Text(), nullable=True),
        sa.Column("amount_min_minor", sa.BigInteger(), nullable=True),
        sa.Column("amount_max_minor", sa.BigInteger(), nullable=True),
        sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"state IN ({RULE_STATES})", name=op.f("ck_category_rules_state_is_one_of_two")
        ),
        sa.CheckConstraint(
            f"description_test IS NULL OR description_test IN ({TESTS})",
            name=op.f("ck_category_rules_the_description_test_is_one_of_three"),
        ),
        sa.CheckConstraint(
            f"payee_test IS NULL OR payee_test IN ({TESTS})",
            name=op.f("ck_category_rules_the_payee_test_is_one_of_three"),
        ),
        sa.CheckConstraint(
            "(description_test IS NULL) = (description_value IS NULL)",
            name=op.f("ck_category_rules_a_description_test_carries_its_text"),
        ),
        sa.CheckConstraint(
            "(payee_test IS NULL) = (payee_value IS NULL)",
            name=op.f("ck_category_rules_a_payee_test_carries_its_text"),
        ),
        sa.CheckConstraint(
            f"description_value IS NULL OR btrim(description_value, {WHITESPACE}) <> ''",
            name=op.f("ck_category_rules_the_description_text_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"payee_value IS NULL OR btrim(payee_value, {WHITESPACE}) <> ''",
            name=op.f("ck_category_rules_the_payee_text_is_not_blank"),
        ),
        sa.CheckConstraint(
            "amount_min_minor IS NULL"
            " OR amount_max_minor IS NULL"
            " OR amount_min_minor <= amount_max_minor",
            name=op.f("ck_category_rules_the_amount_range_is_the_right_way_round"),
        ),
        sa.CheckConstraint(
            "description_test IS NOT NULL"
            " OR payee_test IS NOT NULL"
            " OR amount_min_minor IS NOT NULL"
            " OR amount_max_minor IS NOT NULL"
            " OR account_id IS NOT NULL",
            name=op.f("ck_category_rules_a_rule_has_at_least_one_condition"),
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_category_rules_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_category_rules_category_id"),
            ondelete="RESTRICT",
        ),
        # The account a rule is limited to, which is the accounts area's row (`CAT-R13`, `CAT-S14`).
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_category_rules_account_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_category_rules")),
        # `CAT-R12`, `CAT-R15`: the order is total, so the first match wins rather than ties.
        sa.UniqueConstraint(
            "household_id",
            "priority",
            name=op.f("uq_category_rules_the_priority_of_a_household"),
        ),
    )

    # `ACC-R18` with `CAT-R08`: the two keys `0004` deferred until this area's table existed. Both
    # refuse the delete, which is what makes "move every transaction and every split part, and then
    # delete" the only way through.
    op.create_foreign_key(
        op.f("fk_transactions_category_id"),
        TRANSACTIONS,
        CATEGORIES,
        ["category_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        op.f("fk_transaction_splits_category_id"),
        TRANSACTION_SPLITS,
        CATEGORIES,
        ["category_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    # `CAT-R04`, `CAT-R07`: the two rules a table constraint cannot express.
    op.execute(sa.text(LIMIT_FUNCTION))
    op.execute(sa.text(KIND_FUNCTION))
    op.execute(
        sa.text(
            "CREATE CONSTRAINT TRIGGER categories_stay_within_the_household_limit"
            " AFTER INSERT OR UPDATE ON categories"
            " DEFERRABLE INITIALLY DEFERRED"
            " FOR EACH ROW EXECUTE FUNCTION spendle_keep_a_household_within_its_category_limit()"
        )
    )
    op.execute(
        sa.text(
            "CREATE TRIGGER categories_keep_their_kind"
            " BEFORE UPDATE ON categories"
            " FOR EACH ROW EXECUTE FUNCTION spendle_keep_a_categorys_kind()"
        )
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
