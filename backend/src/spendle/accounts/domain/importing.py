"""The CSV import: what a file's columns are mapped to, and what each row becomes (`ACC-R39`-`R44`).

`ACC-R39` gives the mapping its shape — a posted date, a description, one signed amount or a pair of
debit and credit, and optionally a payee, a category and a memo — and `ACC-R40` gives it the format
the file's dates are written in. `the_columns_of` turns that into the positions it will read, and it
is the only place a mapping is judged, so a preview and the import that follows cannot read a file
differently. `map_rows` reads each record the reader hands over into a `MappedRow` or a `Rejection`,
with the line it came from, which is what `ACC-R47`'s report names.

An amount is parsed by `spendle.shared.domain.money`'s one rule (`SPD-R02`), so `ACC-R42`'s rounding
half away from zero is not a second implementation of it. A description is checked by
`spendle.accounts.domain.transactions`' own rule, and as a source's rather than a member's:
`ACC-R24` keeps what the file wrote, so `ACC-R19`'s 200-character cap is manual entry's alone.

Two decisions are the slice's rather than the spec's, and each is in the note. A mapping that names
a category column is refused (`ACC-R39` lets a mapping carry one, and `004` owns the categories, so
there is nothing to resolve a name to yet). And `ACC-R44`'s row count is the file's *data* rows: the
header is what the mapping names rather than a transaction, so a file with a header and 20,000 rows
is at the limit.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from spendle.accounts.domain.accounts import Account, AccountStatus
from spendle.accounts.domain.errors import (
    AccountArchived,
    CategoryColumnNotSupported,
    ContradictoryColumnMapping,
    FileTooLarge,
    IncompleteColumnMapping,
    TooManyRows,
    UnknownColumnInTheFile,
    UnknownDateFormat,
    UnknownDateOrder,
)
from spendle.accounts.domain.transactions import check_amount, check_description
from spendle.shared.domain.errors import InvalidDate, InvalidMoney, SpendleError
from spendle.shared.domain.money import Money

#: `ACC-R44`: a file is at most 5 MB, measured as the member's own file is.
MAXIMUM_FILE_BYTES = 5 * 1024 * 1024
#: `ACC-R44`: a file is at most 20,000 rows, the header not among them.
MAXIMUM_ROWS = 20_000
#: `ACC-R41`: a preview shows the first twenty mapped rows.
PREVIEW_ROWS = 20
#: What a rejection says when a row reads nothing and no reader said why. It cannot happen — a
#: reader that reads nothing always leaves a reason — and it is here so the shape of the answer does
#: not rest on an `assert` in shipped code (`S101`).
NOTHING_READ = "that row reads as no transaction"


class DateFormat(StrEnum):
    """`ACC-R40`: how a file writes its dates, and the order each one settles."""

    ISO = "YYYY-MM-DD"
    MONTH_FIRST = "MM/DD/YYYY"
    DAY_FIRST = "DD/MM/YYYY"

    @property
    def order(self) -> DateOrder | None:
        """`ACC-R40`: the order this format reads by, or nothing where it leaves none ambiguous.

        `YYYY-MM-DD` says which number is which, so a mapping of that format has no order to name;
        the two slashed formats are the ones where a member's answer is the fact that decides.
        """
        if self is DateFormat.MONTH_FIRST:
            return DateOrder.MONTH_FIRST
        if self is DateFormat.DAY_FIRST:
            return DateOrder.DAY_FIRST
        return None


class DateOrder(StrEnum):
    """`ACC-R40`: which number comes first where a date is written ambiguously."""

    MONTH_FIRST = "MONTH_FIRST"
    DAY_FIRST = "DAY_FIRST"


def parse_date_format(value: str) -> DateFormat:
    """`ACC-R40`: a format as a request names one, or the refusal saying what was not one."""
    try:
        return DateFormat(value)
    except ValueError as exc:
        raise UnknownDateFormat(value) from exc


def parse_date_order(value: str) -> DateOrder:
    """`ACC-R40`: an order as a request names one, or the refusal saying what was not one."""
    try:
        return DateOrder(value)
    except ValueError as exc:
        raise UnknownDateOrder(value) from exc


@dataclass(frozen=True)
class ColumnMapping:
    """`ACC-R39`, `ACC-R40`: which of the file's columns is what, and how its dates read."""

    date_column: str
    description_column: str
    amount_column: str | None = None
    debit_column: str | None = None
    credit_column: str | None = None
    payee_column: str | None = None
    category_column: str | None = None
    memo_column: str | None = None
    date_format: DateFormat = DateFormat.ISO
    date_order: DateOrder | None = None


