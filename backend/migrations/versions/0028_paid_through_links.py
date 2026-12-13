"""A purchase paid through a wallet, and the `WALLET` type: `ACC-R02`, `ACC-R72`, `ACC-R73`.

Revision ID: 0028_paid_through_links
Revises: 0027_a_connection_has_a_service
Create Date: 2026-12-12

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/accounts/adapters/tables.py`, and
`backend/tests/integration/accounts/test_schema.py` writes its rows through that metadata against a
database this revision built, so the two drift apart only if a test says so.

**Why this exists.** The user asked on 2026-12-12 for a purchase in a wallet to be linked to the
bank or card row that funded it
(`docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, D67). Three things are the
schema's:

- **`WALLET`, a seventh account type** (`ACC-R02`). The check `0004` wrote allows six words, so this
  revision drops it and creates one allowing seven — dropped and recreated rather than widened in
  place, because PostgreSQL has no "alter check" and because the constraint's own name says how many
  words it allows: a name saying `six` over a list of seven would be exactly the kind of quiet lie a
  migration exists to prevent (`0009` is the same change made for `SYN-R41`).
- **`paid_through_links`**, the pair itself (`ACC-R72`). Its two ends are *not* equal halves as a
  transfer's are — the row in the `WALLET` account is the purchase and the other is the funding — so
  the columns say which is which and the unique index is over the ordered pair. Which of the two
  accounts is a wallet is not something a table can see, so that half of `ACC-R72` stays the
  domain's (`spendle.accounts.domain.paid_through`).
- **`paid_through_dismissals`**, the answer `ACC-R76` lets a member give, shaped like the transfer's
  own: the pair either way round is one answer.

**`ACC-R73` is one rule over both link tables**, and that is why the transfer's trigger function is
replaced rather than left alone: a unique index cannot reach across two tables, so
`spendle_keep_transfer_links_one_to_one` now refuses a transfer over a row that is in a paid-through
pair as well, and `spendle_keep_paid_through_links_one_to_one` is its twin for the new table. Both
are deferred constraint triggers, as `0004`'s are, because a link may still be removed and another
made in one commit's work.

Nothing else moves: no other column, no index of another table and no row. The keys to `members`
leave this area, as every key to it does (`0004`).

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0028_paid_through_links"
down_revision: str | None = "0027_a_connection_has_a_service"
branch_labels: str | None = None
depends_on: str | None = None

ACCOUNTS = "accounts"
TRANSACTIONS = "transactions"
PAID_THROUGH_LINKS = "paid_through_links"
PAID_THROUGH_DISMISSALS = "paid_through_dismissals"

# `ACC-R02`: the seven types, written out as a snapshot of the schema's history must be. The seventh
# is this revision's, and it is last among the added ones because the other six are `0004`'s order.
TYPES = "'CHECKING', 'SAVINGS', 'CREDIT_CARD', 'CASH', 'LOAN', 'WALLET', 'OTHER'"

# `ACC-R73`: a row is an end of one link at most, of either kind. The transfer's function is
# replaced so that it reads both link tables; the trigger that already calls it is left alone.
ONE_TO_ONE_FUNCTION = """
CREATE OR REPLACE FUNCTION spendle_keep_transfer_links_one_to_one() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM transfer_links
        WHERE id <> NEW.id
          AND (transaction_a_id IN (NEW.transaction_a_id, NEW.transaction_b_id)
               OR transaction_b_id IN (NEW.transaction_a_id, NEW.transaction_b_id))
    ) OR EXISTS (
        SELECT 1 FROM paid_through_links
        WHERE purchase_transaction_id IN (NEW.transaction_a_id, NEW.transaction_b_id)
           OR funding_transaction_id IN (NEW.transaction_a_id, NEW.transaction_b_id)
    ) THEN
        RAISE EXCEPTION 'a transaction is an end of one link at most (ACC-R73)'
            USING ERRCODE = 'unique_violation';
    END IF;
    RETURN NULL;
