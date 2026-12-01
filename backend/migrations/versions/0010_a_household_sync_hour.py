"""A household keeps the hour its daily sync runs at: `SYN-R21` (slice 3.8).

Revision ID: 0010_a_household_sync_hour
Revises: 0009_a_seventh_attempt_outcome
Create Date: 2026-12-01

`SYN-R21` says a sync runs once a day for each active connection *at the household's sync hour*,
which defaults to 06:00 in the household's own time zone and is set by an Owner. Until now the hour
existed only as an instance setting (`DEFAULT_SYNC_HOUR`), which is a deployer's value rather than
an Owner's; this revision gives the household the column that makes the rule its own.

The column is `NOT NULL` with a server default of 6, so a household that already exists is given the
hour the spec names as the default without a value being invented row by row, and the check is the
range `SYN-R21` means by "an hour": 0 to 23 on the household's own clock. The application's
`spendle/identity/adapters/tables.py` is the same change seen from the code, and
`tests/integration/identity/test_schema.py` holds the two together.

Nothing else changes: no other column, no index and no row. A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0010_a_household_sync_hour"
down_revision: str | None = "0009_a_seventh_attempt_outcome"
branch_labels: str | None = None
depends_on: str | None = None

HOUSEHOLDS = "households"
#: `SYN-R21`: the hour a household starts with, which is `.env.example`'s `DEFAULT_SYNC_HOUR`.
DEFAULT_SYNC_HOUR = 6


def upgrade() -> None:
    """`SYN-R21`, `SYN-R46`: the household holds the hour its daily sync runs at."""
    op.add_column(
        HOUSEHOLDS,
        sa.Column(
            "sync_hour",
            sa.Integer,
            nullable=False,
            server_default=sa.text(str(DEFAULT_SYNC_HOUR)),
        ),
    )
    op.create_check_constraint(
        "ck_households_sync_hour_is_an_hour_of_the_day",
        HOUSEHOLDS,
        "sync_hour BETWEEN 0 AND 23",
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