@dataclass(frozen=True)
class Columns:
    """`ACC-R39`: a mapping resolved to the columns a file holds, by position.

    This is what a mapping check answers with, so the read that follows cannot meet a column that is
    not there: `ACC-R39`'s rules are all decided here, against the file's own header.
    """

    date: int
    description: int
    amount: int | None
    debit: int | None
    credit: int | None
    payee: int | None
    memo: int | None
    date_format: DateFormat
    date_order: DateOrder


@dataclass(frozen=True)
class RawRow:
    """One record of a file: the line it was read from, and the fields as the file wrote them."""

    line: int
    values: Sequence[str]


@dataclass(frozen=True)
class CsvFile:
    """`ACC-R39`: a file read to its end: the header its columns are named by, and its rows."""

    header: Sequence[str]
    rows: Sequence[RawRow]


@dataclass(frozen=True)
class MappedRow:
    """`ACC-R41`, `ACC-R42`: one row of a file as it would be stored.

    `as_the_file_reads` is the row's own fields as the file wrote them, which a report shows beside
    what became of it (`ACC-R47`): a duplicate names the row it already is *and* the row it read.

    `source_id` is what a source gave the row, and it is nothing for a CSV row because `ACC-R39`
    maps no such column: an OFX transaction's `FITID` is what `ACC-R49` puts here, and it is the
    identity `ACC-R46` counts a duplicate by where there is one (`ACC-R25`).
    """

    line: int
    posted_date: date
    amount: Money
    description: str
    payee: str | None
    note: str | None
    as_the_file_reads: str
    source_id: str | None = None


@dataclass(frozen=True)
class Rejection:
    """`ACC-R47`: one row that was not stored, with its line, its reason and the row itself.

    The three parsed facts are what the row *did* read, and each is nothing only when that is the
    field that could not be read: a preview shows a rejected row in place with whatever it could
    read (`ACC-R41` with the mock's preview, whose rejected row still shows its amount), and the
    reason names the one field that stopped it.
    """

    line: int
    reason: str
    as_the_file_reads: str
    posted_date: date | None = None
    amount: Money | None = None
    description: str | None = None


@dataclass(frozen=True)
class MappedFile:
    """`ACC-R41` to `ACC-R43`: every row of a file, in the file's own order, mapped or refused.

    One sequence rather than two lists, because the order is the file's and a preview shows the
    first twenty rows *of the file*, refusals in place (`ACC-R41` with the mock's preview).
    """

    rows: tuple[MappedRow | Rejection, ...]

    @property
    def rows_in_the_file(self) -> int:
        """`ACC-R44`, `ACC-R47`: how many rows the file holds, refused ones among them."""
        return len(self.rows)

    @property
    def accepted(self) -> tuple[MappedRow, ...]:
        """`ACC-R47`: the rows that would be stored, in the file's order."""
        return tuple(row for row in self.rows if isinstance(row, MappedRow))

    @property
    def rejected(self) -> tuple[Rejection, ...]:
        """`ACC-R47`: the rows that would not, in the file's order."""
        return tuple(row for row in self.rows if isinstance(row, Rejection))


def check_file_size(size_in_bytes: int) -> int:
    """`ACC-R44`: the file's own size, refused whole with the limit it broke."""
    if size_in_bytes > MAXIMUM_FILE_BYTES:
        raise FileTooLarge(limit_in_bytes=MAXIMUM_FILE_BYTES, size_in_bytes=size_in_bytes)
    return size_in_bytes


