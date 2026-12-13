"""A connection records the way it reads: `SYN-R58`, and the credential only a synced one holds.

Revision ID: 0029_a_connection_has_a_way
Revises: 0028_paid_through_links
Create Date: 2026-12-13

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/sync/adapters/tables.py`, and
`backend/tests/integration/sync/test_schema.py` writes its rows through that metadata against a
database this revision built, so the two drift apart only if a test says so.

**Why this exists.** A connection could only ever read by sync, because every service the
specification knew read that way. PayPal offers two ways (`PPL-R01`): its API with a client ID and
secret, or its *Activity download* CSV, which needs no credential at all. The way is chosen when the
connection is made and never changes, so it is a column, and the second constraint is the rule that
comes with it.

**Every row already stored reads by sync**, which is what the column's default says: the value is
`SYNC` for every existing row and for a row written without one, so the column arrives NOT NULL in a
single statement and no household's connections change how they are read.

**The second constraint is the interesting one, and it is a restatement.** `0008` wrote
`ck_connections_a_removed_connection_holds_no_credential` as `(state = 'DISCONNECTED') =
(encrypted_access_url IS NULL)`, which says a connection holds a credential exactly while it is
live. A connection by `FILE` is live and holds none at all, so that statement is no longer true,
and `SYN-R58`'s own rule is what it becomes: the credential is gone exactly when the connection is
removed *or* reads files. The old check is dropped and a new one created rather than the old one
widened in place, for the reason `0028` records: a check constraint cannot be altered, and a name
that described the narrower rule would then be a lie.

**And the service list grows.** `0027` wrote `ck_connections_service_is_one_spendle_knows` as
`service IN ('SIMPLEFIN')`, and a PayPal connection is unstoreable until the list holds it. That
check is dropped and recreated with both words — the same shape, the same name, one more value —
because the amendment of 2026-12-13 restated `SYN-R53` to make the list `SIMPLEFIN` and `PAYPAL`.

**The name is short on purpose.** `alembic_version.version_num` is a `varchar` of 32 (`OPS-R07`,
which this repository has hit three times now — this revision's own first name,
`0029_a_connection_records_its_way`, is 33 characters and was refused by the database), so the
revision says what it does in the fewest words the house style allows.

**`0028` is not edited.** Nothing else about the table moves: no other column, no index, no key and
no row.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0029_a_connection_has_a_way"
down_revision: str | None = "0028_paid_through_links"
branch_labels: str | None = None
depends_on: str | None = None

CONNECTIONS = "connections"
#: `SYN-R58`: the ways this version knows, written out as a snapshot of the schema's history must
#: be. The application's copy is `spendle.sync.domain.ways`, and the check below is what holds the
#: two together: a way the domain does not hold cannot be stored.
WAYS = "'SYNC', 'FILE'"
#: `SYN-R58`: what every connection stored before this revision reads by, and what a SimpleFIN one
#: always reads by.
DEFAULT_WAY = "SYNC"
#: `SYN-R53`: the services this version knows, restated by this revision to add the second. The
#: application's copy is `spendle.sync.domain.services`, and the recreated check is what holds the
#: two together: a service the domain does not hold cannot be stored.
SERVICES = "'SIMPLEFIN', 'PAYPAL'"
#: `SYN-R12`, `SYN-R58`: the check this revision restates, and the one that replaces it.
THE_OLD_CREDENTIAL_CHECK = "ck_connections_a_removed_connection_holds_no_credential"
THE_NEW_CREDENTIAL_CHECK = "ck_connections_only_a_connection_that_syncs_holds_a_credential"
THE_SERVICE_CHECK = "ck_connections_service_is_one_spendle_knows"


def upgrade() -> None:
    """`SYN-R58`, `SYN-R53`: the column, its value for every row already stored, and the two rules.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies
    the naming convention of `spendle.sync.adapters.tables` to a name that is already final.
    """
    op.add_column(
        CONNECTIONS,
        sa.Column(
            "way",
            sa.Text(),
            nullable=False,
            server_default=sa.text(f"'{DEFAULT_WAY}'"),
        ),
    )
    op.create_check_constraint(
        op.f("ck_connections_way_is_one_of_two"), CONNECTIONS, f"way IN ({WAYS})"
    )
    # `SYN-R12`, `SYN-R58`: the credential is gone exactly when the connection is removed or reads
    # files. Dropped and recreated rather than widened in place, because a check constraint cannot
    # be altered and the old name described the narrower rule.
    op.drop_constraint(op.f(THE_OLD_CREDENTIAL_CHECK), CONNECTIONS, type_="check")
    op.create_check_constraint(
        op.f(THE_NEW_CREDENTIAL_CHECK),
        CONNECTIONS,
        "(encrypted_access_url IS NULL) = (state = 'DISCONNECTED' OR way = 'FILE')",
    )
    # `SYN-R53`: the list of services this version knows, restated to hold both of them.
    op.drop_constraint(op.f(THE_SERVICE_CHECK), CONNECTIONS, type_="check")
    op.create_check_constraint(op.f(THE_SERVICE_CHECK), CONNECTIONS, f"service IN ({SERVICES})")


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
