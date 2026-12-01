"""A seventh attempt outcome, for the answer that names its own failure: `SYN-R41` (slice 3.7).

Revision ID: 0009_a_seventh_attempt_outcome
Revises: 0008_connections_and_sync
Create Date: 2026-12-01

`SYN-R41` is a partial failure: the call worked and the answer named one of its connections as one
it could not serve. Slice 3.7 records that as an outcome of its own, `REPORTED_AN_ERROR`, rather
than folding it into `REFUSED` — a status Spendle cannot use and an answer that named its own
failure are different things, and the second is the one the spec gives a rule to.

`connections.last_attempt_outcome` is the column an attempt's outcome is kept in, and `0008` wrote
its check with the six words that existed then, so this revision replaces that check with one
allowing seven. It is dropped and recreated rather than widened in place, because PostgreSQL has no
"alter check" and because the constraint's own name says how many words it allows: a name saying
`six` over a list of seven would be exactly the kind of quiet lie a migration exists to prevent.

Nothing else changes — no column, no index and no row — and `spendle/sync/adapters/tables.py` is
the same change seen from the application, so `tests/integration/sync/test_schema.py` holds the two
together.

**The revision id is short for a reason.** `alembic_version.version_num` is `varchar(32)`, so a
name longer than that is refused when Alembic writes the version down — found here by a run rather
than by reading, because the first draft of this file was called
`0009_an_attempt_outcome_is_one_of_seven` and every test that builds a database failed on
`value too long for type character varying(32)`. The file's name and its `revision` are the same
string, as every other revision's are.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

from alembic import op

revision: str = "0009_a_seventh_attempt_outcome"
down_revision: str | None = "0008_connections_and_sync"
branch_labels: str | None = None
depends_on: str | None = None

CONNECTIONS = "connections"
# The seven words, written out as a snapshot of the schema's history must be: `SYN-R41`'s own is
# last, because it is the one this revision is about. The order of the rest is `0008`'s.
OUTCOMES = (
    "'SUCCEEDED', 'PAYMENT_REQUIRED', 'CREDENTIAL_REFUSED', 'REFUSED', 'UNAVAILABLE', 'UNREADABLE',"
    " 'REPORTED_AN_ERROR'"
)


def upgrade() -> None:
    """`SYN-R41`: the check allows the outcome an answer that named its own failure leaves."""
    op.drop_constraint(
        "ck_connections_an_attempt_outcome_is_one_of_six", CONNECTIONS, type_="check"
    )
    op.create_check_constraint(
        "ck_connections_an_attempt_outcome_is_one_of_seven",
        CONNECTIONS,
        f"last_attempt_outcome IS NULL OR last_attempt_outcome IN ({OUTCOMES})",
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
