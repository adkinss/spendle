"""The PayPal activity file: its columns, its dates and amounts, and the row each line becomes.

`PPL-R21` to `PPL-R23`, and every rule is the file's own rather than the API's. A file is read by
its **header**, not by the position of a column, because the position of a field moves when the
holder leaves one out of the download; a date is written `MM/DD/YYYY` rather than arriving as an
instant; an amount is written with a comma and a point; and a status is a word (*Completed*) rather
than the code PayPal's API answers with (`S`). `map_rows` is the one place a line is judged, so a
preview and the import that follows cannot read one file two ways.

**The rules that follow the reading are the sync's own.** A row's source id is its *Transaction ID*
and its payee and description come from *Name*, *Subject* and *Type* — the same three facts and the
same order the API's `payer_info` and `transaction_subject` come to (`PPL-R13`). The fee and the
funding flag are read from *Fee* and *Transaction Event Code* and are applied by
`sync.domain.paypal`'s own rules and the act that stores the rows, so a row a file brought in and
one a sync brought in are one kind of row (`PPL-R23`).

**A reason is the file's own sentence**, because a report shows it beside the line it is about
(`ACC-R47`): the approved page's own words (`docs/mocks/phase-23-paypal/states.html`) name the
column a value came from, which is what a member needs to download the file again. What a *sync*
does with a row it cannot store is different and deliberately so: it counts the row and carries on
(`SYN-S38`), because nobody is looking at a line number there.

**A row that has not happened is skipped, not refused** (`PPL-R22`). A pending or denied row is not
a row Spendle refused — nothing has happened yet — so it is counted in the report as not completed,
exactly as `PPL-R12` reads the same word for a sync, and the count is what tells a member that the
file held more rows than the ones that were stored.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from spendle.shared.domain.errors import InvalidMoney
from spendle.shared.domain.money import Money
from spendle.sync.domain import mapping, paypal
from spendle.sync.domain.errors import (
    ActivityFileHasNoColumns,
    ActivityFileIsTooLarge,
    AnActivityRowCannotBeStored,
    TooManyActivityRows,
)

#: `ACC-R44`, `PPL-R20`: a file is at most 5 MB, measured as the member's own file is. The accounts
#: area's own import holds the same two numbers, and a test holds the two readings together.
MAXIMUM_FILE_BYTES = 5 * 1024 * 1024
#: `ACC-R44`, `PPL-R20`: a file is at most 20,000 rows, the header not among them.
MAXIMUM_ROWS = 20_000
#: `ACC-R41`, `PPL-R20`: a preview shows the first twenty lines of a file, refusals in place.
PREVIEW_LINES = 20

#: `PPL-R21`: the eight columns a file must hold. A file without one is refused whole, naming it.
REQUIRED_COLUMNS: tuple[str, ...] = (
    "Date",
    "Name",
    "Type",
    "Status",
    "Currency",
    "Gross",
    "Fee",
    "Transaction ID",
)
#: `PPL-R21`: the two a file may hold as well, which are read when they are there. The event code is
#: the T-code the funding flag is read from (`PPL-R15`), and it is unselected by default in PayPal's
#: download (`docs/research/paypal.md` section 3).
OPTIONAL_COLUMNS: tuple[str, ...] = ("Subject", "Transaction Event Code")

#: `PPL-R22`: the two statuses PayPal writes that mean the transaction happened. A reversal is


@dataclass(frozen=True)
class ActivityRow:
    """One record of a file: the line it was read from, and its fields as the file wrote them."""

    line: int
    values: Sequence[str]


@dataclass(frozen=True)
class ActivityFile:
    """`PPL-R21`: a file read to its end: the header its columns are named by, and its rows."""

    header: Sequence[str]
    rows: Sequence[ActivityRow]


@dataclass(frozen=True)
class ActivityColumns:
    """`PPL-R21`: where each column a file holds sits, read from the header by its own name."""

    positions: Mapping[str, int]

    def has(self, column: str) -> bool:
        """Whether this file holds a column at all, which is what an optional one is asked."""
        return column in self.positions

    def value_at(self, row: ActivityRow, column: str) -> str:
        """What a row holds in one column, with a short row missing rather than refused.

        A value is read with the space around it taken off: a download writes a space after a comma
        as often as not, and a value of nothing but spaces is a value that is not there.
        """
        position = self.positions.get(column)
        if position is None or position >= len(row.values):
            return ""
        return str(row.values[position]).strip()


@dataclass(frozen=True)
class FileRow:
    """`PPL-R22`, `PPL-R23`: one row of a file that can be stored, as the sync's rules read it.

    Every fact is a value rather than the text it was written as, because the reading is what this
    module is for: the date is a calendar day (the file writes the localized completion date, so
    nothing is converted), the amounts are minor units, and the status is the file's own word, kept
    so that a report can say which word stopped a row. `event_code` is nothing when the download did
    not carry the column, which is what `left_out_of_reports` reads: a file that says nothing about
    a row's T-code has no row left out of anything (`PPL-R15`).
    """

    line: int
    posted_date: date
    source_id: str
    amount: Money
    description: str
    payee: str | None
    status: str
    fee: Money
    as_the_file_reads: str
    event_code: str | None = None
    left_out_of_reports: bool = False

    @property
    def is_completed(self) -> bool:
        """`PPL-R22`: whether this row's status is one that means the transaction happened."""
        return self.status in STORABLE_STATUSES