def check_row_count(rows: int) -> int:
    """`ACC-R44`: how many rows a file holds, refused whole with the limit it broke."""
    if rows > MAXIMUM_ROWS:
        raise TooManyRows(limit=MAXIMUM_ROWS, rows=rows)
    return rows


def require_import_allowed(account: Account) -> Account:
    """`ACC-R06` with `ACC-R48`: whether new rows may arrive on this account at all.

    An archived account takes no new entry, which is the rule every writer of a row meets. Nothing
    else about the account is refused: `ACC-R19`'s refusal of manual entry on a linked account is
    about a hand-typed row, and an imported row carries the identity `ACC-R25` needs, so a later
    sync meets it as a duplicate rather than as a second row (the slice's decision, in its note).
    """
    if account.status is not AccountStatus.ACTIVE:
        raise AccountArchived()
    return account


def the_columns_of(mapping: ColumnMapping, *, header: Sequence[str]) -> Columns:
    """`ACC-R39`, `ACC-R40`: the mapping as the positions it reads, or the refusal it cannot be.

    Every check is here so that the read which follows cannot meet a column that is not there, and
    the checks are in the order a member can act on: the columns that must exist, the amount the row
    needs, then the two words that say how its dates are written.
    """
    date = _the_position_of(mapping.date_column, header=header, field="date_column")
    description = _the_position_of(
        mapping.description_column, header=header, field="description_column"
    )
    taken = {date: "date_column"}
    _require_unused(description, taken=taken, field="description_column")
    taken[description] = "description_column"
    amount, debit, credit = _the_amount_columns(mapping, header=header, taken=taken)
    order = _the_order_of(mapping)
    if mapping.category_column is not None:
        # The slice's decision, in its note: nothing of this phase can store a category.
        raise CategoryColumnNotSupported()
    return Columns(
        date=date,
        description=description,
        amount=amount,
        debit=debit,
        credit=credit,
        payee=_the_optional_position(mapping.payee_column, header=header, field="payee_column"),
        memo=_the_optional_position(mapping.memo_column, header=header, field="memo_column"),
        date_format=mapping.date_format,
        date_order=order,
    )


def the_rows_to_show(
    rows: Sequence[MappedRow | Rejection], *, limit: int = PREVIEW_ROWS
) -> tuple[MappedRow | Rejection, ...]:
    """`ACC-R41`: the first rows of a file, which a preview shows before anything is stored."""
    return tuple(rows[:limit])


def map_rows(file: CsvFile, *, columns: Columns) -> MappedFile:
    """`ACC-R40` to `ACC-R43`: every row of the file, mapped or refused with the line it came from.

    Nothing here raises for a row: a row that cannot be read is a `Rejection`, because `ACC-R43`
    keeps the rest of the file importing. What *can* raise has already raised — the mapping was
    judged before a row was read, and the limits before that.
    """
    return MappedFile(
        rows=tuple(_the_row(raw, columns=columns) for raw in file.rows),
    )


def _the_row(raw: RawRow, *, columns: Columns) -> MappedRow | Rejection:
    """One row: the facts it carries, or the reason it carries none (`ACC-R40`, `R42`, `R43`).

    Every field is read even after an earlier one has been refused, because a preview shows a
    rejected row in place with whatever it could read (`ACC-R41`): an amount is shown for a row
    whose date is not one, and the reason names the date. The first problem in the file's own column
    order is the one reported, so a row with more than one is answered the same way every time.
    """
    posted_date, date_problem = _the_date_it_reads(raw, columns=columns)
    amount, amount_problem = _the_amount_it_reads(raw, columns=columns)
    description, description_problem = _the_description_it_reads(raw, columns=columns)
    problem = date_problem or amount_problem or description_problem
    if (
        problem is None
        and posted_date is not None
        and amount is not None
        and description is not None
    ):
        return MappedRow(
            line=raw.line,
            posted_date=posted_date,
            amount=amount,
            description=description,
            payee=_or_nothing(_the_optional_value(raw, columns.payee)),
            note=_or_nothing(_the_optional_value(raw, columns.memo)),
            as_the_file_reads=_as_read(raw),
        )
    return Rejection(
        line=raw.line,
        reason=problem or NOTHING_READ,
        as_the_file_reads=_as_read(raw),
        posted_date=posted_date,
        amount=amount,
        description=description,
    )


