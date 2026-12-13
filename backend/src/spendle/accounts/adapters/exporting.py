"""The accounts area's six files: `OPS-R27` with `OPS-R28`'s scope and `OPS-R31`'s order.

Six of the thirteen files a member's export holds are this area's tables — the accounts, their
balance snapshots, the transactions, the splits, the transfer links and the paid-through links —
and this module is where
its own rule about who may read them is applied (`ACC-R11`, through the one function
`adapters/scope.py` already keeps for four other readers) rather than in the operations area.

**Four of the six are read through this area's own reads.** The transactions come from
`SqlTransactions.all_matching` with no filters, which is the *list's* own clause and the list's own
order (`ACC-R54` makes the same choice for the CSV export of the list), so a member's transactions
file and the list they are reading cannot hold different rows; the splits come from `all_for_many`,
which is the read the list's detail already does; and the snapshots come from `for_account`, per
account, which is the rule `ACC-R14` states. Only the two kinds of link and the accounts
themselves are read here, because no area read answers what a file needs.

**What a row holds.** Every column of the row, minus the household's id — every file in an export is
one household's, so the id repeats a fact the archive already states — minus nothing else. The ids
are the same ids the screens use, so a file can be joined to another file and to what a member sees.

**What is not in one.** Nothing here is money's own format: an amount is minor units, signed
(`SPD-R01`), and the README says so. Nothing is a credential: this area's tables hold no hash
and no token, and the operations area refuses an export whose columns name one (`OPS-R30`).
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables
from spendle.accounts.adapters.scope import the_accounts_a_member_may_read
from spendle.accounts.adapters.snapshots import SqlBalanceSnapshots
from spendle.accounts.adapters.splits import SqlSplits
from spendle.accounts.adapters.transactions import SqlTransactions
from spendle.accounts.application.ports import Database
from spendle.accounts.domain.listing import TransactionFilters
from spendle.accounts.domain.splits import SplitPart
from spendle.accounts.domain.transactions import Transaction
from spendle.shared.domain.exporting import AFile, the_row_of
from spendle.shared.domain.viewer import Viewer

#: `OPS-R27`: the columns of `accounts.csv`, each with the sentence the README describes it by.
ACCOUNTS_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the account's own id, stable for its life"),
    ("name", "the name the household knows it by"),
    ("type", "CHECKING, SAVINGS, CREDIT_CARD or the like"),
    ("institution_name", "the bank or institution, where the account came from one"),
    ("owner_member_id", "the member the account belongs to"),
    ("visibility", "SHARED, or PRIVATE to its owner and whoever it was opened to"),
    ("status", "ACTIVE, or ARCHIVED once it was put away"),
    ("opening_balance_minor", "the balance it was made with, in minor units, signed"),
    ("connection_id", "the bank connection it was mapped from, where there is one"),
    ("source_account_id", "the bank's own id for it, where there is one"),
    ("created_at", "when it was made, as an instant with its offset in UTC"),
)
#: `OPS-R27`: the columns of `balance-snapshots.csv`.
BALANCE_SNAPSHOTS_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the snapshot's own id"),
    ("account_id", "the account it is of (see accounts.csv)"),
    ("balance_minor", "the balance on that day, in minor units, signed"),
    ("balance_date", "the calendar date the balance was as of"),
    ("taken_at", "when it was recorded, as an instant with its offset in UTC"),
    ("synced_at", "the sync it was taken in, as an instant with its offset in UTC"),
)
#: `OPS-R27`: the columns of `transactions.csv`. The two dates are told apart on purpose: one is the
#: day the money moved, the other is when the row was written.
TRANSACTIONS_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the transaction's own id, stable for its life"),
    ("account_id", "the account it belongs to (see accounts.csv)"),
    ("posted_date", "the calendar date it posted"),
    ("amount_minor", "the amount in minor units, signed: negative is money out"),
    ("description", "as the bank or the member wrote it"),
    ("payee", "who it was paid to, where that is known"),
    ("note", "the member's own note, where they left one"),
    ("category_id", "the category it is in (see categories.csv), where it is in one"),
    ("category_source", "how it got there: a rule, the import, or the member"),
    ("origin", "how the row got here: SIMPLEFIN, CSV, OFX or MANUAL"),
    ("source_id", "the bank's own id for it, where it came from one"),
    ("fingerprint", "the value that keeps a re-import from storing it twice, where there is one"),
    ("excluded_from_reports", "whether the member keeps it out of the reports"),
    ("import_file_name", "the file it was imported from, where it was imported"),
    ("imported_by_member_id", "the member who imported it, where one did"),
    ("created_at", "when the row was written, as an instant with its offset in UTC"),
)
#: `OPS-R27`: the columns of `splits.csv`.
SPLITS_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the part's own id"),
    ("transaction_id", "the transaction it is a part of (see transactions.csv)"),
    ("category_id", "the category this part counts as (see categories.csv)"),
    ("amount_minor", "this part's share, in minor units, signed"),
)
#: `OPS-R27`: the columns of `transfer-links.csv`.
TRANSFER_LINKS_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the link's own id"),
    ("transaction_a_id", "one side of the transfer (see transactions.csv)"),
    ("transaction_b_id", "the other side of the transfer"),
    ("created_at", "when the two were linked, as an instant with its offset in UTC"),
)
#: `OPS-R27`: the columns of `paid-through-links.csv`. The two ends are named for what they are
#: rather than as a pair, because that is what the link holds (`ACC-R72`): the row in the wallet is
#: the purchase and the other is the funding.
PAID_THROUGH_LINKS_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the link's own id"),
    ("purchase_transaction_id", "the purchase, in the wallet (see transactions.csv)"),
    ("funding_transaction_id", "the row that paid for it"),
    ("created_at", "when the two were linked, as an instant with its offset in UTC"),
)


class SqlTheAccountFiles:
    """`OPS-R27`, `OPS-R28`: this area's six files, over one transaction's own connection.

    Built per transaction like every other repository here (`adapters/database.py`), so a read of an
    export is one read of one consistent database rather than six that could interleave with a
    sync.
    """

    name = "accounts"

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def the_files(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`OPS-R27`: the six files, scoped to the accounts this member may read (`ACC-R11`)."""
        accounts = await self._the_accounts(viewer=viewer)
        account_ids = [str(row["id"]) for row in accounts]
        transactions = await SqlTransactions(self._connection).all_matching(
            household_id=viewer.household_id,
            account_ids=account_ids,
            filters=TransactionFilters(),
        )
        parts = await SqlSplits(self._connection).all_for_many([one.id for one in transactions])
        return (
            AFile(
                file_name="accounts.csv",
                columns=ACCOUNTS_COLUMNS,
                rows=tuple(
                    the_row_of([row[name] for name, _ in ACCOUNTS_COLUMNS]) for row in accounts
                ),
            ),
            AFile(
                file_name="balance-snapshots.csv",
                columns=BALANCE_SNAPSHOTS_COLUMNS,
                rows=await self._the_snapshots(account_ids=account_ids),
            ),
            AFile(
                file_name="transactions.csv",
                columns=TRANSACTIONS_COLUMNS,
                rows=tuple(_a_transaction_row(one) for one in transactions),
            ),
            AFile(
                file_name="splits.csv",
                columns=SPLITS_COLUMNS,
                rows=tuple(
                    _a_split_row(part) for one in transactions for part in parts.get(one.id, ())
                ),
            ),
            AFile(
                file_name="transfer-links.csv",
                columns=TRANSFER_LINKS_COLUMNS,
                rows=await self._the_links(transaction_ids=[one.id for one in transactions]),
            ),
            AFile(
                file_name="paid-through-links.csv",
                columns=PAID_THROUGH_LINKS_COLUMNS,
                rows=await self._the_paid_through_links(
                    transaction_ids=[one.id for one in transactions]
                ),
            ),
        )

    async def _the_accounts(self, *, viewer: Viewer) -> list[sa.RowMapping]:
        """`ACC-R09`, `ACC-R11`: the accounts this member may read, by name (`ACC-R06`'s order).

        The scope is the one function `adapters/scope.py` keeps, so the accounts an export holds and
        the accounts a list shows are the same accounts by construction rather than by agreement.
        """
        found = await self._connection.execute(
            sa.select(*[tables.accounts.c[name] for name, _ in ACCOUNTS_COLUMNS])
            .where(
                *the_accounts_a_member_may_read(
                    household_id=viewer.household_id, member_id=viewer.member_id
                )
            )
            .order_by(tables.accounts.c.name_key, tables.accounts.c.id)
        )
        return [row for row in found.mappings()]

    async def _the_snapshots(self, *, account_ids: list[str]) -> tuple[tuple[str, ...], ...]:
        """`ACC-R14`: every snapshot of the accounts this member may read, in the accounts' order.

        One account's snapshots are read by that account's own read — `for_account`, ordered by the
        balance date and then the id — and the accounts are walked in the order the file lists them,
        so the rows come back the same way twice (`OPS-R31`).
        """
        snapshots = SqlBalanceSnapshots(self._connection)
        rows: list[tuple[str, ...]] = []
        for account_id in account_ids:
            for one in await snapshots.for_account(account_id):
                rows.append(
                    the_row_of(
                        [
                            one.id,
                            one.account_id,
                            one.balance.minor_units,
                            one.balance_date,
                            one.taken_at,
                            one.synced_at,
                        ]
                    )
                )
        return tuple(rows)

    async def _the_links(self, *, transaction_ids: list[str]) -> tuple[tuple[str, ...], ...]:
        """`ACC-R27`, `OPS-R28`: the links whose *both* sides are rows this member may read.

        A link names two transactions, and one of them may be in an account the member may not read:
        a link read as "either side is mine" would put another member's transaction id in a file,
        which `OPS-R28` forbids — no row of an account they may not read — and it would be a link
        whose other half the member cannot see. So a pair is the member's only when both halves are,
        which is the strict reading of the requirement and the one that keeps a file from implying
        that an unreadable account exists.
        """
        if not transaction_ids:
            return ()
        held = (
            await self._connection.execute(
                sa.select(*[tables.transfer_links.c[name] for name, _ in TRANSFER_LINKS_COLUMNS])
                .where(
                    tables.transfer_links.c.transaction_a_id.in_(transaction_ids),
                    tables.transfer_links.c.transaction_b_id.in_(transaction_ids),
                )
                .order_by(tables.transfer_links.c.id)
            )
        ).mappings()
        return tuple(the_row_of([row[name] for name, _ in TRANSFER_LINKS_COLUMNS]) for row in held)

    async def _the_paid_through_links(
        self, *, transaction_ids: list[str]
    ) -> tuple[tuple[str, ...], ...]:
        """`ACC-R72`, `OPS-R28`: the pairs whose *both* ends are rows this member may read.

        The same strict reading the transfer links get, and for the same reason: a pair read as
        "either end is mine" would put another member's transaction id in a file, which `OPS-R28`
        forbids. The two ends are read by their own names rather than as a pair, because that is
        what the link holds: the wallet's row is the purchase and the other is the funding.
        """
        if not transaction_ids:
            return ()
        held = (
            await self._connection.execute(
                sa.select(
                    *[tables.paid_through_links.c[name] for name, _ in PAID_THROUGH_LINKS_COLUMNS]
                )
                .where(
                    tables.paid_through_links.c.purchase_transaction_id.in_(transaction_ids),
                    tables.paid_through_links.c.funding_transaction_id.in_(transaction_ids),
                )
                .order_by(tables.paid_through_links.c.id)
            )
        ).mappings()
        return tuple(
            the_row_of([row[name] for name, _ in PAID_THROUGH_LINKS_COLUMNS]) for row in held
        )