@dataclass(frozen=True)
class Rejection:
    """`PPL-R22`, `ACC-R47`: one line that was not stored, with its line, its reason and its row.

    The three parsed facts are what the row *did* read, and each is nothing only when that is the
    field that could not be read: a preview shows a refused row in place with whatever it could read
    (`ACC-R41` with the approved page, whose report names the line and the reason).
    """

    line: int
    reason: str
    as_the_file_reads: str
    posted_date: date | None = None
    amount: Money | None = None
    description: str | None = None


@dataclass(frozen=True)
class MappedFile:
    """`PPL-R22`, `PPL-R23`: every row of a file, in the file's own order, read or refused.

    One sequence rather than two lists, because the order is the file's and a preview shows the
    first twenty lines *of the file*, a refused one in its place (`ACC-R41`). The three properties
    are what a report counts, and they are read from the rows themselves, so a preview's counts and
    the report's cannot disagree about what a file holds.
    """

    rows: tuple[FileRow | Rejection, ...]

    @property
    def rows_in_the_file(self) -> int:
        """`ACC-R44`, `ACC-R47`: how many rows the file holds, refused ones among them."""
        return len(self.rows)

    @property
    def rows_to_store(self) -> tuple[FileRow, ...]:
        """`PPL-R22`: the rows that happened, in the file's order, which an import stores."""
        return tuple(row for row in self.rows if isinstance(row, FileRow) and row.is_completed)

    @property
    def not_completed(self) -> int:
        """`PPL-R22`: how many rows PayPal has not completed, which are skipped and counted."""
        return sum(1 for row in self.rows if isinstance(row, FileRow) and not row.is_completed)

    @property
    def rejected(self) -> tuple[Rejection, ...]:
        """`PPL-R22`, `PPL-R23`: the rows that could not be read, in the file's order."""
        return tuple(row for row in self.rows if isinstance(row, Rejection))


#: stored as completed, because PayPal sends the reversal as a row of its own.
STORABLE_STATUSES: frozenset[str] = frozenset({"Completed", "Reversed"})
#: `PPL-R22`: the form a US account's dates are written in, and the only one this reader knows.
DATE_FORM = "MM/DD/YYYY"

#: `PPL-R22`: what the preview's own column shows for a row PayPal has not completed.
NOT_COMPLETED = "Skip. PayPal has not completed it."
#: `PPL-R17`: what it shows for a row the account already holds.
ALREADY_IN_SPENDLE = "Skip. Spendle has this row."
#: `PPL-R23`: the two reasons a row's own text can stop it, which name no value of their own.
NO_SOURCE_ID = "The row has no Transaction ID, and a row needs one."
NO_DESCRIPTION = "The row has no name, no subject and no type, and a row needs one."

#: `PPL-R22`: what a rejection says when a row reads nothing and no reader said why. It cannot
#: happen — a reader that reads nothing always leaves a reason — and it is here so the shape of the
#: answer does not rest on an `assert` in shipped code (`S101`), exactly as the accounts area's own
#: import does it.
NOTHING_READ = "that row reads as no transaction"


def the_columns_found(file: ActivityFile) -> tuple[str, ...]:
    """`PPL-R21` with the approved page: the columns the file holds that this reader reads.

    The page names them before it shows a row — *Spendle found all the columns that it needs* — so
    what a screen draws is the file's own header rather than a second list of the columns the
    application reads, and a column PayPal wrote that nothing here reads is not offered as one.
    """
    return tuple(
        column for column in file.header if column in REQUIRED_COLUMNS or column in OPTIONAL_COLUMNS
    )


def require_the_columns(file: ActivityFile) -> ActivityColumns:
    """`PPL-R21`: the file's columns by their names, or the refusal naming each one it has not got.

    The whole file is refused rather than its rows, because a column the file has not got is a fact
    about the download: no row of it could be read the same way as a row of a file that has the
    column, and a member fixes it by downloading the file again.
    """
    positions = {column: index for index, column in enumerate(file.header)}
    missing = tuple(column for column in REQUIRED_COLUMNS if column not in positions)
    if missing:
        raise ActivityFileHasNoColumns(missing)
    return ActivityColumns(positions=positions)


