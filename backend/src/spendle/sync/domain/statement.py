"""The Venmo account statement: its header, its columns, and the row each record becomes.

`VNM-R04` to `VNM-R10`, and every rule is the file's own rather than a call's. A statement opens
with records that name the account and the section, so the **header is found** rather than taken
for the file's first record (`VNM-R04`); a column is read by its own name rather than by its
position (`VNM-R05`); a date is written `2026-10-14T18:30:00`, an ISO 8601 local value with no
zone; money is written `- $48.00` — a sign, a space and a symbol — with no sign at all meaning
money in; the one status word that means a row happened is `Complete`; and a fee is a column of the
row rather than a row of its own. `map_the_statement` is the one place a record is judged, so a
preview and the import that follows it cannot read one statement two ways.

**Two records of the file are not rows at all.** The month's beginning and ending balance stand
around the activity in records that name no id, no date and no type (`VNM-R10`), so a record is a
statement row when it carries an `ID` or a `Datetime` — and the two balances are read beside the
rows rather than as any of them: the ending one is what an import stores as the mapped account's
snapshot. Because the file dates neither balance, the day that snapshot is dated by is the last day
of the month the statement's own rows state (`the_month_of`).

**The date is the file's own day, and the zone the file writes in is not assumed.** `Datetime` is a
local value with no offset, so its own calendar date is the row's date: moving it by a zone the
file does not name would make the row disagree with the statement a member is reconciling against,
which is the reading `ACC-R49` gives an OFX stamp. Which zone the file writes its values in is item
8 of `docs/research/venmo.md` section 5 — settled by the check against a real statement rather than
guessed at here.

**A reason is the file's own sentence**, because a report shows it beside the line it is about
(`ACC-R47`): the approved page's own words (`docs/mocks/phase-24-venmo/states.html`) name the
column a value came from, which is what a member needs to download the statement again. A row that
has not happened is skipped rather than refused (`VNM-R06`), exactly as `PPL-R22` reads the same
word for PayPal's file: nothing has happened yet, so it is counted as **not complete** and not
among the rows Spendle refused.
"""

from __future__ import annotations

import calendar
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime

from spendle.shared.domain.errors import InvalidMoney
from spendle.shared.domain.money import Currency, Money
from spendle.sync.domain.errors import (
    AStatementRowCannotBeStored,
    StatementFileHasNoColumns,
    StatementIsNotInTheHouseholdsCurrency,
)

#: `VNM-R05`: the five columns a statement must hold. A file without one is refused whole, naming
#: it.
REQUIRED_COLUMNS: tuple[str, ...] = ("ID", "Datetime", "Type", "Status", "Amount (total)")
#: `VNM-R05`: the seven a statement may hold as well, which are read when the header carries them.
#: `Funding Source` names the card or bank a payment was funded by (`docs/research/venmo.md`
#: section 3) and this version stores no fact of a row from it: it is here because the rule names
#: it as a column the reader reads, and because the page names the columns the file was found to
#: hold.
OPTIONAL_COLUMNS: tuple[str, ...] = (
    "Note",
    "From",
    "To",
    "Amount (fee)",
    "Funding Source",
    "Beginning Balance",
    "Ending Balance",
)
#: `VNM-R04`: the two column names that tell the header from the records before it. A statement's
#: first two records name the account and the section and carry no column name at all, so the
#: record that carries both of these is the header whatever the records before it hold — and a row
#: cannot be mistaken for it, because a row's fields carry a value rather than the words `ID` and
#: `Datetime`.
HEADER_MARKERS: tuple[str, ...] = ("ID", "Datetime")
#: `VNM-R06`: the one status word that means the row happened. PayPal's file writes `Completed` and
#: its API a code; Venmo writes `Complete`, and the other words it may write are item 9 of
#: `docs/research/venmo.md` section 5.
STORABLE_STATUSES: frozenset[str] = frozenset({"Complete"})
#: `VNM-R07`: the form `Datetime` is written in, as the approved report draws it. A value that is
#: not this form is refused rather than read as a day: the form has no zone, and one that states an
#: offset would move the day with nothing saying it should.
DATE_FORM = "2026-10-14T18:30:00"
#: `VNM-R08`: the suffix a fee row's source id carries, and the words it is described by. The
#: suffix is what makes the pair two rows rather than one (`ACC-R25`), and the words are this
#: service's own name for what the fee is.
FEE_SUFFIX = ":fee"
THE_FEE_DESCRIPTION = "Venmo fee"
#: `VNM-R09`: the one currency a statement is written in. The file carries no currency column at
#: all, because Venmo writes statements in US dollars and nothing else — the only currency its user
#: agreement allows. A household whose money is in anything else is refused the import
#: (`check_the_households_currency`).
THE_STATEMENTS_CURRENCY = Currency.USD

