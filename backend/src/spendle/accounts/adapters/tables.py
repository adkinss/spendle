"""The accounts area's tables, and the constraints that make its rules impossible to break.
 `PLAN.md` section 3 puts the SQLAlchemy tables in the area's adapters layer, and slice 2.2 asks
for the six tables of `specs/002-accounts-transactions.md` with the uniqueness that makes
`ACC-R03`, `ACC-R14`, `ACC-R25` and `ACC-R18` hold, with slice 2.5's `transfer_dismissals` added
beside them by `0005` for the answer `ACC-R30` lets a member give, and with slice 22.2's
`paid_through_links` and `paid_through_dismissals` added by `0028` for the pair `ACC-R72` makes and
the answer `ACC-R76` lets a member give. Four of those rules belong to the schema rather than to a
rule in Python:
- **`ACC-R03`**, a name unique among the household's active accounts without regard to case:
`name_key`
  is a generated column and the unique index over it is *partial*, limited to the active rows,
  so an archived account keeps its history without keeping its name in the way of a new one
  (`ACC-R06`).
- **`ACC-R14`**, a linked account's balance as dated snapshots: the key over
  `(account_id, balance_date)` makes "the snapshot with the latest balance date" one row rather
  than a tie between two writes, and makes a re-synced day an update instead of a second row.
- **`ACC-R25`**, identified by its account and source id or by its account and fingerprint: two
partial
  unique indexes, one per pair, each limited to the rows that carry the key at all.
- **`ACC-R31`**, **`ACC-R32`**, **`ACC-R33`**, **`ACC-R27`** and **`ACC-R73`** are constraint
  triggers, created
  by the migration
  (`migrations/versions/`) because a rule about a group of rows is not something a table
  constraint can express: the parts of a split hold 2 to 20 rows and sum exactly to their
  transaction, a transaction carries a category or a split and never both (`0006`), and no
  transaction may take part in two links of either kind — the transfer's (`ACC-R27`) or the
  paid-through pair's (`ACC-R73`), which is why `0028` widens the function to read both link tables.
  All of them are deferred to the
  commit, so a transaction with its parts, or a link moved from one pairing to another, is one
  commit's work (`ACC-R33`, `ACC-R29`).
 **The keys that leave this area are the migration's.** `accounts`, `transactions` and
`account_grants` point at `households` and `members`, which belong to the identity area: a
`ForeignKey` to a table of another area's metadata cannot be resolved without importing that
area, which the layering rule of `PLAN.md` section 3 forbids (`tests/unit/test_layering.py`).
Those columns are therefore declared here without a key, and `FOREIGN_KEYS` below is the list
the migration creates; the schema test reads the same keys back from PostgreSQL, so a missing or
a stray one fails the suite rather than a route that trusted it. `transactions.category_id` and
`transaction_splits.category_id` name a category, which `004` owns: slice 4.2's revision (`0011`)
created that table and gave both columns their keys, and the two entries in `FOREIGN_KEYS` are those
keys, checked by `tests/integration/accounts/test_schema.py` like every other here.

Slice 2.8 adds two columns to `transactions` — `import_file_name` and `imported_by_member_id` — and
`0007` is the revision that writes them (`ACC-R48`). They are what a report and a row's screen read
about where a row came from, and the schema holds the half of the rule that is a fact about one row:
a file's name belongs to an imported row, the two facts travel together, and neither is ever blank.

 The migration is the schema's history and this module is the application's view of it, so the
tables are written twice. `tests/integration/accounts/test_schema.py` writes its rows through
this metadata against a database the migration built, and fails loudly the moment the two
disagree.
"""

from __future__ import annotations

import sqlalchemy as sa

from spendle.accounts.domain.accounts import (
    NAME_MAX_LENGTH,
    NAME_MIN_LENGTH,
    AccountStatus,
    AccountType,
    Visibility,
)
from spendle.accounts.domain.transactions import Origin

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)

TYPE_IN = ", ".join(f"'{kind.value}'" for kind in AccountType)
VISIBILITY_IN = ", ".join(f"'{state.value}'" for state in Visibility)
ACCOUNT_STATUS_IN = ", ".join(f"'{state.value}'" for state in AccountStatus)
ORIGIN_IN = ", ".join(f"'{origin.value}'" for origin in Origin)
# What counts as blank. `btrim` on its own trims spaces, and the domain strips every kind of
# whitespace — `check_account_name` and `new_account` both call `strip()` — so a check that only
# refused spaces would happily store a name or a description of a tab. Slice 2.2's first green run
# found exactly that: a description of "\t" was stored, and the test named after `ACC-R19` said so.
WHITESPACE = "E' \\t\\n\\r\\f'"