def check_file_size(size_in_bytes: int) -> int:
    """`ACC-R44`, `PPL-R20`: the file's own size, refused whole with the limit it broke."""
    if size_in_bytes > MAXIMUM_FILE_BYTES:
        raise ActivityFileIsTooLarge(limit_in_bytes=MAXIMUM_FILE_BYTES, size_in_bytes=size_in_bytes)
    return size_in_bytes


def check_row_count(rows: int) -> int:
    """`ACC-R44`, `PPL-R20`: how many rows a file holds, refused whole with the limit it broke."""
    if rows > MAXIMUM_ROWS:
        raise TooManyActivityRows(limit=MAXIMUM_ROWS, rows=rows)
    return rows


def the_rows_to_show[T](rows: Sequence[T], *, limit: int = PREVIEW_LINES) -> tuple[T, ...]:
    """`ACC-R41`: the first lines of a file, which a preview shows before anything is stored.

    Generic over what a line is, because a preview draws the lines a file comes to — a row, its fee
    row, a row it will skip — rather than the file's own records (`sync.application.importing`).
    """
    return tuple(rows[:limit])


def map_rows(file: ActivityFile) -> MappedFile:
    """`PPL-R21` to `PPL-R23`: every row of the file, read or refused with the line it came from.

    Nothing here raises for a row: a row that cannot be read is a `Rejection`, because the rest of
    the file still imports (`ACC-R43`). What *can* raise has already raised — the columns were
    judged before a row was read.
    """
    columns = require_the_columns(file)
    return MappedFile(rows=tuple(_the_row(raw, columns=columns) for raw in file.rows))


def _the_row(raw: ActivityRow, *, columns: ActivityColumns) -> FileRow | Rejection:
    """One row: the facts it carries, or the reason it carries none (`PPL-R22`, `R23`).

    Every field is read even after an earlier one has been refused, because a preview shows a
    refused row in place with whatever it could read (`ACC-R41`): an amount is shown for a row whose
    date is not a date, and the reason names the date. The first problem in the file's own column
    order is the one reported, so a row with more than one is answered the same way every time.

    **The order of the rules is the spec's own order.** A row's own text is read first, because a
    value that cannot be read is what a report's line and reason are about; then its status, which
    `PPL-R22` settles by itself — *any other status* is skipped and counted as not completed; and
    then its currency, which is a rule about a row that happened (`PPL-R16`). A pending row in
    another currency is therefore a row that has not happened, exactly as it is for a sync, whose
    own count of such rows is taken over the ones the status filter kept.
    """
    posted_date, date_problem = _the_date_it_reads(raw, columns=columns)
    description, description_problem = _the_description_it_reads(raw, columns=columns)
    amount, amount_problem = _the_gross_it_reads(raw, columns=columns)
    fee, fee_problem = _the_amount_it_reads(raw, columns=columns, column="Fee")
    source_id = columns.value_at(raw, "Transaction ID")
    problem = (
        date_problem
        or description_problem
        or amount_problem
        or fee_problem
        or (None if source_id else NO_SOURCE_ID)
    )
    if (
        problem is not None
        or posted_date is None
        or amount is None
        or description is None
        or fee is None
    ):
        return Rejection(
            line=raw.line,
            reason=problem or NOTHING_READ,
            as_the_file_reads=_as_read(raw),
            posted_date=posted_date,
            amount=amount,
            description=description,
        )
    row = FileRow(
        line=raw.line,
        posted_date=posted_date,
        source_id=source_id,
        amount=amount,
        description=description,
        payee=_or_nothing(columns.value_at(raw, "Name")),
        status=columns.value_at(raw, "Status"),
        fee=fee,
        as_the_file_reads=_as_read(raw),
        event_code=_or_nothing(columns.value_at(raw, "Transaction Event Code")),
        left_out_of_reports=paypal.is_a_funding_credit(
            event_code=_or_nothing(columns.value_at(raw, "Transaction Event Code")), amount=amount
        ),
    )
    if not row.is_completed:
        # `PPL-R22`: PayPal has not completed this row, so there is nothing to store and nothing to
        # refuse. It is still a row, because a preview shows the line it is skipping.
        return row
    if not mapping.is_the_households_currency(columns.value_at(raw, "Currency")):
        return Rejection(
            line=raw.line,
            reason=the_currency_reason(columns.value_at(raw, "Currency")),
            as_the_file_reads=_as_read(raw),
            posted_date=posted_date,
            amount=amount,
            description=description,
        )
    return row


def _the_date_it_reads(
    raw: ActivityRow, *, columns: ActivityColumns
) -> tuple[date | None, str | None]:
    """`PPL-R22`: the row's *Date* as the file's own form reads it, or the reason it does not."""
    value = columns.value_at(raw, "Date")
    try:
        return _the_date_of(value), None
    except AnActivityRowCannotBeStored as refusal:
        return None, refusal.message