#: `VNM-R06`: what the preview's own column shows for a row Venmo did not complete.
NOT_COMPLETED = "Skip. Venmo did not complete it."
#: `VNM-R11`: what it shows for a row the account already holds.
ALREADY_IN_SPENDLE = "Skip. Spendle has this transaction."
#: `VNM-R07`: the two reasons a row's own text can stop it, which name no value of their own.
NO_SOURCE_ID = "The row has no ID, and a row needs one."
NO_DESCRIPTION = "The row has no note and no other party, and a row needs one."
#: `VNM-R06`: what a rejection says when a record reads nothing and no reader said why. It cannot
#: happen — a reader that reads nothing always leaves a reason — and it is here so the shape of the
#: answer does not rest on an `assert` in shipped code (`S101`), exactly as PayPal's reader does
#: it.
NOTHING_READ = "that row reads as no transaction"


@dataclass(frozen=True)
class StatementRecord:
    """One record of a statement: the line it was read from, and its fields as written."""

    line: int
    values: Sequence[str]


@dataclass(frozen=True)
class StatementFile:
    """`VNM-R04`: a statement read to its end — every record it holds, with the line it came from.

    The reader hands over the file's records as they are rather than choosing the header, because
    *finding* the header is a rule about the file (`the_header_of`) rather than about a stream: the
    records before it are the words the account and the section are named by, and they are read
    like any other record.
    """

    records: Sequence[StatementRecord]


@dataclass(frozen=True)
class StatementColumns:
    """`VNM-R05`: where each column a statement holds sits, read from the header by its own name."""

    positions: Mapping[str, int]

    def has(self, column: str) -> bool:
        """Whether this statement holds a column at all, which is what an optional one is asked."""
        return column in self.positions

    def value_at(self, record: StatementRecord, column: str) -> str:
        """What a record holds in one column, with a short record missing rather than refused.

        A value is read with the space around it taken off: a statement writes a space after a
        comma as often as not, and a value of nothing but spaces is a value that is not there. A
        record with fewer fields than the header has columns — which the file's own shape does not
        make, and a broken one can — answers nothing rather than raising where a row is read.
        """
        position = self.positions.get(column)
        if position is None or position >= len(record.values):
            return ""
        return str(record.values[position]).strip()


@dataclass(frozen=True)
class StatementRow:
    """`VNM-R07`, `VNM-R08`: one statement row that can be stored, as the rules read it.

    Every fact is a value rather than the text it was written as, because the reading is what this
    module is for: the date is a calendar day (the file's value is local and is read as its own
    day), the amounts are minor units, and the status is the file's own word, kept so that a report
    can say which word stopped a row. `fee` is the row's own `Amount (fee)` and is `Money(0)` where
    the file leaves the column empty, which is what `VNM-R08` reads as no second row.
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

    @property
    def is_completed(self) -> bool:
        """`VNM-R06`: whether this row's status is the one word that means it happened."""
        return self.status in STORABLE_STATUSES


@dataclass(frozen=True)
class Rejection:
    """`VNM-R06`, `ACC-R47`: one record that was not stored, with its line, its reason and its row.

    The three parsed facts are what the record *did* read, and each is nothing only when that is
    the field that could not be read: a preview shows a refused row in place with whatever it could
    read (`ACC-R41` with the approved page, whose report names the line and the reason).
    """

    line: int
    reason: str
    as_the_file_reads: str
    posted_date: date | None = None
    amount: Money | None = None
    description: str | None = None