def _the_date_it_reads(raw: RawRow, *, columns: Columns) -> tuple[date | None, str | None]:
    """`ACC-R40`: the row's date as the mapping reads it, or the reason it cannot be read."""
    try:
        return _the_date_of(_the_value_at(raw, columns.date), columns=columns), None
    except SpendleError as refusal:
        return None, refusal.message


def _the_amount_it_reads(raw: RawRow, *, columns: Columns) -> tuple[Money | None, str | None]:
    """`ACC-R42` with `ACC-R26`: the row's amount in minor units, or the reason it has none."""
    try:
        return check_amount(_the_amount_of(raw, columns=columns)), None
    except SpendleError as refusal:
        return None, refusal.message


def _the_description_it_reads(raw: RawRow, *, columns: Columns) -> tuple[str | None, str | None]:
    """`ACC-R43` with `ACC-R24`: the row's description, or the reason it has none."""
    try:
        return (
            check_description(_the_value_at(raw, columns.description), manual=False),
            None,
        )
    except SpendleError as refusal:
        return None, refusal.message


def _the_date_of(value: str, *, columns: Columns) -> date:
    """`ACC-R40`: the date one row's date column holds, or the refusal of a date that is not one.

    A date is read by the format the mapping named and, where that format is ambiguous, by the order
    beside it. Nothing is guessed: a shape that does not match, a day the month has not got, and a
    year that is not four digits are all the same refusal, and a row of `31/02/2026` is never read
    as the 3rd of February (`ACC-S38`).
    """
    text = value.strip()
    if columns.date_format is DateFormat.ISO:
        try:
            return date.fromisoformat(text)
        except ValueError as exc:
            raise InvalidDate(
                f"{text!r} is not a date written as {columns.date_format.value}"
            ) from exc
    parts = text.split("/")
    if len(parts) != 3 or not all(part.isdigit() for part in parts) or len(parts[2]) != 4:
        raise InvalidDate(f"{text!r} is not a date written as {columns.date_format.value}")
    first, second, year = (int(part) for part in parts)
    month, day = (first, second) if columns.date_order is DateOrder.MONTH_FIRST else (second, first)
    try:
        return date(year, month, day)
    except ValueError as exc:
        raise InvalidDate(f"{text!r} is not a date written as {columns.date_format.value}") from exc


def _the_amount_of(raw: RawRow, *, columns: Columns) -> Money:
    """`ACC-R39`, `ACC-R42`: the row's amount, from one signed column or from a debit and a credit.

    A single column is read exactly as it is written, sign and all. A pair is read by the column
    rather than by the number: what a debit holds is money out and what a credit holds is money in,
    so `ACC-S40`'s `250.00` is `-25000` in one and `25000` in the other, and a bank that writes its
    debits as negative numbers means the same thing by them. A row that fills both, or neither, is a
    row with no one amount, and it is refused with a reason rather than guessed at.
    """
    if columns.amount is not None:
        return Money.parse(_the_value_at(raw, columns.amount).strip())
    debit = _the_value_at(raw, columns.debit).strip() if columns.debit is not None else ""
    credit = _the_value_at(raw, columns.credit).strip() if columns.credit is not None else ""
    if not debit and not credit:
        raise InvalidMoney("that row carries no amount")
    if debit and credit:
        raise InvalidMoney("that row carries a debit and a credit, and one row is one amount")
    if debit:
        return -abs(Money.parse(debit))
    return abs(Money.parse(credit))


def _the_position_of(column: str, *, header: Sequence[str], field: str) -> int:
    """`ACC-R39`: where a column a mapping must name sits in the file, or the refusal."""
    if not column or column not in header:
        raise UnknownColumnInTheFile(column, field=field)
    return list(header).index(column)


def _the_optional_position(column: str | None, *, header: Sequence[str], field: str) -> int | None:
    """`ACC-R39`: where an optional column sits, or nothing when the mapping names none."""
    if column is None:
        return None
    return _the_position_of(column, header=header, field=field)


