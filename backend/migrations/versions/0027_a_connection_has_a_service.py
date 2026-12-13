"""A connection records the service it was made with: `SYN-R53`, and `SYN-R06`'s number per service.

Revision ID: 0027_a_connection_has_a_service
Revises: 0026_tag_names_with_spaces
Create Date: 2026-12-12

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application. The
application's view of the same schema is `spendle/sync/adapters/tables.py`, and
`backend/tests/integration/sync/test_schema.py` writes its rows through that metadata against a
database this revision built, so the two drift apart only if a test says so.

**Why this exists.** Every connection was a SimpleFIN one and nothing recorded it, because SimpleFIN
was the only service the specification knew. The user asked on 2026-12-12 for the connections screen
to hold one tile per service and a page for each one, and for the limit to belong to a service rather
than to the household (`docs/amendments/003-simplefin-connections-table-and-services.md`, D66). A row
therefore records the service it was made with, and `SYN-R06` counts that service's connections.

**Every row already stored is a SimpleFIN one**, which is what the column's default says: the value
is `SIMPLEFIN` for every existing row and for a row written without one, so the column arrives NOT
NULL in a single statement and a household's connections all gain the service they really had. The
check beside it holds the column to the list this version knows, so a service the code cannot read is
unstoreable rather than merely unlikely; a later specification adds its own value in its own
revision.

**The name is short on purpose.** `alembic_version.version_num` is a `varchar` of 32 (`OPS-R07`,
which this repository has hit twice), so the revision says what it does in the fewest words the house
style allows.

**`0026` is not edited.** Nothing else about the table moves: no other column, no index, no key and
no row.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0027_a_connection_has_a_service"
down_revision: str | None = "0026_tag_names_with_spaces"
branch_labels: str | None = None
depends_on: str | None = None

CONNECTIONS = "connections"
#: `SYN-R53`: the services this version knows, written out as a snapshot of the schema's history must
#: be. The application's copy is `spendle.sync.domain.services`, and the check below is what holds
#: the two together: a service the domain does not hold cannot be stored.
SERVICES = "'SIMPLEFIN'"
#: `SYN-R53`: what every connection stored before this revision was made with.
DEFAULT_SERVICE = "SIMPLEFIN"


def upgrade() -> None:
    """`SYN-R53`, `SYN-R06`: the column, its value for every row already stored, and the fixed list.

    The names are wrapped in `op.f` for the reason slice 1.2 recorded: without it Alembic applies the
    naming convention of `spendle.sync.adapters.tables` to a name that is already final.
    """
    op.add_column(
        CONNECTIONS,
        sa.Column(
            "service",
            sa.Text(),
            nullable=False,
            server_default=sa.text(f"'{DEFAULT_SERVICE}'"),
        ),
    )
    op.create_check_constraint(
        op.f("ck_connections_service_is_one_spendle_knows"), CONNECTIONS, f"service IN ({SERVICES})"
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