def not_blank(column: str) -> str:
    """A check that a column, when it holds anything at all, holds more than whitespace."""
    return f"btrim({column}, {WHITESPACE}) <> ''"


# The name is stored as it will be compared, so the length rule and the key are the same characters.
NAME_SHAPE = (
    f"name = btrim(name, {WHITESPACE})"
    f" AND char_length(name) BETWEEN {NAME_MIN_LENGTH} AND {NAME_MAX_LENGTH}"
)

#: `(table, column, the column it points at, on delete)`: every key the tables themselves carry.
#:
#: The ones over `households` and `members` cannot appear as `ForeignKey`s in this module (see the
#: docstring above), so the migration writes them and this list is what the schema test checks the
#: database against. The rest are declared on the tables below as well, and the test keeps the two
#: in step by comparing this list with PostgreSQL's own catalogue.
FOREIGN_KEYS: tuple[tuple[str, str, str, str], ...] = (
    ("accounts", "household_id", "households.id", "RESTRICT"),
    ("accounts", "owner_member_id", "members.id", "RESTRICT"),
    ("balance_snapshots", "account_id", "accounts.id", "RESTRICT"),
    ("transactions", "household_id", "households.id", "RESTRICT"),
    ("transactions", "account_id", "accounts.id", "RESTRICT"),
    ("transactions", "imported_by_member_id", "members.id", "RESTRICT"),
    # `CAT-R08` with `ACC-R18`: a row that names a category holds that category's delete, so the act
    # is to move the row and then delete. `0011` is the revision that writes both of these.
    ("transactions", "category_id", "categories.id", "RESTRICT"),
    ("transaction_splits", "transaction_id", "transactions.id", "RESTRICT"),
    ("transaction_splits", "category_id", "categories.id", "RESTRICT"),
    ("transfer_links", "transaction_a_id", "transactions.id", "RESTRICT"),
    ("transfer_links", "transaction_b_id", "transactions.id", "RESTRICT"),
    ("transfer_dismissals", "transaction_a_id", "transactions.id", "RESTRICT"),
    ("transfer_dismissals", "transaction_b_id", "transactions.id", "RESTRICT"),
    # `ACC-R72`, `ACC-R76`: the paid-through link's two ends, and the pairs a member has answered
    # about. Both tables point at `transactions` twice, as the two above do, and `0028` is the
    # revision that writes these keys.
    ("paid_through_links", "purchase_transaction_id", "transactions.id", "RESTRICT"),
    ("paid_through_links", "funding_transaction_id", "transactions.id", "RESTRICT"),
    ("paid_through_dismissals", "transaction_a_id", "transactions.id", "RESTRICT"),
    ("paid_through_dismissals", "transaction_b_id", "transactions.id", "RESTRICT"),
    ("account_grants", "account_id", "accounts.id", "RESTRICT"),
    ("account_grants", "member_id", "members.id", "RESTRICT"),
)