def _the_amount_columns(
    mapping: ColumnMapping, *, header: Sequence[str], taken: dict[int, str]
) -> tuple[int | None, int | None, int | None]:
    """`ACC-R39`: one signed amount column or a debit and a credit pair, and never both.

    Half a pair is refused with the other half named, because one of the two a member meant is
    missing and guessing which is not something a file's columns can be asked.
    """
    amount = _the_optional_position(mapping.amount_column, header=header, field="amount_column")
    debit = _the_optional_position(mapping.debit_column, header=header, field="debit_column")
    credit = _the_optional_position(mapping.credit_column, header=header, field="credit_column")
    if amount is not None and (debit is not None or credit is not None):
        raise ContradictoryColumnMapping(
            "An amount column and a debit and credit pair cannot both be read: a mapping names one"
            " or the other.",
            field="amount_column",
        )
    if amount is None and debit is None and credit is None:
        raise IncompleteColumnMapping(
            "A mapping needs a signed amount column, or a debit and a credit pair.",
            field="amount_column",
        )
    if (debit is None) != (credit is None):
        raise IncompleteColumnMapping(
            "A debit and a credit are a pair: a mapping names both or neither.",
            field="credit_column" if credit is None else "debit_column",
        )
    used = [(amount, "amount_column"), (debit, "debit_column"), (credit, "credit_column")]
    for position, field in used:
        if position is not None:
            _require_unused(position, taken=taken, field=field)
            taken[position] = field
    return amount, debit, credit


def _require_unused(position: int, *, taken: dict[int, str], field: str) -> None:
    """`ACC-R39`: one column is one kind of fact, so no field of a mapping may read it twice."""
    if position in taken:
        raise ContradictoryColumnMapping(
            f"Two fields of a mapping name one column, and a column holds one kind of fact:"
            f" {taken[position]} and {field}.",
            field=field,
        )


def _the_order_of(mapping: ColumnMapping) -> DateOrder:
    """`ACC-R40`: the order the mapping reads by, or the refusal of two things that disagree.

    The format's own order is what a mapping gets when it names none of its own, and an order that
    contradicts the format is refused rather than obeyed: a member who sent `DD/MM/YYYY` with
    `MONTH_FIRST` has said two things, and one of them is wrong.
    """
    named = mapping.date_format.order
    if mapping.date_order is None:
        # `YYYY-MM-DD` carries its order, so a placeholder is what an unambiguous format gets: it is
        # never read by it, and `_the_date_of` reads only the format for that one.
        return named if named is not None else DateOrder.MONTH_FIRST
    if named is not None and mapping.date_order is not named:
        raise ContradictoryColumnMapping(
            f"A date written as {mapping.date_format.value} cannot be read"
            f" {mapping.date_order.value}.",
            field="date_order",
        )
    return mapping.date_order


def _the_value_at(raw: RawRow, position: int | None) -> str:
    """`ACC-R39`: what a row holds in one column, with a short row missing rather than refused.

    A row with fewer fields than the header is a row whose missing fields are nothing: a description
    that is nothing is refused (`ACC-R43`), and an amount that is nothing is not a number.
    """
    if position is None or position >= len(raw.values):
        return ""
    return str(raw.values[position])


def _the_optional_value(raw: RawRow, position: int | None) -> str | None:
    """`ACC-R39`: an optional column's value, or nothing where the mapping named none."""
    if position is None:
        return None
    return _the_value_at(raw, position)


def _or_nothing(value: str | None) -> str | None:
    """`ACC-R22`: a payee or a note of nothing but space is held as nothing."""
    if value is None or not value.strip():
        return None
    return value.strip()


def _as_read(raw: RawRow) -> str:
    """`ACC-R47` with the mock: the row as the file reads, which is its fields in their own order.

    The quoting a field was written with is not kept — the reader hands over what the field *means*
    — so a row with a comma inside a quoted description reads here with a comma in the middle of it.
    """
    return ",".join(str(value) for value in raw.values)
