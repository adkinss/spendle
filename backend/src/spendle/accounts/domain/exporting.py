"""The export's ten columns, the text of one row, and the name of the file: `ACC-R54`, `ACC-R55`.

`ACC-R54` gives the file its columns — account, posted date, amount in minor units, amount as a
decimal string, description, payee, note, category, origin and source id — and `ACC-R55` gives it
its text: a header row, ISO dates that no zone moves, and an amount with no thousands separators, so
that a re-import of the file yields the same transactions (`ACC-S52`, `SPD-R19`).

What is here is what a database cannot decide and a writer should not: which facts are columns, what
one row's ten fields say, and what the file is called. How those fields are quoted and encoded is
the writer's (`adapters/csv_writer.py`), and which rows there are is the list's own read
(`ACC-R36`), so a file and a screen cannot hold different transactions.
"""

from __future__ import annotations

from collections.abc import Sequence

from spendle.accounts.domain.listing import TransactionFilters
from spendle.accounts.domain.transactions import Transaction

#: `ACC-R54`: the ten columns, in the order the requirement names them. The names are the facts as
#: the rest of the application calls them, because a file is read back by a mapping that names its
#: columns (`ACC-R39`), and the two amounts are told apart by the words the requirement uses.
EXPORT_COLUMNS: tuple[str, ...] = (
    "account_id",
    "posted_date",
    "amount_minor",
    "amount",
    "description",
    "payee",
    "note",
    "category_id",
    "origin",
    "source_id",
)
#: `ACC-R54`: what a file is called when the request named no month.
PLAIN_FILE_NAME = "transactions.csv"


def the_row_of(row: Transaction) -> tuple[str, ...]:
    """`ACC-R54`, `ACC-R55`: one transaction's ten fields, as a file writes them.

    A fact a row has not got is an empty field rather than a missing one, so every row of a file
    holds ten values: a column that vanished for some rows would make a file's shape a function of
    the rows in it, which is not something a reader — a spreadsheet or an import — should have to
    work out.
    """
    return (
        row.account_id,
        row.posted_date.isoformat(),
        str(row.amount.minor_units),
        row.amount.as_a_decimal(),
        row.description,
        _or_nothing(row.payee),
        _or_nothing(row.note),
        _or_nothing(row.category_id),
        row.origin.value,
        _or_nothing(row.source_id),
    )


def the_csv_rows(rows: Sequence[Transaction]) -> tuple[tuple[str, ...], ...]:
    """`ACC-R55`: the header row, then one row for each transaction, in the order they were read.

    The order is the caller's — the list's own (`ACC-R35`) — because a file a member holds beside
    the screen should be the screen's order, and nothing here re-sorts what it was handed.
    """
    return (EXPORT_COLUMNS, *(the_row_of(row) for row in rows))


def the_file_name(filters: TransactionFilters) -> str:
    """`ACC-R54`: what the file is called, which is the month it holds when the request named one.

    A member who exports November and then October gets two files rather than one overwriting the
    other, and a request that named no month gets the plain name, because there is no month the file
    is *of*.
    """
    if filters.month is None:
        return PLAIN_FILE_NAME
    return f"transactions-{filters.month}.csv"


def _or_nothing(value: str | None) -> str:
    """`ACC-R54`: a fact a row has not got is an empty field."""
    return "" if value is None else value