def _the_date_of(value: str) -> date:
    """`PPL-R22`: `MM/DD/YYYY`, and nothing else — a date that does not match is never guessed at.

    The file writes the localized completion date, so the numbers are read as the month, the day and
    a four-digit year: `31/02/2026` is not the 3rd of February and is not read as anything, which is
    `ACC-R40`'s rule applied to a form that has no ambiguous order to ask about.
    """
    parts = value.split("/")
    if len(parts) != 3 or not all(part.isdigit() for part in parts) or len(parts[2]) != 4:
        raise AnActivityRowCannotBeStored(the_date_reason(value))
    month, day, year = (int(part) for part in parts)
    try:
        return date(year, month, day)
    except ValueError as refusal:
        raise AnActivityRowCannotBeStored(the_date_reason(value)) from refusal


def _the_amount_it_reads(
    raw: ActivityRow, *, columns: ActivityColumns, column: str
) -> tuple[Money | None, str | None]:
    """`PPL-R22`, `ACC-R42`: one of the row's two amounts, or the reason it is not one.

    `Money.parse` is the one rule that reads an amount (`SPD-R02`), so a comma is a thousands
    separator and a point is the decimal mark here exactly as they are for a synced row. What is
    this module's own is the sentence: a report names the column the value came from.
    """
    value = columns.value_at(raw, column)
    try:
        return Money.parse(value), None
    except InvalidMoney:
        return None, the_amount_reason(column, value)


def _the_gross_it_reads(
    raw: ActivityRow, *, columns: ActivityColumns
) -> tuple[Money | None, str | None]:
    """`PPL-R22`, `ACC-R26`: the row's gross, or the reason it is not a transaction.

    A gross that comes to nothing is refused rather than stored as a row of no money: the rule is
    about transactions rather than about how one was entered (`ACC-R26`), so it reads a file's row
    exactly as it reads a synced one. The *fee* is read without that check, because a fee of nothing
    is the ordinary case — PayPal took no fee — and `PPL-R14` reads it as no second row.
    """
    amount, problem = _the_amount_it_reads(raw, columns=columns, column="Gross")
    if problem is None and amount is not None and amount.is_zero:
        return None, the_nothing_amount_reason(columns.value_at(raw, "Gross"))
    return amount, problem


def _the_description_it_reads(
    raw: ActivityRow, *, columns: ActivityColumns
) -> tuple[str | None, str | None]:
    """`PPL-R23`, `PPL-R13`: the row's description, or the reason it has none.

    The three names are the file's own `Name`, `Subject` and `Type`, read in that order — the other
    party's name, the subject the holder typed, and PayPal's words for what the transaction was —
    and the first that is not blank is the description. All three blank is a row with nothing to be
    called, which the schema refuses for every row.
    """
    description = paypal.the_description_of(
        columns.value_at(raw, "Name"),
        columns.value_at(raw, "Subject") if columns.has("Subject") else "",
        columns.value_at(raw, "Type"),
    )
    if not description:
        return None, NO_DESCRIPTION
    return description, None


def the_date_reason(value: str) -> str:
    """`PPL-R22`: what a report says about a date that is not written in the file's own form."""
    if not value:
        return "The Date column is empty, and a row needs one."
    return f"The date {value} is not in the form {DATE_FORM}."


def the_amount_reason(column: str, value: str) -> str:
    """`PPL-R22`: what a report says about a value that is not an amount, naming its column."""
    if not value:
        return f"The {column} column is empty, and a row needs one."
    return f"The {column} value {value} is not a number."


def the_nothing_amount_reason(value: str) -> str:
    """`ACC-R26`, `PPL-R23`: what a report says about a gross that comes to nothing."""
    return f"The Gross value {value} is not a transaction."


def the_currency_reason(currency: str) -> str:
    """`PPL-R16`, `PPL-R23`: what a report says about a row the household cannot keep.

    The words are the approved page's own (`docs/mocks/phase-23-paypal/states.html`, line 87): the
    row's currency and the one currency Spendle keeps. A sync says the same thing its own way — in
    the run's sentence, with the currencies named (`paypal.the_sentence_about_other_currencies`).
    """
    return (
        f"The row is in {currency}. Spendle keeps one currency,"
        f" {mapping.THE_HOUSEHOLDS_CURRENCY.value}."
    )


def _or_nothing(value: str) -> str | None:
    """`ACC-R22`: a name of nothing but space is held as nothing."""
    return value or None


def _as_read(raw: ActivityRow) -> str:
    """`ACC-R47`: the row as the file reads, which is its fields in their own order."""
    return ",".join(str(value) for value in raw.values)
