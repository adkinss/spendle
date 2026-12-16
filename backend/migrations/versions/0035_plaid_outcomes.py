"""Two more attempt outcomes, for the two Plaid refusals that carry their own sentence: `PLD-R18`.

Revision ID: 0035_plaid_outcomes
Revises: 0034_plaid_sync_facts
Create Date: 2026-12-16

`PLD-R18` reads a Plaid answer by its `error_code`, and `PLD-R19` gives two of the answers that
leave `NEEDS_ATTENTION` a sentence of their own: keys that Plaid refuses (which name the Plaid page)
and a bank with more history than Plaid will send (which says Spendle cannot read it). `REFUSED`
cannot hold either, because a state's sentence is chosen by the outcome that left it, exactly as
`0030_an_eighth_attempt_outcome` did for PayPal's refused permission.

`connections.last_attempt_outcome` is the column an attempt's outcome is kept in. This revision
drops the check `0030` wrote and writes one allowing ten words, under a name that says ten. It is
dropped and recreated because PostgreSQL has no "alter check". Nothing else changes: no column, no
index and no row. `spendle/sync/adapters/tables.py` is the same change seen from the application,
and `tests/integration/sync/test_schema.py` holds the two together.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

from alembic import op

revision: str = "0035_plaid_outcomes"
down_revision: str | None = "0034_plaid_sync_facts"
branch_labels: str | None = None
depends_on: str | None = None

CONNECTIONS = "connections"
#: The check `0030` wrote. The full name is written out, because `op.f` says the name is already
#: formatted and no naming convention may prefix it a second time.
THE_OUTCOME_CHECK = "ck_connections_an_attempt_outcome_is_one_of_eight"
THE_NEW_OUTCOME_CHECK = "ck_connections_an_attempt_outcome_is_one_of_ten"
# The ten words, written out as a snapshot of the schema's history must be: `PLD-R18`'s two are last.
OUTCOMES = (
    "'SUCCEEDED', 'PAYMENT_REQUIRED', 'CREDENTIAL_REFUSED', 'REFUSED', 'UNAVAILABLE', 'UNREADABLE',"
    " 'REPORTED_AN_ERROR', 'NOT_AUTHORIZED', 'PLAID_KEYS_REFUSED', 'PLAID_HISTORY_TOO_LARGE'"
)


def upgrade() -> None:
    """`PLD-R18`: the check allows the two outcomes a Plaid answer can leave."""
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