def _a_transaction_row(one: Transaction) -> tuple[str, ...]:
    """One transaction's fields, in `TRANSACTIONS_COLUMNS`' order."""
    return the_row_of(
        [
            one.id,
            one.account_id,
            one.posted_date,
            one.amount.minor_units,
            one.description,
            one.payee,
            one.note,
            one.category_id,
            None if one.category_source is None else one.category_source.value,
            one.origin.value,
            one.source_id,
            one.fingerprint,
            one.excluded_from_reports,
            one.import_file_name,
            one.imported_by_member_id,
            one.created_at,
        ]
    )


def _a_split_row(part: SplitPart) -> tuple[str, ...]:
    """One split part's fields, in `SPLITS_COLUMNS`' order."""
    return the_row_of([part.id, part.transaction_id, part.category_id, part.amount.minor_units])


class TheAccountsAnExportHolds:
    """`OPS-R27`: this area's six files, as the operations area's port asks for them.

    The port is declared by the operations area (`TheRowsAnAreaExports`) and satisfied here
    structurally rather than by importing it, which is the arrangement every crossing in this
    codebase uses (`spendle.identity.adapters.schedule` is this area's own port answered by the
    household's row): no area imports another's layers, and the composition root is the only layer
    that knows both. One transaction for one export (`SPD-R26`), so the six files are six readings
    of one database rather than six readings a sync could land between.
    """

    name = "accounts"

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def files_for(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`OPS-R27`, `OPS-R28`: the accounts, snapshots, rows, splits and both kinds of link."""
        async with self._database.repositories() as repositories:
            return await repositories.exporting.the_files(viewer=viewer)
