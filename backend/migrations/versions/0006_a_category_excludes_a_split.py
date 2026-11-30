"""One way of counting, not two: the schema's own half of `ACC-R33`, added by slice 2.6.

Revision ID: 0006_a_category_excludes_a_split
Revises: 0005_transfer_dismissals
Create Date: 2026-11-29

`0004` made the count and the sum of a split a deferred constraint trigger (`ACC-R31`, `ACC-R32`).
`ACC-R33` is the third rule of the same family — a transaction carries a category set directly or a
split, never both, "so a transaction is counted once and in one way" — and it belongs in the same
function, because it is a fact about the transaction and the rows of its split at once, which is
exactly what a table constraint cannot express. This revision therefore replaces the function with one
that also refuses a commit in which a categorised transaction holds parts, and neither creates nor
drops a trigger: `transactions_keep_their_splits_whole` and
`transaction_splits_match_their_transaction` both call it.

The function is written out in full because PostgreSQL replaces a function whole: the previous body
has to be here to be kept, and the added branch is the one at the end.

What the check must *not* do is stand in the way of `ACC-R33`'s clearing, and that is why it is
deferred. "Setting one SHALL clear the other" is two changes in one commit — the parts go as the
category arrives, or the category goes as the parts arrive — and a check that fired on the statement
rather than at the commit would refuse the very change the rule asks for. `tests/integration/
accounts/test_schema.py` holds both directions, and its `ACC-R33` test is what keeps them working.

A downgrade is refused (`OPS-R08`), as every revision in this chain is.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0006_a_category_excludes_a_split"
down_revision: str | None = "0005_transfer_dismissals"
branch_labels: str | None = None
depends_on: str | None = None

# `ACC-R31`, `ACC-R32` and `ACC-R33` as DDL, replacing the body `0004` created. One function serves
# both triggers, so the branch on `TG_TABLE_NAME` is what lets it: a `transactions` row has no
# `transaction_id`, and a `transaction_splits` row has no `id` worth reading here.
SPLITS_MATCH_FUNCTION = """
CREATE OR REPLACE FUNCTION spendle_splits_match_their_transaction() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    whole_transaction uuid;
    parts integer;
    parts_total bigint;
    whole_amount bigint;
    whole_category uuid;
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

    SELECT amount_minor, category_id INTO whole_amount, whole_category
        FROM transactions WHERE id = whole_transaction;
    IF whole_amount IS NULL THEN
        RETURN NULL;
    END IF;
    IF parts_total <> whole_amount THEN
        RAISE EXCEPTION 'the parts of a split sum to the transaction (ACC-R32)'
            USING ERRCODE = 'check_violation';
    END IF;
    -- `ACC-R33`: a transaction counted one way and not two. Both clearings pass this, because a
    -- deferred check sees the commit's own state rather than the statement's.
    IF whole_category IS NOT NULL THEN
        RAISE EXCEPTION 'a transaction carries a category or a split, not both (ACC-R33)'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END
$$;
"""


def upgrade() -> None:
    """`ACC-R33`: the function's body, with the branch that refuses a category beside a split."""
    op.execute(sa.text(SPLITS_MATCH_FUNCTION))


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