@dataclass(frozen=True)
class MappedStatement:
    """`VNM-R04` to `VNM-R10`: every row a statement holds, and the two balances around them.

    One sequence rather than two lists, because the order is the file's and a preview shows the
    first twenty lines *of the file*, a refused one in its place (`ACC-R41`). The three properties
    are what a report counts, and they are read from the rows themselves, so a preview's counts and
    the report's cannot disagree about what a statement holds.
    """

    rows: tuple[StatementRow | Rejection, ...]
    #: `VNM-R10`: the month's opening balance as the file states it, or nothing if it states none.
    beginning_balance: Money | None = None
    #: `VNM-R10`: the month's closing balance, which an import stores as the account's snapshot.
    ending_balance: Money | None = None

    @property
    def rows_in_the_file(self) -> int:
        """`ACC-R44`, `ACC-R47`: how many rows the statement holds, refused ones among them."""
        return len(self.rows)

    @property
    def rows_to_store(self) -> tuple[StatementRow, ...]:
        """`VNM-R06`: the rows that happened, in the file's order, which an import stores."""
        return tuple(row for row in self.rows if isinstance(row, StatementRow) and row.is_completed)

    @property
    def not_completed(self) -> int:
        """`VNM-R06`: how many rows Venmo did not complete, which are skipped and counted."""
        return sum(1 for row in self.rows if isinstance(row, StatementRow) and not row.is_completed)

    @property
    def rejected(self) -> tuple[Rejection, ...]:
        """`VNM-R06`, `ACC-R47`: the rows that could not be read, in the file's order."""
        return tuple(row for row in self.rows if isinstance(row, Rejection))


def the_header_of(file: StatementFile) -> tuple[str, ...]:
    """`VNM-R04`: the record whose fields carry the column names, whatever comes before it.

    A statement opens with records that name the account and the section, so the header is *found*
    rather than taken for the file's first record. A file with no such record is a file whose
    header was not found, and it answers with nothing rather than raising: the columns' own refusal
    (`require_the_columns`) is what names every column a statement needs, so a preview can still
    say what the file held.
    """
    index = _the_index_of_the_header(file)
    return () if index is None else tuple(file.records[index].values)


def the_columns_found(file: StatementFile) -> tuple[str, ...]:
    """`VNM-R05` with the approved page: the columns the file holds that this reader reads.

    The page names them before it shows a row — *Spendle found all the columns that it needs* — so
    what a screen draws is the file's own header rather than a second list of the columns the
    application reads, and a column Venmo wrote that nothing here reads is not offered as one.
    """
    header = the_header_of(file)
    return tuple(
        column for column in header if column in REQUIRED_COLUMNS or column in OPTIONAL_COLUMNS
    )


def require_the_columns(file: StatementFile) -> StatementColumns:
    """`VNM-R05`: the statement's columns by their names, or the refusal naming each one it lacks.

    The whole file is refused rather than its records, because a column the file has not got is a
    fact about the download: no record of it could be read the way a record of a file that has the
    column is read, and a member fixes it by downloading the statement again. A header that was
    never found holds no column at all, so such a file is refused with every required column named.
    """
    positions = {column: index for index, column in enumerate(the_header_of(file))}
    missing = tuple(column for column in REQUIRED_COLUMNS if column not in positions)
    if missing:
        raise StatementFileHasNoColumns(missing)
    return StatementColumns(positions=positions)


def map_the_statement(file: StatementFile) -> MappedStatement:
    """`VNM-R04` to `VNM-R10`: every row of the statement, read or refused, with its line.

    Nothing here raises for a record: one that cannot be read is a `Rejection`, because the rest of
    the statement still imports (`ACC-R43`). What *can* raise has already raised — the columns were
    judged before a record was read.
    """
    columns = require_the_columns(file)
    records = _the_records_after_the_header(file)
    return MappedStatement(
        rows=tuple(
            _the_row(record, columns=columns)
            for record in records
            if _is_a_statement_row(record, columns=columns)
        ),
        beginning_balance=_the_balance_of(records, columns=columns, column="Beginning Balance"),
        ending_balance=_the_balance_of(records, columns=columns, column="Ending Balance"),
    )


