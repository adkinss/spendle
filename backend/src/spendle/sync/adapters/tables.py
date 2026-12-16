"""The sync area's tables: a connection, what it reports, and the record of each run.

`PLAN.md` section 3 puts the SQLAlchemy tables in the area's adapters layer, and slice 3.4 asks for
the three tables of `specs/003-simplefin.md`'s connection lifecycle — `connections`,
`connection_accounts` and `sync_runs` — with the constraints that make its rules impossible to
break. Four of those rules belong to the schema rather than to a rule in Python:

- **`SYN-R09`, `SYN-R12`**: the credential is one encrypted column, and a disconnected connection
  holds none. `(state = 'DISCONNECTED') = (encrypted_access_url IS NULL)` is what makes "the
  credential is gone when the connection is removed" a fact of the row rather than of the code that
  remembered to clear it.
- **`SYN-R47`**: a run that has not ended has no outcome, and a run that has ended has both. The
  counts are never negative, and `outcome IS NULL OR outcome IN ('SUCCEEDED', 'FAILED')` is the two
  words `SYN-R47` names.
- **`SYN-R27`**: a partial unique index over `connection_id` where the run has not ended makes "a
  second sync for the same connection while one is in progress" unstoreable, which is the schema
  holding the rule slice 3.7's sync would otherwise have to check by reading.
- **`SYN-R18`**: one reported account is one source account id on one connection, so the pair is
  unique; and a reported account maps to exactly one Spendle account, so the linked account is
  unique among the rows that carry one.

**The keys that leave this area are the migration's.** `connections` points at `households` and
`members`, and `connection_accounts` points at `accounts` — three other areas' tables. A
`ForeignKey` to another area's metadata cannot be resolved without importing that area, which the
layering rule of `PLAN.md` section 3 forbids (`tests/unit/test_layering.py`), so those columns are
declared here without a key and `FOREIGN_KEYS` below is the list the migration creates. The schema
test reads the same keys back from PostgreSQL, so a missing or a stray one fails the suite rather
than a route that trusted it.

The migration is the schema's history and this module is the application's view of it, so the tables
are written twice. `tests/integration/sync/test_schema.py` writes its rows through this metadata
against a database the migration built, and fails loudly the moment the two disagree.
"""

from __future__ import annotations

import sqlalchemy as sa

from spendle.sync.domain.connections import NAME_MAX_LENGTH
from spendle.sync.domain.services import Service
from spendle.sync.domain.states import AttemptOutcome, ConnectionState
from spendle.sync.domain.ways import Way

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)

STATE_IN = ", ".join(f"'{state.value}'" for state in ConnectionState)
OUTCOME_IN = ", ".join(f"'{outcome.value}'" for outcome in AttemptOutcome)
#: `SYN-R53`: the services a connection may have been made with, and no other in this version. The
#: list is the domain's (`spendle.sync.domain.services`), so the check the column carries and the
#: number `SYN-R06` counts by are one list rather than two.
SERVICE_IN = ", ".join(f"'{service.value}'" for service in Service)
#: `SYN-R58`: the two ways a connection may read, and no third. The list is the domain's
#: (`spendle.sync.domain.ways`), so the column's check and the rule about what a way means are one
#: list rather than two.
WAY_IN = ", ".join(f"'{way.value}'" for way in Way)
#: `SYN-R15`, `SYN-R16`: what an Owner has decided about a reported account, and nothing else. A
#: reported account the source has stopped reporting (`SYN-R45`) and one two connections share
#: (`SYN-R19`) are facts about `reported_at` and about a *pair* of rows rather than a fourth state.
MAPPING_STATES = ("UNMAPPED", "MAPPED", "IGNORED")
MAPPING_STATE_IN = ", ".join(f"'{state}'" for state in MAPPING_STATES)
#: `SYN-R47`: the two words a finished run's outcome may be, and no third.
RUN_OUTCOMES = ("SUCCEEDED", "FAILED")
RUN_OUTCOME_IN = ", ".join(f"'{outcome}'" for outcome in RUN_OUTCOMES)
#: What counts as blank: `btrim` on its own trims spaces, and a name of a tab is no name at all
#: (slice 2.2 found exactly that, and every area since writes the whitespace it means).
WHITESPACE = "E' \\t\\n\\r\\f'"