END
$$;
"""

#: `ACC-R73`: the same rule from the new table, whose two ends are the purchase and the funding.
PAID_THROUGH_ONE_TO_ONE_FUNCTION = """
CREATE OR REPLACE FUNCTION spendle_keep_paid_through_links_one_to_one() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM paid_through_links
        WHERE id <> NEW.id
          AND (purchase_transaction_id IN (NEW.purchase_transaction_id, NEW.funding_transaction_id)
               OR funding_transaction_id IN (
                   NEW.purchase_transaction_id, NEW.funding_transaction_id))
    ) OR EXISTS (
        SELECT 1 FROM transfer_links
        WHERE transaction_a_id IN (NEW.purchase_transaction_id, NEW.funding_transaction_id)
           OR transaction_b_id IN (NEW.purchase_transaction_id, NEW.funding_transaction_id)
    ) THEN
        RAISE EXCEPTION 'a transaction is an end of one link at most (ACC-R73)'
            USING ERRCODE = 'unique_violation';
    END IF;
    RETURN NULL;
END
$$;
"""


def upgrade() -> None:
    """`ACC-R02`, `ACC-R72`, `ACC-R73`: the seventh type, the two tables, and the one-link rule.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies
    the naming convention of `spendle.accounts.adapters.tables` to a name that is already final.
    """
    op.drop_constraint("ck_accounts_type_is_one_of_six", ACCOUNTS, type_="check")
    op.create_check_constraint(
        op.f("ck_accounts_type_is_one_of_seven"), ACCOUNTS, f"type IN ({TYPES})"
    )

    op.create_table(
        PAID_THROUGH_LINKS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("purchase_transaction_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("funding_transaction_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "purchase_transaction_id <> funding_transaction_id",
            name=op.f("ck_paid_through_links_a_link_joins_two_transactions"),
        ),
        sa.ForeignKeyConstraint(
            ["purchase_transaction_id"],
            [f"{TRANSACTIONS}.id"],
            name=op.f("fk_paid_through_links_purchase_transaction_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["funding_transaction_id"],
            [f"{TRANSACTIONS}.id"],
            name=op.f("fk_paid_through_links_funding_transaction_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_paid_through_links")),
    )
    # One purchase, one funding, one link. The pair is *ordered* here, unlike a transfer's: the two
    # ends have roles, so the same two ids the other way round are a different row (`ACC-R72`).
    op.create_index(
        op.f("uq_paid_through_links_the_pair"),
        PAID_THROUGH_LINKS,
        ["purchase_transaction_id", "funding_transaction_id"],
        unique=True,
    )

    op.create_table(
        PAID_THROUGH_DISMISSALS,
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("transaction_a_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("transaction_b_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("dismissed_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "transaction_a_id <> transaction_b_id",
            name=op.f("ck_paid_through_dismissals_a_dismissal_is_about_two_transactions"),
        ),
        sa.ForeignKeyConstraint(
            ["transaction_a_id"],
            [f"{TRANSACTIONS}.id"],
            name=op.f("fk_paid_through_dismissals_transaction_a_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_b_id"],
            [f"{TRANSACTIONS}.id"],
            name=op.f("fk_paid_through_dismissals_transaction_b_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_paid_through_dismissals")),
    )
    # A dismissal names no roles, so the pair either way round is one answer (`ACC-R76`).
    op.create_index(
        op.f("uq_paid_through_dismissals_the_pair"),
        PAID_THROUGH_DISMISSALS,
        [
            sa.text("least(transaction_a_id, transaction_b_id)"),
            sa.text("greatest(transaction_a_id, transaction_b_id)"),
        ],
        unique=True,
    )

    # `ACC-R73`: one rule over both link tables, so the transfer's function is replaced and a second
    # constraint trigger is created on the new table. Both wait for the commit (`ACC-R29`,
    # `ACC-R75`).
    op.execute(sa.text(ONE_TO_ONE_FUNCTION))
    op.execute(sa.text(PAID_THROUGH_ONE_TO_ONE_FUNCTION))
    op.execute(
        sa.text(
            "CREATE CONSTRAINT TRIGGER paid_through_links_are_one_to_one"
            " AFTER INSERT OR UPDATE ON paid_through_links"
            " DEFERRABLE INITIALLY DEFERRED"
            " FOR EACH ROW EXECUTE FUNCTION spendle_keep_paid_through_links_one_to_one()"
        )
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
