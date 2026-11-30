"""Accounts, transactions, splits and transfers: the six tables of slice 2.2.

Revision ID: 0004_accounts_and_transactions
Revises: 0003_reset_asks
Create Date: 2026-11-29

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/accounts/adapters/tables.py`, and
`backend/tests/integration/accounts/test_schema.py` writes its rows through that metadata against a
database this revision built, so the two drift apart only if a test says so.

Three of the constraints are the reason this slice exists, and none of them is something Alembic's
autogenerate would have written:

- `uq_accounts_the_active_name_of_a_household`, a partial unique index over a generated key, which
  is what makes a name unique among the *active* accounts without regard to case (`ACC-R03`) and
  frees it again when the account is archived (`ACC-R06`);
- `transaction_splits_match_their_transaction` and `transactions_keep_their_splits_whole`, a
  deferred constraint trigger, which is what makes a split hold 2 to 20 parts summing exactly to
  their transaction (`ACC-R31`, `ACC-R32`);
- `transfer_links_are_one_to_one`, a deferred constraint trigger, which is what makes a transfer
  link one-to-one (`ACC-R27`) while still letting a link be moved inside one transaction
  (`ACC-R29`).

Both triggers are deferred to the commit for the same reason as `0001`'s active-Owner trigger: a
rule about a group of rows cannot be read from the row that was just written, and a transaction with
its parts — or a link moved from one pairing to another — is one commit's work.

The keys to `households` and `members` leave this area, and the tables are for the accounts domain
of `specs/002-accounts-transactions.md`; `transactions.category_id` and
`transaction_splits.category_id` name a category `004` owns, so they carry no key until that area's
table exists.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0004_accounts_and_transactions"
down_revision: str | None = "0003_reset_asks"
branch_labels: str | None = None
depends_on: str | None = None

ACCOUNTS = "accounts"
BALANCE_SNAPSHOTS = "balance_snapshots"
TRANSACTIONS = "transactions"
TRANSACTION_SPLITS = "transaction_splits"
TRANSFER_LINKS = "transfer_links"
ACCOUNT_GRANTS = "account_grants"

# The words the checks allow. They are the domain's constants of slice 2.1 and 2.2 written out, as a
# snapshot of the schema's history must be.
TYPES = "'CHECKING', 'SAVINGS', 'CREDIT_CARD', 'CASH', 'LOAN', 'OTHER'"
VISIBILITIES = "'SHARED', 'PRIVATE'"
ACCOUNT_STATUSES = "'ACTIVE', 'ARCHIVED'"
ORIGINS = "'MANUAL', 'IMPORT', 'SYNC'"
# What counts as blank. PostgreSQL's one-argument `btrim` trims spaces, and the domain strips every
# kind of whitespace, so a check written against spaces alone stores a description of a tab: slice
# 2.2's first green run found exactly that, and the check below is written for it.
WHITESPACE = "E' \\t\\n\\r\\f'"

# `ACC-R31`, `ACC-R32` as DDL. `transaction_splits` is read by the trigger on both tables, so one
# function serves both, and the branch on `TG_TABLE_NAME` is what lets it: a `transactions` row
# has no
# `transaction_id`, and a `transaction_splits` row has no `id` worth reading here.
SPLITS_MATCH_FUNCTION = """
CREATE OR REPLACE FUNCTION spendle_splits_match_their_transaction() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    whole_transaction uuid;
    parts integer;
    parts_total bigint;
    whole_amount bigint;
BEGIN
    IF TG_TABLE_NAME = 'transaction_splits' THEN
        IF TG_OP = 'DELETE' THEN
            whole_transaction := OLD.transaction_id;
        ELSE
            whole_transaction := NEW.transaction_id;
        END IF;
    ELSE
        whole_transaction := NEW.id;
    END IF;

    SELECT count(*), COALESCE(sum(amount_minor), 0) INTO parts, parts_total
        FROM transaction_splits WHERE transaction_id = whole_transaction;

    -- A transaction with no parts is an ordinary transaction, which is every row until a member
    -- splits one, and every row after `ACC-R33`'s clearing of them.
    IF parts = 0 THEN
        RETURN NULL;
    END IF;
    IF parts < 2 OR parts > 20 THEN
        RAISE EXCEPTION 'a split holds between 2 and 20 parts (ACC-R31)'
            USING ERRCODE = 'check_violation';
    END IF;

    SELECT amount_minor INTO whole_amount FROM transactions WHERE id = whole_transaction;
    IF whole_amount IS NULL THEN
        RETURN NULL;
    END IF;
    IF parts_total <> whole_amount THEN
        RAISE EXCEPTION 'the parts of a split sum to the transaction (ACC-R32)'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END
