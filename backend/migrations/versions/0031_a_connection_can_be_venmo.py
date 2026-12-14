"""A connection can be made with Venmo: `SYN-R53`'s list, restated to hold the third service.

Revision ID: 0031_a_connection_can_be_venmo
Revises: 0030_an_eighth_attempt_outcome
Create Date: 2026-12-13

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/sync/adapters/tables.py`, and
`backend/tests/integration/sync/test_schema.py` writes its rows through that metadata against a
database this revision built, so the two drift apart only if a test says so.

**Why this exists.** Venmo is the third service a connection can be made with
(`specs/015-venmo.md`, `docs/amendments/015-venmo-the-statement-file-and-the-wallet.md`, D70), and
`0029` wrote the check that holds the column to the list this version knows as `'SIMPLEFIN',
'PAYPAL'`. A Venmo connection is unstoreable until the list holds it, so the check is dropped and
recreated with all three words — the same shape, the same name, one more value — because the
amendment of 2026-12-13 restated `SYN-R53` to make the list three services.

**Nothing else about the table moves.** Venmo has one way in and it is a file, which `0029`'s `way`
column and its credential check already hold: no new column arrives, because a connection by file
is one this schema already describes. No row is touched, and the column's default is still
`SIMPLEFIN` — every connection stored before this revision was a SimpleFIN one.

**The name is short on purpose.** `alembic_version.version_num` is a `varchar` of 32 (`OPS-R07`,
which this repository has hit three times now), so the revision says what it does in the fewest
words the house style allows.

**`0030` is not edited.** Nothing else about the table moves: no other column, no index, no key and
no row.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

from alembic import op

revision: str = "0031_a_connection_can_be_venmo"
down_revision: str | None = "0030_an_eighth_attempt_outcome"
branch_labels: str | None = None
depends_on: str | None = None

CONNECTIONS = "connections"
#: `SYN-R53`: the services this version knows, written out as a snapshot of the schema's history
#: must be. The application's copy is `spendle.sync.domain.services`, and the recreated check is
#: what holds the two together: a service the domain does not hold cannot be stored.
SERVICES = "'SIMPLEFIN', 'PAYPAL', 'VENMO'"
#: `SYN-R53`: the check this revision restates. Dropped and recreated rather than widened in place,
#: because a check constraint cannot be altered.
THE_SERVICE_CHECK = "ck_connections_service_is_one_spendle_knows"


def upgrade() -> None:
    """`SYN-R53`: the list of services this version knows, restated to hold all three of them.

    The name is wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies the
    naming convention of `spendle.sync.adapters.tables` to a name that is already final.
    """
    op.drop_constraint(op.f(THE_SERVICE_CHECK), CONNECTIONS, type_="check")
    op.create_check_constraint(op.f(THE_SERVICE_CHECK), CONNECTIONS, f"service IN ({SERVICES})")


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
