"""An eighth attempt outcome, for the refusal that carries its own sentence: `PPL-R18` (slice 23.5).

Revision ID: 0030_an_eighth_attempt_outcome
Revises: 0029_a_connection_has_a_way
Create Date: 2026-12-13

`PPL-R18` reads a `403 NOT_AUTHORIZED` as PayPal's app not being allowed to search transactions, and
`PPL-R19` gives that refusal a sentence of its own — what the Owner has to do is turn Transaction
search on in the PayPal developer dashboard. `REFUSED` cannot hold it: a `403` Spendle cannot name
and a `403` that names a permission are two different things, and only the second is a state a
screen has words for.

`connections.last_attempt_outcome` is the column an attempt's outcome is kept in, and
`0029_a_connection_has_a_way` left the check `0009_a_seventh_attempt_outcome` wrote, so this
revision replaces that check with one allowing eight. It is dropped and recreated rather than
widened in place, because PostgreSQL has no "alter check" and because the constraint's own name says
how many words it allows: a name saying `seven` over a list of eight would be exactly the kind of
quiet lie a migration exists to prevent.

Nothing else changes — no column, no index and no row — and `spendle/sync/adapters/tables.py` is the
same change seen from the application, so `tests/integration/sync/test_schema.py` holds the two
together.

**The revision id is short for the same reason `0009`'s is.** `alembic_version.version_num` is
`varchar(32)`, so a name longer than that is refused when Alembic writes the version down. The
file's name and its `revision` are the same string, as every other revision's are.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

from alembic import op

revision: str = "0030_an_eighth_attempt_outcome"
down_revision: str | None = "0029_a_connection_has_a_way"
branch_labels: str | None = None
depends_on: str | None = None

CONNECTIONS = "connections"
#: The check `0009_a_seventh_attempt_outcome` wrote, whose name says how many words it allows. The
#: full name is written out, because `op.f` says the name is already formatted and no naming
#: convention may prefix it a second time.
THE_OUTCOME_CHECK = "ck_connections_an_attempt_outcome_is_one_of_seven"
#: The check this revision writes instead, and the eight words it holds.
THE_NEW_OUTCOME_CHECK = "ck_connections_an_attempt_outcome_is_one_of_eight"
# The eight words, written out as a snapshot of the schema's history must be: `PPL-R18`'s own is
# last, because it is the one this revision is about. The order of the rest is `0009`'s.
OUTCOMES = (
    "'SUCCEEDED', 'PAYMENT_REQUIRED', 'CREDENTIAL_REFUSED', 'REFUSED', 'UNAVAILABLE', 'UNREADABLE',"
    " 'REPORTED_AN_ERROR', 'NOT_AUTHORIZED'"
)


def upgrade() -> None:
    """`PPL-R18`: the check allows the outcome a refused permission leaves."""
    op.drop_constraint(op.f(THE_OUTCOME_CHECK), CONNECTIONS, type_="check")
    op.create_check_constraint(
        op.f(THE_NEW_OUTCOME_CHECK),
        CONNECTIONS,
        f"last_attempt_outcome IS NULL OR last_attempt_outcome IN ({OUTCOMES})",
    )


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