def check_the_households_currency(currency: str) -> str:
    """`VNM-R09`, `SPD-R07`: the household's money has to be the currency a statement is written in.

    The statement carries no currency column at all — Venmo writes one in US dollars and nothing
    else — so there is nothing in the file to compare with the household's money. A household whose
    money is in another currency is therefore refused the import, with its own currency named,
    rather than having every amount of the statement read as dollars it is not. The household's
    currency is read as the code it is, so `usd` is `USD`, exactly as `SYN-R17` reads a source's
    own word.
    """
    if currency.strip().upper() != THE_STATEMENTS_CURRENCY.value:
        raise StatementIsNotInTheHouseholdsCurrency(household_currency=currency)
    return THE_STATEMENTS_CURRENCY.value


@dataclass(frozen=True)
class TheMonthOfAStatement:
    """`VNM-R10`: the calendar month a statement covers, as its own first day and its last."""

    first_day: date
    last_day: date


@dataclass(frozen=True)
class TheClosingBalance:
    """`VNM-R10`, `SYN-R39`: a statement's closing balance, and the day the snapshot is dated by."""

    amount: Money
    balance_date: date


def the_month_of(mapped: MappedStatement) -> TheMonthOfAStatement | None:
    """`VNM-R10`: the month a statement covers, read from the newest date its own rows state.

    The file states no date beside its two balances — the balance records name no id, no date and no
    type — so the month a statement is *of* is the month its activity falls in, and the day its
    closing balance is dated by is that month's last day, which is what the approved page draws as
    *Balance on 31 Oct 2026* (`docs/mocks/phase-24-venmo/`). Every record that states a date counts,
    whether it will be stored or not: a row Venmo did not complete still says which month the
    statement is of, and a row whose date cannot be read says nothing. A file whose only records are
    undated has no month, which is nothing rather than a guess.
    """
    stated = [row.posted_date for row in mapped.rows if row.posted_date is not None]
    if not stated:
        return None
    first_day = max(stated).replace(day=1)
    return TheMonthOfAStatement(first_day=first_day, last_day=_the_last_day_of(first_day))


def the_closing_balance_of(mapped: MappedStatement) -> TheClosingBalance | None:
    """`VNM-R10`, `SYN-R39`: the ending balance as the account's snapshot, or nothing at all.

    Nothing is the answer in each of the three cases the rule leaves: a file that states no closing
    balance, a file whose closing balance is not an amount, and a file that states one but states no
    dated row — a snapshot carries the day its balance is *for* (`SYN-R39`), and a day Spendle
    invented would file the balance under a month the file never named. None of the three is a
    refusal: the rows import either way, and the report says no balance was kept.
    """
    month = the_month_of(mapped)
    if mapped.ending_balance is None or month is None:
        return None
    return TheClosingBalance(amount=mapped.ending_balance, balance_date=month.last_day)


def _the_last_day_of(month: date) -> date:
    """`VNM-R10`: the last day of the month `month` falls in, which is the calendar's own."""
    return month.replace(day=calendar.monthrange(month.year, month.month)[1])


def _the_index_of_the_header(file: StatementFile) -> int | None:
    """`VNM-R04`: where the header sits, or nothing when no record carries the column names.

    The header is the first record whose fields hold both of the markers — the two column names a
    statement's own preamble cannot carry — so the finding holds whether the file opens with two
    records, with none, or with something Venmo has not written before.
    """
    for index, record in enumerate(file.records):
        values = {value.strip() for value in record.values}
        if all(marker in values for marker in HEADER_MARKERS):
            return index
    return None


def _the_records_after_the_header(file: StatementFile) -> tuple[StatementRecord, ...]:
    """`VNM-R04`: the records the activity and the balances are read from, preamble out."""
    index = _the_index_of_the_header(file)
    return () if index is None else tuple(file.records[index + 1 :])


def _is_a_statement_row(record: StatementRecord, *, columns: StatementColumns) -> bool:
    """`VNM-R05`, `VNM-R10`: whether this record is activity rather than one of the two balances.

    The rule is the file's own: a record that carries **no `ID` and no `Datetime`** is not a row.
    The month's beginning and ending balance name neither, so they are not rows and are counted as
    nothing at all; a record that carries one of the two *is* a row, and one whose other field is
    blank is a row that is refused, with the reason naming what it has not got.
    """
    return bool(columns.value_at(record, "ID") or columns.value_at(record, "Datetime"))