accounts = sa.Table(
    "accounts",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    # `ACC-R01`: the household, which the migration's key holds to a real one.
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("name", sa.Text, nullable=False),
    # `ACC-R03`: the name as it is compared, generated so a row cannot disagree with its own name.
    sa.Column("name_key", sa.Text, sa.Computed("lower(btrim(name))", persisted=True)),
    sa.Column("type", sa.Text, nullable=False),
    sa.Column("institution_name", sa.Text, nullable=True),
    sa.Column("owner_member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column(
        "visibility",
        sa.Text,
        nullable=False,
        server_default=sa.text(f"'{Visibility.SHARED.value}'"),
    ),
    sa.Column(
        "status",
        sa.Text,
        nullable=False,
        server_default=sa.text(f"'{AccountStatus.ACTIVE.value}'"),
    ),
    # `SPD-R01`: an amount is a signed integer of minor units, here and everywhere below.
    sa.Column("opening_balance_minor", sa.BigInteger, nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    # `ACC-R01` with `003`: a linked account carries its connection and its source account id, and
    # the check below makes half of one impossible to store.
    sa.Column("connection_id", sa.Uuid(as_uuid=False), nullable=True),
    sa.Column("source_account_id", sa.Text, nullable=True),
    sa.CheckConstraint(NAME_SHAPE, name="name_shape"),
    sa.CheckConstraint(
        f"institution_name IS NULL OR {not_blank('institution_name')}",
        name="institution_name_is_not_blank",
    ),
    sa.CheckConstraint(f"type IN ({TYPE_IN})", name="type_is_one_of_seven"),
    sa.CheckConstraint(f"visibility IN ({VISIBILITY_IN})", name="visibility_is_one_of_two"),
    sa.CheckConstraint(f"status IN ({ACCOUNT_STATUS_IN})", name="status_is_one_of_two"),
    sa.CheckConstraint(
        "(connection_id IS NULL) = (source_account_id IS NULL)",
        name="a_linked_account_carries_both",
    ),
    # `ACC-R03`: unique among the *active* accounts of a household, compared without regard to case.
    # The index is partial, which is what frees an archived account's name (`ACC-R06`).
    sa.Index(
        "uq_accounts_the_active_name_of_a_household",
        "household_id",
        "name_key",
        unique=True,
        postgresql_where=sa.text(f"status = '{AccountStatus.ACTIVE.value}'"),
    ),
)

balance_snapshots = sa.Table(
    "balance_snapshots",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "account_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("accounts.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("balance_minor", sa.BigInteger, nullable=False),
    # `ACC-R14`: the date the balance belongs to, which is what "the latest one" is measured in.
    sa.Column("balance_date", sa.Date, nullable=False),
    # `ACC-R16`: when the balance was taken, and when the sync that reported it ran. Two facts, two
    # columns: the balance that counts carries the first, and the account last synced at the newest
    # of the second.
    sa.Column("taken_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("synced_at", sa.DateTime(timezone=True), nullable=False),
    # `ACC-R14`: one snapshot per account per day, so "the latest balance date" is one row.
    sa.UniqueConstraint("account_id", "balance_date", name="one_snapshot_per_account_per_day"),
)

transactions = sa.Table(
    "transactions",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column(
        "account_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("accounts.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    # `SPD-R04`: a calendar date with no time and no zone, taken from the household's zone.
    sa.Column("posted_date", sa.Date, nullable=False),
    sa.Column("amount_minor", sa.BigInteger, nullable=False),
    sa.Column("description", sa.Text, nullable=False),
    sa.Column("payee", sa.Text, nullable=True),
    sa.Column("note", sa.Text, nullable=True),
    # `ACC-R18`: an optional category. `004` owns the categories, and `0011` — that area's own
    # revision — is what gives this column its key, listed in `FOREIGN_KEYS` below.
    sa.Column("category_id", sa.Uuid(as_uuid=False), nullable=True),
    # `CAT-R36`, added by `0012`: how the category above came to be set — `MEMBER` when a member's
    # own act did it (`ACC-R22`), `RULE` when a rule did (`CAT-R16`, `CAT-R20`), `REVIEWED` when a
    # member left the row uncategorized on purpose (`CAT-R27`). The column is this area's, because
    # the act that sets it is; the categories area reads it through a port to decide what a rule may
    # change.
    sa.Column("category_source", sa.Text, nullable=True),
    sa.Column("origin", sa.Text, nullable=False),
    sa.Column("source_id", sa.Text, nullable=True),
    sa.Column("fingerprint", sa.Text, nullable=True),
    # `ACC-R18`, `ACC-R23`: the "leave out of reports" flag, which keeps the row in the list and out
    # of every income and spending figure.
    sa.Column("excluded_from_reports", sa.Boolean, nullable=False, server_default=sa.text("false")),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    # `ACC-R18`, `ACC-R20`: the deleted marker, so a delete is reversible and the row stays.
    sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    # `ACC-R48`: the file an imported row came in through, and the member who imported it. Both are
    # written by the import and are nobody's to change afterwards, and the two checks below are the
    # one-way half of the rule the schema can hold: a *file* comes from an import, and the two facts
    # travel together — the member id is never stored on a row with no file, or the other way round.
    sa.Column("import_file_name", sa.Text, nullable=True),
    sa.Column("imported_by_member_id", sa.Uuid(as_uuid=False), nullable=True),
    # `ACC-R18`, `ACC-R80`: the bank's later word about a synced row, and when a sync saw it. Only a
    # sync writes either, and the two travel together.
    sa.Column("bank_mark", sa.Text, nullable=True),
    sa.Column("bank_marked_at", sa.DateTime(timezone=True), nullable=True),
    # The non-blank rule is the part of `ACC-R19` every origin shares, and it is what makes
    # `ACC-R43`'s rejected row unstoreable. The 1-to-200-character cap is `ACC-R19`'s own and
    # arrives with manual entry in slice 2.4.
    sa.CheckConstraint(not_blank("description"), name="description_is_not_blank"),
    sa.CheckConstraint(
        f"source_id IS NULL OR {not_blank('source_id')}", name="source_id_is_not_blank"
    ),
    sa.CheckConstraint(
        f"fingerprint IS NULL OR {not_blank('fingerprint')}", name="fingerprint_is_not_blank"
    ),
    sa.CheckConstraint(f"origin IN ({ORIGIN_IN})", name="origin_is_one_of_three"),
    # `CAT-R36`: three ways a category comes to be set, and a value that describes the category: the
    # two checks are the schema's half of the requirement, and the domain's is `_source_of`.
    sa.CheckConstraint(
        "category_source IS NULL OR category_source IN ('MEMBER', 'RULE', 'REVIEWED')",
        name="category_source_is_one_of_three",
    ),
    sa.CheckConstraint(
        "(category_source IS NULL)"
        " OR (category_source IN ('MEMBER', 'RULE') AND category_id IS NOT NULL)"
        " OR (category_source = 'REVIEWED' AND category_id IS NULL)",
        name="a_category_source_carries_its_category",
    ),
    sa.CheckConstraint(
        "import_file_name IS NULL OR origin = 'IMPORT'",
        name="a_file_name_comes_from_an_import",
    ),
    sa.CheckConstraint(
        "bank_mark IS NULL OR bank_mark IN ('CHANGED', 'WITHDRAWN')",
        name="bank_mark_is_one_of_two",
    ),
    sa.CheckConstraint(
        "(bank_mark IS NULL) = (bank_marked_at IS NULL)",
        name="a_mark_and_its_time_travel_together",
    ),
    sa.CheckConstraint("bank_mark IS NULL OR origin = 'SYNC'", name="only_a_synced_row_is_marked"),
    sa.CheckConstraint(
        f"import_file_name IS NULL OR {not_blank('import_file_name')}",
        name="import_file_name_is_not_blank",
    ),
    sa.CheckConstraint(
        "(import_file_name IS NULL) = (imported_by_member_id IS NULL)",
        name="an_import_names_its_file_and_its_importer",
    ),
    # `ACC-R25`: identified by the connection and source id when the source gives one, and otherwise
    # by the account and the fingerprint. Each pair is unique within its account and only among the
    # rows that carry it, because a manual row carries neither (`ACC-R18`).
    sa.Index(
        "uq_transactions_a_source_id_in_its_account",
        "account_id",
        "source_id",
        unique=True,
        postgresql_where=sa.text("source_id IS NOT NULL"),
    ),
    sa.Index(
        "uq_transactions_a_fingerprint_in_its_account",
        "account_id",
        "fingerprint",
        unique=True,
        postgresql_where=sa.text("fingerprint IS NOT NULL"),
    ),
    # `ACC-R35`: the list reads one account newest first, and the creation time settles two rows on
    # one day, so paging has an index to walk rather than a sort over everything.
    sa.Index(
        "ix_transactions_account_id_posted_date_created_at",
        "account_id",
        sa.text("posted_date DESC"),
        sa.text("created_at DESC"),
    ),
)

transaction_splits = sa.Table(
    "transaction_splits",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "transaction_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    # `ACC-R31`: every part has a category. `004` owns the categories (see
    # `transactions.category_id`).
    sa.Column("category_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("amount_minor", sa.BigInteger, nullable=False),
    sa.CheckConstraint("amount_minor <> 0", name="a_part_is_never_zero"),
    # `ACC-R31`, `ACC-R32`: the count (2 to 20) and the sum (the parts are the whole) are a deferred
    # constraint trigger, because neither can be read from one row. The migration creates it.
)

transfer_links = sa.Table(
    "transfer_links",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "transaction_a_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column(
        "transaction_b_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    # `ACC-R27`: two transactions, so one row is never both ends of a link.
    sa.CheckConstraint(
        "transaction_a_id <> transaction_b_id", name="a_link_joins_two_transactions"
    ),
    # The pair, whichever way round it is written down. The one-to-one half of `ACC-R27` — that no
    # transaction takes part in two links — is the deferred constraint trigger, which is what makes
    # moving a link inside one transaction possible (`ACC-R29`).
    sa.Index(
        "uq_transfer_links_the_pair",
        sa.func.least(sa.column("transaction_a_id"), sa.column("transaction_b_id")),
        sa.func.greatest(sa.column("transaction_a_id"), sa.column("transaction_b_id")),
        unique=True,
    ),
)

# `ACC-R30`: a suggestion is a member's to accept or dismiss, and a dismissal is stored, because a
# suggestion that came back after being dismissed would not be a dismissal. The row is about a pair
# of transactions rather than about one act on one row: `transaction_a_id` and `transaction_b_id`
# are its two ends, and the unique index over the ordered pair is what keeps one pair to one answer.
# `dismissed_by_member_id` names the member whose answer it was; the key to `members` leaves this
# area, as every key to it does (`0004`).
transfer_dismissals = sa.Table(
    "transfer_dismissals",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "transaction_a_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column(
        "transaction_b_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("dismissed_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint(
        "transaction_a_id <> transaction_b_id", name="a_dismissal_is_about_two_transactions"
    ),
    # The pair, whichever way round it is written down (`ACC-R30`).
    sa.Index(
        "uq_transfer_dismissals_the_pair",
        sa.func.least(sa.column("transaction_a_id"), sa.column("transaction_b_id")),
        sa.func.greatest(sa.column("transaction_a_id"), sa.column("transaction_b_id")),
        unique=True,
    ),
)

# `ACC-R72`, `ACC-R76`: a purchase paid through a wallet is a link between two transactions of two
# accounts, and a suggestion about one is a member's to accept or dismiss. The two ends of *this*
# link are not equal halves as a transfer's are — the row in the `WALLET` account is the purchase
# and the other is the funding — so the columns say which is which, and the unique index over the
# ordered pair is what keeps one purchase and one funding to one link. The one-link-per-row rule of
# `ACC-R73` is not here either: it spans both link tables, so it is the migration's deferred trigger
# (`0028`), which is why the same pair the other way round is a row this table would hold — the
# schema cannot see which of the two accounts is a wallet, and the domain refuses that pair
# (`spendle.accounts.domain.paid_through`).
paid_through_links = sa.Table(
    "paid_through_links",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "purchase_transaction_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column(
        "funding_transaction_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    # `ACC-R72`: two transactions, so one row is never both ends of a link.
    sa.CheckConstraint(
        "purchase_transaction_id <> funding_transaction_id",
        name="a_link_joins_two_transactions",
    ),
    sa.Index(
        "uq_paid_through_links_the_pair",
        "purchase_transaction_id",
        "funding_transaction_id",
        unique=True,
    ),
)

# `ACC-R76`: the pair a member judged not to be a purchase paid through a wallet. The row is about a
# pair rather than about one act on one row, and a dismissal names no roles: a member who says "not
# these two" says it about the two rows, so the unique index is over the pair either way round, as
# the transfer's own dismissal is. `dismissed_by_member_id` names the member whose answer it was;
# the key to `members` leaves this area, as every key to it does (`0028`).
paid_through_dismissals = sa.Table(
    "paid_through_dismissals",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    sa.Column(
        "transaction_a_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column(
        "transaction_b_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("dismissed_by_member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint(
        "transaction_a_id <> transaction_b_id", name="a_dismissal_is_about_two_transactions"
    ),
    sa.Index(
        "uq_paid_through_dismissals_the_pair",
        sa.func.least(sa.column("transaction_a_id"), sa.column("transaction_b_id")),
        sa.func.greatest(sa.column("transaction_a_id"), sa.column("transaction_b_id")),
        unique=True,
    ),
)

account_grants = sa.Table(
    "account_grants",
    metadata,
    sa.Column(
        "account_id",
        sa.Uuid(as_uuid=False),
        sa.ForeignKey("accounts.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("member_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    # `ACC-R10`: a grant names one member and one account, so the pair *is* the record and the same
    # access cannot be granted twice. The key to `members` is the migration's (see the docstring).
    sa.PrimaryKeyConstraint("account_id", "member_id"),
)