def not_blank(column: str) -> str:
    """A check that a column, when it holds anything at all, holds more than whitespace."""
    return f"btrim({column}, {WHITESPACE}) <> ''"


#: `(table, column, the column it points at, on delete)`: every key the tables themselves carry.
#:
#: The ones over `households`, `members` and `accounts` cannot appear as `ForeignKey`s in this
#: module (see the docstring above), so the migration writes them and this list is what the schema

connections = sa.Table(
    "connections",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    # `SYN-R07`: the household, which the migration's key holds to a real one.
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("name", sa.Text, nullable=False),
    # `SYN-R53`: the service the connection was made with, which is `SIMPLEFIN` for every row this
    # version writes and for every row the migration found. It is never changed afterwards.
    sa.Column(
        "service",
        sa.Text,
        nullable=False,
        server_default=sa.text(f"'{Service.SIMPLEFIN.value}'"),
    ),
    # `SYN-R58`: the way it reads, `SYNC` for every row stored before the rule and for every
    # SimpleFIN connection. It is never changed afterwards, and it decides whether a credential is
    # held at all.
    sa.Column("way", sa.Text, nullable=False, server_default=sa.text(f"'{Way.SYNC.value}'")),
    # `SYN-R09`, `SYN-R12`: the one place the credential is kept, encrypted; NULL once disconnected.
    sa.Column("encrypted_access_url", sa.Text, nullable=True),
    sa.Column(
        "state",
        sa.Text,
        nullable=False,
        server_default=sa.text(f"'{ConnectionState.ACTIVE.value}'"),
    ),
    sa.Column("created_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    # `SYN-R07`: the time of the last successful sync, and of the last attempt with what it came to.
    sa.Column("last_successful_sync_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("last_attempt_outcome", sa.Text, nullable=True),
    sa.CheckConstraint(
        f"name = btrim(name, {WHITESPACE}) AND char_length(name) BETWEEN 1 AND {NAME_MAX_LENGTH}",
        name="name_shape",
    ),
    sa.CheckConstraint(f"state IN ({STATE_IN})", name="state_is_one_of_five"),
    sa.CheckConstraint(f"service IN ({SERVICE_IN})", name="service_is_one_spendle_knows"),
    sa.CheckConstraint(f"way IN ({WAY_IN})", name="way_is_one_of_two"),
    sa.CheckConstraint(
        f"last_attempt_outcome IS NULL OR last_attempt_outcome IN ({OUTCOME_IN})",
        name="an_attempt_outcome_is_one_of_ten",
    ),
    sa.CheckConstraint(
        "(last_attempt_at IS NULL) = (last_attempt_outcome IS NULL)",
        name="an_attempt_carries_its_time_and_its_outcome",
    ),
    sa.CheckConstraint(
        f"encrypted_access_url IS NULL OR {not_blank('encrypted_access_url')}",
        name="a_stored_credential_is_not_blank",
    ),
    # `SYN-R12`, `SYN-R58`: the row says the credential is gone exactly when the connection is
    # removed or reads files. Restated by slice 23.3 — it was `(state = 'DISCONNECTED') =
    # (encrypted_access_url IS NULL)`, which no connection by file can satisfy, because such a
    # connection is live and holds no credential at all.
    sa.CheckConstraint(
        "(encrypted_access_url IS NULL)"
        f" = (state = '{ConnectionState.DISCONNECTED.value}' OR way = '{Way.FILE.value}')",
        name="only_a_connection_that_syncs_holds_a_credential",
    ),
)

#: test checks the database against. The two that stay inside this area are declared on the tables
#: below as well, and the test keeps the two sides in step by comparing this list with PostgreSQL's
#: own catalogue.
FOREIGN_KEYS: tuple[tuple[str, str, str, str], ...] = (
    ("connections", "household_id", "households.id", "RESTRICT"),
    ("connections", "created_by_member_id", "members.id", "RESTRICT"),
    ("connection_accounts", "connection_id", "connections.id", "RESTRICT"),
    ("connection_accounts", "spendle_account_id", "accounts.id", "RESTRICT"),
    ("sync_runs", "connection_id", "connections.id", "RESTRICT"),
    ("plaid_keys", "household_id", "households.id", "RESTRICT"),
    ("plaid_keys", "checked_by_member_id", "members.id", "RESTRICT"),
    ("plaid_items", "connection_id", "connections.id", "CASCADE"),
)

connection_accounts = sa.Table(
    "connection_accounts",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "connection_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("connections.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    # `SYN-R14`: the source account id, its name, its currency and its `conn_id`, as reported.
    sa.Column("source_account_id", sa.Text, nullable=False),
    sa.Column("conn_id", sa.Text, nullable=False),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("currency", sa.Text, nullable=False),
    # `SYN-R15`: the linked account an Owner mapped it to, or nothing while it is unmapped or
    # ignored. The key to `accounts` is the migration's (see the docstring above).
    sa.Column("spendle_account_id", sa.Uuid(as_uuid=False), nullable=True),
    sa.Column("state", sa.Text, nullable=False, server_default=sa.text("'UNMAPPED'")),
    # `SYN-R14`, `SYN-R45`: when the source last reported it, which is how "no longer reported by
    # the source" is read without a second table.
    sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
    # `PLD-R12`: what a service tells of an account beyond the four above, which `SYN-R19`'s twin
    # rule reads. Plaid's alone, so every other service's rows hold nothing in them.
    sa.Column("institution", sa.Text, nullable=True),
    sa.Column("mask", sa.Text, nullable=True),
    sa.Column("kind", sa.Text, nullable=True),
    sa.Column("subtype", sa.Text, nullable=True),
    # `SYN-R62`: a mapping made onto an account that exists records the newest posted date the
    # account held, and the connection that fed it before. Both belong to a mapping.
    sa.Column("switch_over_date", sa.Date, nullable=True),
    sa.Column("switched_from_connection_id", sa.Uuid(as_uuid=False), nullable=True),
    sa.CheckConstraint(
        "(switch_over_date IS NULL AND switched_from_connection_id IS NULL) OR state = 'MAPPED'",
        name="a_switch_over_belongs_to_a_mapping",
    ),
    sa.CheckConstraint(not_blank("source_account_id"), name="source_account_id_is_not_blank"),
    sa.CheckConstraint(not_blank("currency"), name="currency_is_not_blank"),
    sa.CheckConstraint(f"state IN ({MAPPING_STATE_IN})", name="state_is_one_of_three"),
    # `SYN-R15`: the state and the linked account are one fact, so an ignored account cannot name an
    # account it feeds and a mapped one cannot omit the account it feeds.
    sa.CheckConstraint(
        "(state = 'MAPPED') = (spendle_account_id IS NOT NULL)",
        name="a_mapped_account_names_the_account_it_feeds",
    ),
    # `SYN-R18`: one reported account is one source account on one connection, and one Spendle
    # account is one reported account, so neither side of the mapping can be double-booked.
    sa.UniqueConstraint(
        "connection_id", "source_account_id", name="one_reported_account_is_one_source_account"
    ),
    sa.Index(
        "uq_connection_accounts_one_reported_account_per_linked_account",
        "spendle_account_id",
        unique=True,
        postgresql_where=sa.text("spendle_account_id IS NOT NULL"),
    ),
)

sync_runs = sa.Table(
    "sync_runs",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "connection_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("connections.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    # `SYN-R47`: the start and end time, the outcome, the counts and the error text when it failed.
    sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("outcome", sa.Text, nullable=True),
    sa.Column("transactions_added", sa.Integer, nullable=False, server_default=sa.text("0")),
    sa.Column("transactions_updated", sa.Integer, nullable=False, server_default=sa.text("0")),
    sa.Column("transactions_duplicate", sa.Integer, nullable=False, server_default=sa.text("0")),
    sa.Column("transactions_rejected", sa.Integer, nullable=False, server_default=sa.text("0")),
    sa.Column("snapshots_written", sa.Integer, nullable=False, server_default=sa.text("0")),
    # `PLD-R16`: the rows the bank changed or withdrew after Spendle stored them. Plaid's alone.
    sa.Column("changed_at_bank", sa.Integer, nullable=False, server_default=sa.text("0")),
    sa.Column("withdrawn_at_bank", sa.Integer, nullable=False, server_default=sa.text("0")),
    # `SYN-R62`: the rows a moved or existing account's feed did not store, being dated on or
    # before the switch-over date.
    sa.Column("before_the_switch", sa.Integer, nullable=False, server_default=sa.text("0")),
    # `SYN-R44`, `SYN-R49`: the source's own sentence about a failure, and never a description.
    sa.Column("error_text", sa.Text, nullable=True),
    sa.CheckConstraint(f"outcome IS NULL OR outcome IN ({RUN_OUTCOME_IN})", name="outcome_is_one"),
    sa.CheckConstraint(
        "ended_at IS NULL OR ended_at >= started_at", name="a_run_ends_after_it_starts"
    ),
    # `SYN-R47`: a run that has ended has an outcome, and one still going has neither.
    sa.CheckConstraint(
        "(outcome IS NULL) = (ended_at IS NULL)", name="an_outcome_and_an_end_travel_together"
    ),
    sa.CheckConstraint(
        "transactions_added >= 0 AND transactions_updated >= 0"
        " AND transactions_duplicate >= 0 AND transactions_rejected >= 0"
        " AND snapshots_written >= 0",
        name="a_run_counts_nothing_negative",
    ),
    sa.CheckConstraint(
        "changed_at_bank >= 0 AND withdrawn_at_bank >= 0", name="a_bank_count_is_not_negative"
    ),
    sa.CheckConstraint("before_the_switch >= 0", name="the_switch_count_is_not_negative"),
    sa.CheckConstraint(
        f"error_text IS NULL OR {not_blank('error_text')}", name="an_error_text_is_not_blank"
    ),
    # `SYN-R27`: at most one run in progress per connection, so a second is unstoreable.
    sa.Index(
        "uq_sync_runs_one_run_in_progress_per_connection",
        "connection_id",
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL"),
    ),
)

#: `PLD-R01`, `PLD-R02`, `PLD-R21`: the household's one set of Plaid keys. The household is the
#: primary key, so "at most one set" is a fact of the row rather than of the code that remembered.
#: The client ID and the secret are one encrypted value (`SYN-R09`), and the time of the check and
#: the Owner who checked are what the Plaid page is told. The two keys to other areas' tables are
#: the migration's, for the reason the docstring above gives.
plaid_keys = sa.Table(
    "plaid_keys",
    metadata,
    sa.Column("household_id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("encrypted_keys", sa.Text, nullable=False),
    sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("checked_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.CheckConstraint(not_blank("encrypted_keys"), name="stored_keys_are_not_blank"),
)

#: `PLD-R07`, `PLD-R09`: what a Plaid connection holds besides its token: the Item's id, which Plaid
#: gave when the public token was exchanged, and the cursor `/transactions/sync` last returned,
#: which
#: is nothing until the first sync stores one (slice 27.5). One row for one connection, so the
#: connection is the primary key. The access token is not here: it is the connection's one
#: credential and has one column (`SYN-R09`). The key to `connections` is this area's own, and it
#: cascades because abandoning a staged connection (`SYN-R08`) deletes the row it points at.
plaid_items = sa.Table(
    "plaid_items",
    metadata,
    sa.Column(
        "connection_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("connections.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column("item_id", sa.Text, nullable=False),
    sa.Column("cursor", sa.Text, nullable=True),
    sa.CheckConstraint(not_blank("item_id"), name="item_id_is_not_blank"),
    sa.CheckConstraint("cursor IS NULL OR " + not_blank("cursor"), name="a_cursor_is_not_blank"),
)