def _the_balance_of(
    records: Sequence[StatementRecord], *, columns: StatementColumns, column: str
) -> Money | None:
    """`VNM-R10`: the month's balance as the record that carries it states it, or nothing.

    The two balances stand in records of their own — the ones that are not activity — and the file
    states each of them once, so the first record that carries a value is the month's own. A
    balance that cannot be read is nothing rather than a refusal: the rows still import, and the
    report says that Spendle kept no balance.
    """
    for record in records:
        if _is_a_statement_row(record, columns=columns):
            continue
        value = columns.value_at(record, column)
        if value:
            try:
                return Money.parse(value)
            except InvalidMoney:
                return None
    return None


def _the_row(record: StatementRecord, *, columns: StatementColumns) -> StatementRow | Rejection:
    """One record: the facts it carries, or the reason it carries none (`VNM-R06` to `R08`).

    Every field is read even after an earlier one has been refused, because a preview shows a
    refused row in place with whatever it could read (`ACC-R41`): an amount is shown for a row
    whose date is not a date, and the reason names the date. The first problem in the file's own
    column order is the one reported, so a record with more than one is answered the same way every
    time.

    **The money is read before the two names**, which is the one place this reading leaves the
    file's own order: the payee is the party the sign does not put the holder on (`VNM-R07`), so
    which name is the payee is a fact about the amount. The status is read last, because `VNM-R06`
    settles a row that has not happened by itself — it is skipped and counted as not complete
    whatever else it holds, exactly as a pending row of PayPal's file is.
    """
    source_id = columns.value_at(record, "ID")
    posted_date, date_problem = _the_date_it_reads(record, columns=columns)
    amount, amount_problem = _the_total_it_reads(record, columns=columns)
    fee, fee_problem = _the_fee_it_reads(record, columns=columns)
    description, payee, description_problem = _the_names_it_reads(
        record, columns=columns, amount=amount
    )
    problem = (
        (None if source_id else NO_SOURCE_ID)
        or date_problem
        or amount_problem
        or fee_problem
        or description_problem
    )
    if (
        problem is not None
        or posted_date is None
        or amount is None
        or fee is None
        or not description
    ):
        return Rejection(
            line=record.line,
            reason=problem or NOTHING_READ,
            as_the_file_reads=_as_read(record),
            posted_date=posted_date,
            amount=amount,
            description=description,
        )
    return StatementRow(
        line=record.line,
        posted_date=posted_date,
        source_id=source_id,
        amount=amount,
        description=description,
        payee=payee,
        status=columns.value_at(record, "Status"),
        fee=fee,
        as_the_file_reads=_as_read(record),
    )


def _the_date_it_reads(
    record: StatementRecord, *, columns: StatementColumns
) -> tuple[date | None, str | None]:
    """`VNM-R07`: the record's *Datetime* as the file's form reads it, or the reason it is not."""
    value = columns.value_at(record, "Datetime")
    try:
        return _the_date_of(value), None
    except AStatementRowCannotBeStored as refusal:
        return None, refusal.message


def _the_date_of(value: str) -> date:
    """`VNM-R07`: `2026-10-14T18:30:00` and nothing else — a date that does not match is never read.

    The value is a *local* wall clock with no zone, so its own calendar date is the row's date and
    nothing is converted. A value that states an offset is refused rather than read as a day: the
    form has no zone, and reading one the file states would move the day in one direction or the
    other with nothing saying it should.
    """
    try:
        moment = datetime.fromisoformat(value)
    except ValueError as refusal:
        raise AStatementRowCannotBeStored(the_date_reason(value)) from refusal
    if moment.tzinfo is not None:
        raise AStatementRowCannotBeStored(the_date_reason(value))
    return moment.date()


def _the_total_it_reads(
    record: StatementRecord, *, columns: StatementColumns
) -> tuple[Money | None, str | None]:
    """`VNM-R07`, `ACC-R26`: the row's `Amount (total)`, or the reason it is not a transaction.

    A total that comes to nothing is refused rather than stored as a row of no money: the rule is
    about transactions rather than about how one was entered (`ACC-R26`), so it reads a statement's
    record exactly as it reads a synced one. The *fee* is read without that check, because a fee of
    nothing is the ordinary case — the file leaves the column empty on most rows — and `VNM-R08`
    reads it as no second row.
    """
    amount, problem = _the_amount_it_reads(record, columns=columns, column="Amount (total)")
    if problem is None and amount is not None and amount.is_zero:
        return None, the_nothing_amount_reason(columns.value_at(record, "Amount (total)"))
    return amount, problem


