"""A household keeps the hour its daily backup runs at: `OPS-R18`, `OPS-R32` (slice 9.4).

Revision ID: 0020_a_household_backup_hour
Revises: 0019_job_runs
Create Date: 2026-12-05

`OPS-R18` says a backup runs daily "at the household's backup hour", and `OPS-R32` names that hour
as one of the household's own settings, beside the sync hour revision `0010` gave it. Until now
the hour existed only as an instance setting (`DEFAULT_BACKUP_HOUR`), which is a deployer's value
rather than an Owner's; this revision gives the household the column that makes the rule its own,
and it is the second of the two hours the worker's four jobs are timed by (`OPS-R16`).

The column is `NOT NULL` with a server default of 3, so a household that already exists is given
the hour `.env.example` documents as the default without a value being invented row by row, and the
check is the range `OPS-R32` means by "an hour": 0 to 23 on the household's own clock. The
application's `spendle/identity/adapters/tables.py` is the same change seen from the code, and
`tests/integration/identity/test_schema.py` holds the two together — it holds *both* hours, in
fact, because this is the first revision whose test asks about either.

Nothing else changes: no other column, no index and no row. A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0020_a_household_backup_hour"
down_revision: str | None = "0019_job_runs"
branch_labels: str | None = None
depends_on: str | None = None

HOUSEHOLDS = "households"
#: `OPS-R18`: the hour a household starts with, which is `.env.example`'s `DEFAULT_BACKUP_HOUR`.
DEFAULT_BACKUP_HOUR = 3


def upgrade() -> None:
    """`OPS-R18`, `OPS-R32`: the household holds the hour its daily backup runs at."""
    op.add_column(
        HOUSEHOLDS,
        sa.Column(
            "backup_hour",
            sa.Integer,
            nullable=False,
            server_default=sa.text(str(DEFAULT_BACKUP_HOUR)),
        ),
    )
    op.create_check_constraint(
        "ck_households_backup_hour_is_an_hour_of_the_day",
        HOUSEHOLDS,
        "backup_hour BETWEEN 0 AND 23",
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
