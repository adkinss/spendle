"""A household keeps whether its logs are detailed: `OPS-R38`, `OPS-R32` (slice 9.7).

Revision ID: 0021_a_household_log_detail
Revises: 0020_a_household_backup_hour
Create Date: 2026-12-05

`OPS-R38` says a raise in log detail for debugging is a setting an Owner turns on, and the amendment
of 2026-12-05 (`docs/amendments/009-operations-log-detail.md`) made it the fifth setting `OPS-R32`
names. The `detail` flag already exists in the logging adapter; what the household lacked was the
column that decides it, so this revision adds one, `NOT NULL` with a server default of off.

Off is the safe value and the level `OPS-R37` states: the normal level writes no transaction
description, an amount, an account name or an institution name, so a household that already exists
is given that value rather than a null or a raise. Nothing else changes: no other column, no index
and no row. A downgrade is refused (`OPS-R08`).

**The revision id is 27 characters because Alembic's own table is `varchar(32)`.** The first name
for this revision was `0021_a_household_detailed_logging`, which is 33, and the migration step
stopped with `value too long for type character varying(32)` on its own `UPDATE alembic_version` —
found by running the tests against a real database rather than by reading the file.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0021_a_household_log_detail"
down_revision: str | None = "0020_a_household_backup_hour"
branch_labels: str | None = None
depends_on: str | None = None

HOUSEHOLDS = "households"


def upgrade() -> None:
    """`OPS-R38`, `OPS-R32`: the household holds whether its logs carry the extra detail."""
    op.add_column(
        HOUSEHOLDS,
        sa.Column(
            "detailed_logging",
            sa.Boolean,
            nullable=False,
            server_default=sa.text("false"),
        ),
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