def _the_fee_it_reads(
    record: StatementRecord, *, columns: StatementColumns
) -> tuple[Money | None, str | None]:
    """`VNM-R08`: the row's `Amount (fee)`, where a blank column is no fee at all.

    Venmo leaves the column empty on a row that carries no fee, so a blank is a fact about the row
    rather than a value that cannot be read: it is nothing, and a fee of nothing makes no second
    row. A value that is there and is not an amount is refused with the column named, because the
    fee row is half of a pair (`PPL-R14`) and half of a pair is not a row.
    """
    if not columns.value_at(record, "Amount (fee)"):
        return Money(0), None
    return _the_amount_it_reads(record, columns=columns, column="Amount (fee)")


def _the_amount_it_reads(
    record: StatementRecord, *, columns: StatementColumns, column: str
) -> tuple[Money | None, str | None]:
    """`VNM-R07`, `ACC-R42`: one of the row's two amounts, or the reason it is not one.

    `Money.parse` is the one rule that reads an amount (`SPD-R02`), so a comma is a thousands
    separator and a point is the decimal mark here exactly as they are for a synced row — and the
    file's own form, `- $48.00`, is that rule's own shape. What is this module's own is the
    sentence: a report names the column the value came from.
    """
    value = columns.value_at(record, column)
    try:
        return Money.parse(value), None
    except InvalidMoney:
        return None, the_amount_reason(column, value)


def _the_names_it_reads(
    record: StatementRecord, *, columns: StatementColumns, amount: Money | None
) -> tuple[str | None, str | None, str | None]:
    """`VNM-R07`: the row's description and its payee, or the reason it has neither.

    The payee is the party the sign does not put the account holder on — the `To` name for money
    out and the `From` name for money in — which is why the amount is read before the two names:
    the statement names both parties on every row, and the sign is what says which of them the
    holder is. The description is the first line of the note where there is one and that party's
    name where there is not; a row with no note and no other party has nothing to be called, which
    the schema refuses for every row (`description_is_not_blank`).
    """
    to = _or_nothing(columns.value_at(record, "To"))
    of = _or_nothing(columns.value_at(record, "From"))
    payee = of if amount is not None and amount.minor_units > 0 else to
    note = _the_first_line_of(columns.value_at(record, "Note"))
    description = note or payee or ""
    if not description:
        return None, None, NO_DESCRIPTION
    return description, payee, None


def _the_first_line_of(note: str) -> str:
    """`VNM-R07`: a member's own note read to its first line, which is what the row is called by.

    A note may wrap onto several lines — the real statement's own note did, and the file quotes it
    as one field — and the first line is the part a list of transactions shows. A note of nothing
    but a newline has no first line, and the row falls back to the other party's name.
    """
    lines = note.splitlines()
    return lines[0].strip() if lines else ""


def the_date_reason(value: str) -> str:
    """`VNM-R07`: what a report says about a date that is not written in the file's own form."""
    if not value:
        return "The Datetime column is empty, and a row needs one."
    return f"The Datetime value {value} is not in the form {DATE_FORM}."


def the_amount_reason(column: str, value: str) -> str:
    """`VNM-R07`, `VNM-R08`: what a report says about a value that is not an amount, naming its
    column."""
    if not value:
        return f"The {column} column is empty, and a row needs one."
    return f"The {column} value {value} is not a number."


def the_nothing_amount_reason(value: str) -> str:
    """`VNM-R07`, `ACC-R26`: what a report says about a total that comes to nothing."""
    return f"The Amount (total) value {value} is not a transaction."


def _or_nothing(value: str) -> str | None:
    """`ACC-R22`: a name of nothing but space is held as nothing."""
    return value or None


def _as_read(record: StatementRecord) -> str:
    """`ACC-R47`: the record as the file reads, which is its fields in their own order."""
    return ",".join(str(value) for value in record.values)