$$;
"""

# `ACC-R27` as DDL: neither end of the link being written may appear in another link.
ONE_TO_ONE_FUNCTION = """
CREATE OR REPLACE FUNCTION spendle_keep_transfer_links_one_to_one() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM transfer_links
        WHERE id <> NEW.id
          AND (transaction_a_id IN (NEW.transaction_a_id, NEW.transaction_b_id)
               OR transaction_b_id IN (NEW.transaction_a_id, NEW.transaction_b_id))
    ) THEN
        RAISE EXCEPTION 'a transfer link is one to one (ACC-R27), and one of the two is linked'
            USING ERRCODE = 'unique_violation';
    END IF;
    RETURN NULL;
END
$$;
"""


def upgrade() -> None:
    """The six tables, their checks and indexes, and the two constraint triggers.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies
    the
    naming convention of `spendle.accounts.adapters.tables` to a name that is already final.
    """
    op.create_table(
        ACCOUNTS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("name_key", sa.Text(), sa.Computed("lower(btrim(name))", persisted=True)),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("institution_name", sa.Text(), nullable=True),
        sa.Column("owner_member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("visibility", sa.Text(), nullable=False, server_default=sa.text("'SHARED'")),
        sa.Column("status", sa.Text(), nullable=False, server_default=sa.text("'ACTIVE'")),
        sa.Column("opening_balance_minor", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("connection_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("source_account_id", sa.Text(), nullable=True),
        sa.CheckConstraint(
            f"name = btrim(name, {WHITESPACE}) AND char_length(name) BETWEEN 1 AND 64",
            name=op.f("ck_accounts_name_shape"),
        ),
        sa.CheckConstraint(
            f"institution_name IS NULL OR btrim(institution_name, {WHITESPACE}) <> ''",
            name=op.f("ck_accounts_institution_name_is_not_blank"),
        ),
        sa.CheckConstraint(f"type IN ({TYPES})", name=op.f("ck_accounts_type_is_one_of_six")),
        sa.CheckConstraint(
            f"visibility IN ({VISIBILITIES})", name=op.f("ck_accounts_visibility_is_one_of_two")
        ),
        sa.CheckConstraint(
            f"status IN ({ACCOUNT_STATUSES})", name=op.f("ck_accounts_status_is_one_of_two")
        ),
        sa.CheckConstraint(
            "(connection_id IS NULL) = (source_account_id IS NULL)",
            name=op.f("ck_accounts_a_linked_account_carries_both"),
        ),
        # The keys that leave this area, which the application's metadata cannot hold.
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_accounts_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["owner_member_id"],
            ["members.id"],
            name=op.f("fk_accounts_owner_member_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_accounts")),
    )
    # `ACC-R03`: one *active* name per household, compared without regard to case, and the archived
    # rows are outside the index so their history does not hold a name (`ACC-R06`).
    op.create_index(
        op.f("uq_accounts_the_active_name_of_a_household"),
        ACCOUNTS,
        ["household_id", "name_key"],
        unique=True,
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )

    op.create_table(
        BALANCE_SNAPSHOTS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("balance_minor", sa.BigInteger(), nullable=False),
        sa.Column("balance_date", sa.Date(), nullable=False),
        sa.Column("taken_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("synced_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_balance_snapshots_account_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_balance_snapshots")),
        # `ACC-R14`: one snapshot per account per day, which is what makes the latest balance date a
        # single row.
        sa.UniqueConstraint(
            "account_id",
            "balance_date",
            name=op.f("uq_balance_snapshots_one_snapshot_per_account_per_day"),
        ),
    )

    op.create_table(
        TRANSACTIONS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("posted_date", sa.Date(), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("payee", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("category_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("origin", sa.Text(), nullable=False),
        sa.Column("source_id", sa.Text(), nullable=True),
        sa.Column("fingerprint", sa.Text(), nullable=True),
        sa.Column(
            "excluded_from_reports", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            f"btrim(description, {WHITESPACE}) <> ''",
            name=op.f("ck_transactions_description_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"source_id IS NULL OR btrim(source_id, {WHITESPACE}) <> ''",
            name=op.f("ck_transactions_source_id_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"fingerprint IS NULL OR btrim(fingerprint, {WHITESPACE}) <> ''",
            name=op.f("ck_transactions_fingerprint_is_not_blank"),
        ),
        sa.CheckConstraint(
            f"origin IN ({ORIGINS})", name=op.f("ck_transactions_origin_is_one_of_three")
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
            name=op.f("fk_transactions_household_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_transactions_account_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transactions")),
    )
    # `ACC-R25`: the two identities of a transaction, each unique within its account and each
    # limited
    # to the rows that carry the key at all, because a manual row carries neither (`ACC-R18`).
    op.create_index(
        op.f("uq_transactions_a_source_id_in_its_account"),
        TRANSACTIONS,
        ["account_id", "source_id"],
        unique=True,
        postgresql_where=sa.text("source_id IS NOT NULL"),
    )
    op.create_index(
        op.f("uq_transactions_a_fingerprint_in_its_account"),
        TRANSACTIONS,
        ["account_id", "fingerprint"],
        unique=True,
        postgresql_where=sa.text("fingerprint IS NOT NULL"),
    )
    # `ACC-R35`: the list reads one account newest first, the creation time settling two rows on a
    # day.
    op.create_index(
        op.f("ix_transactions_account_id_posted_date_created_at"),
        TRANSACTIONS,
        ["account_id", sa.text("posted_date DESC"), sa.text("created_at DESC")],
    )

    op.create_table(
        TRANSACTION_SPLITS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("transaction_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("category_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "amount_minor <> 0", name=op.f("ck_transaction_splits_a_part_is_never_zero")
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name=op.f("fk_transaction_splits_transaction_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transaction_splits")),
    )

    op.create_table(
        TRANSFER_LINKS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("transaction_a_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("transaction_b_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "transaction_a_id <> transaction_b_id",
            name=op.f("ck_transfer_links_a_link_joins_two_transactions"),
        ),
        sa.ForeignKeyConstraint(
            ["transaction_a_id"],
            ["transactions.id"],
            name=op.f("fk_transfer_links_transaction_a_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_b_id"],
            ["transactions.id"],
            name=op.f("fk_transfer_links_transaction_b_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transfer_links")),
    )
    # The pair, whichever way round it was written down.
    op.create_index(
        op.f("uq_transfer_links_the_pair"),
        TRANSFER_LINKS,
        [
            sa.text("least(transaction_a_id, transaction_b_id)"),
            sa.text("greatest(transaction_a_id, transaction_b_id)"),
        ],
        unique=True,
    )

    op.create_table(
        ACCOUNT_GRANTS,
        sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_account_grants_account_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["member_id"],
            ["members.id"],
            name=op.f("fk_account_grants_member_id"),
            ondelete="RESTRICT",
        ),
        # `ACC-R10`: the pair is the record, so the same access cannot be granted twice.
        sa.PrimaryKeyConstraint("account_id", "member_id", name=op.f("pk_account_grants")),
    )

    # `ACC-R31`, `ACC-R32`, `ACC-R27`: the two rules about a group of rows, deferred to the commit.
    op.execute(sa.text(SPLITS_MATCH_FUNCTION))
    op.execute(sa.text(ONE_TO_ONE_FUNCTION))
    op.execute(
        sa.text(
            "CREATE CONSTRAINT TRIGGER transactions_keep_their_splits_whole"
            " AFTER INSERT OR UPDATE ON transactions"
            " DEFERRABLE INITIALLY DEFERRED"
            " FOR EACH ROW EXECUTE FUNCTION spendle_splits_match_their_transaction()"
        )
    )
    op.execute(
        sa.text(
            "CREATE CONSTRAINT TRIGGER transaction_splits_match_their_transaction"
            " AFTER INSERT OR UPDATE OR DELETE ON transaction_splits"
            " DEFERRABLE INITIALLY DEFERRED"
            " FOR EACH ROW EXECUTE FUNCTION spendle_splits_match_their_transaction()"
        )
    )
    op.execute(
        sa.text(
            "CREATE CONSTRAINT TRIGGER transfer_links_are_one_to_one"
            " AFTER INSERT OR UPDATE ON transfer_links"
            " DEFERRABLE INITIALLY DEFERRED"
            " FOR EACH ROW EXECUTE FUNCTION spendle_keep_transfer_links_one_to_one()"
        )
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
