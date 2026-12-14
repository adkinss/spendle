"""The Venmo statement as a reader's rules: `VNM-R04` to `R09` (slice 24.3).

No route, no socket and no database: a statement is a file, and what a test holds is the row each
record of it becomes — or the reason it becomes none. The fixture statements of
`tests/support/venmo_statements/` are read by the real reader, so every rule below is held against
the shape a real statement has: the two records that name the account and the section, the header
whose first field is empty, and the two balance records around the month's activity.

**What is here is the file's own vocabulary, which is not PayPal's.** The header is *found* rather
than assumed (`VNM-R04`), the columns are read by their names rather than by their positions
(`VNM-R05`), the status word is `Complete` rather than PayPal's `Completed`, `Datetime` is an ISO
8601 local value with no zone, and money is written `- $48.00` — a sign, a space and a symbol — with
no sign at all meaning money in. The fee is a column of the row rather than a row of its own, and a
row with no fee leaves that column empty.

**The sentences a report shows are the approved pages'** (`docs/mocks/phase-24-venmo/`), written out
here rather than read from the module under test, so a sentence that drifts fails rather than
agreeing with itself.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

import pytest

from spendle.shared.domain.money import Money
from spendle.sync.domain.errors import (
    StatementFileHasNoColumns,
    StatementIsNotInTheHouseholdsCurrency,
)
from spendle.sync.domain.statement import (
    ALREADY_IN_SPENDLE,
    NOT_COMPLETED,
    MappedStatement,
    Rejection,
    StatementFile,
    StatementRow,
    check_the_households_currency,
    map_the_statement,
    the_closing_balance_of,
    the_columns_found,
    the_header_of,
    the_month_of,
)
from tests.support.venmo import (
    THE_BEGINNING_BALANCE,
    THE_COLUMNS,
    THE_ENDING_BALANCE,
    a_row,
    a_statement_of,
    the_statement_file,
)

#: The fixture's own six activity records (`tests/support/venmo_statements/`), by Venmo's own id.
THE_PAYMENT_IN = "3412345678901234561"
THE_PAYMENT_OUT = "3412345678901234562"
THE_TRANSFER = "3412345678901234563"
THE_PENDING = "3412345678901234564"
THE_BAD_DATE = "3412345678901234565"
THE_THOUSANDS = "3412345678901234566"
#: What the fixture comes to: six activity records, four of them storable, one of the four with a
#: fee, one row Venmo did not complete, and one row whose date is not the file's own form.
THE_ROWS_IN_THE_FILE = 6
THE_ROWS_TO_STORE = 4
THE_NOT_COMPLETED = 1
#: The line each row of the fixture was read from. The first row's note wraps onto a second line, so
#: the line a record is reported at is the last one it occupies (`ACC-R47`).
THE_LINE_OF = {
    THE_PAYMENT_IN: 6,
    THE_PAYMENT_OUT: 7,
    THE_TRANSFER: 8,
    THE_PENDING: 9,
    THE_BAD_DATE: 10,
    THE_THOUSANDS: 11,
}

#: The sentences a report or a refusal shows, as the approved pages draw them.
THE_NO_COLUMNS = (
    "This file has no Status column and no Amount (total) column."
    " Download the statement again from Venmo with Download CSV. Spendle stored nothing."
)
THE_NO_HEADER = (
    "This file has no ID column, no Datetime column, no Type column, no Status column and"
    " no Amount (total) column."
    " Download the statement again from Venmo with Download CSV. Spendle stored nothing."
)
THE_DATE_REASON = "The Datetime value 10/14/2026 is not in the form 2026-10-14T18:30:00."
THE_EMPTY_DATE_REASON = "The Datetime column is empty, and a row needs one."
THE_NO_ID_REASON = "The row has no ID, and a row needs one."
THE_NO_DESCRIPTION_REASON = "The row has no note and no other party, and a row needs one."
THE_CURRENCY_REASON = (
    "A Venmo statement is in US dollars. This household uses CAD."
    " Spendle uses one currency. Spendle cannot import this file, and stored nothing."
)


def the_statement(name: str = "Statement_October_2026.CSV") -> StatementFile:
    """One fixture statement, read by the real reader (`VNM-R04`)."""
    from spendle.sync.adapters.statement_file import StatementFiles

    _, content = the_statement_file(name)
    return StatementFiles().read(content)


def the_mapped(name: str = "Statement_October_2026.CSV") -> MappedStatement:
    """One fixture statement, read and mapped (`VNM-R04` to `R10`)."""
    return map_the_statement(the_statement(name))


def the_one_row(
    *rows: dict[str, str],
    columns: Sequence[str] = THE_COLUMNS,
    beginning: str | None = THE_BEGINNING_BALANCE,
    ending: str | None = THE_ENDING_BALANCE,
) -> StatementRow | Rejection:
    """The one row of a statement written around it, which is what a rule is held against."""
    from spendle.sync.adapters.statement_file import StatementFiles

    content = a_statement_of(*rows, columns=columns, beginning=beginning, ending=ending)
    mapped = map_the_statement(StatementFiles().read(content))
    assert len(mapped.rows) == 1, "a one-row statement mapped to something else"
    return mapped.rows[0]


# --- the header, found rather than assumed (`VNM-R04`) -------------------------------------------


def test_VNM_R04_the_header_is_found_whatever_the_records_before_it_hold() -> None:
    """`VNM-R04`, `VNM-S05`: the file opens with records naming the account and the section.

    A reader that took the file's first record for the header would read `Account Statement -
    (@alex)` as a column name and refuse every statement Venmo writes, so the header is *found*: it
    is the record whose fields carry the column names, and the records before it are the words they
    are. The same rule finds a header that is the file's first record, which is what makes the
    finding a rule rather than a count of two — and it answers with the record's own fields, its
    unnamed first field among them, because the position a column is read at is the record's own.
    """
    from spendle.sync.adapters.statement_file import StatementFiles

    assert the_header_of(the_statement()) == ("", *THE_COLUMNS)

    without_the_preamble = StatementFiles().read(a_statement_of(a_row(), before=False))
    assert the_header_of(without_the_preamble) == ("", *THE_COLUMNS)


def test_VNM_R04_the_preamble_names_the_account_the_section_and_no_column() -> None:
    """`VNM-R04`: the two records before the header, and the header's own unnamed first field.

    The fixture is the shape the research read from a real statement (`docs/research/venmo.md`
    section 3): the title with the account's own username, the section's own word, and then the
    header, whose first field has no name — so the 21 named columns begin at the second field, and a
    reader that took the first field for a name would be one column out on every record.
    """
    file = the_statement()
    title, section, header = file.records[0], file.records[1], file.records[2]

    assert title.values[0].startswith("Account Statement - (@")
    assert title.values[1:] == ("",) * len(THE_COLUMNS)
    assert section.values[0] == "Account Activity"
    assert header.values[0] == "", "the header's first field has no name"
    assert header.values[1:] == THE_COLUMNS


# --- the columns, read by their names (`VNM-R05`) ------------------------------------------------


def test_VNM_R05_the_columns_are_read_by_their_names_whatever_their_order() -> None:
    """`VNM-R05`: a statement whose columns stand in another order reads the same way.

    The position of a field moves when Venmo changes its download, so a reader that went by position
    would read an amount as a status on one statement and as a date on another. `another-order.CSV`
    is a statement with its columns in a different order and one of Venmo's own columns that nothing
    here reads.
    """
    mapped = the_mapped("another-order.CSV")
    row = mapped.rows_to_store[0]

    assert row.source_id == "3412345678901234567"
    assert row.posted_date == date(2026, 10, 11)
    assert row.amount == Money(-4800)
    assert row.payee == "Corner Bookshop"
    assert row.description == "Corner Bookshop"
    assert mapped.beginning_balance == Money(21240)
    assert mapped.ending_balance == Money(16440)


@pytest.mark.parametrize(
    ("content", "missing", "sentence"),
    [
        ("missing-columns.CSV", ("Status", "Amount (total)"), THE_NO_COLUMNS),
        (
            a_statement_of(a_row(), columns=("ID", "Datetime", "Type", "Note")),
            ("Status", "Amount (total)"),
            THE_NO_COLUMNS,
        ),
        (
            b"Account Statement - (@alex) ,,,,,,,,,,,,,,,,,,,,,\n"
            b"Account Activity,,,,,,,,,,,,,,,,,,,,,\n",
            ("ID", "Datetime", "Type", "Status", "Amount (total)"),
            THE_NO_HEADER,
        ),
    ],
)
def test_VNM_R05_a_file_without_a_column_is_refused_whole_naming_each_one(
    content: str | bytes, missing: tuple[str, ...], sentence: str
) -> None:
    """`VNM-R05`, `VNM-S06`: every column that is missing is named, and nothing is stored.

    A statement is refused *whole* rather than record by record, because a column the file has not
    got is a fact about the download: no record of it could be read the way a record of a file with
    the column is read, and a member fixes it by downloading the statement again. A file with no
    header at all is the same refusal with every required column named, because a header that was
    never found names nothing.
    """
    from spendle.sync.adapters.statement_file import StatementFiles

    if isinstance(content, str):
        _, content = the_statement_file(content)

    with pytest.raises(StatementFileHasNoColumns) as refused:
        map_the_statement(StatementFiles().read(content))

    assert refused.value.missing == missing
    assert refused.value.message == sentence
    assert refused.value.details()["missing_columns"] == list(missing)


def test_VNM_R05_the_columns_found_are_the_files_own_in_its_own_order() -> None:
    """The approved page names the columns it found (`docs/mocks/phase-24-venmo/`).

    The page shows *Spendle found all the columns that it needs* over the file's own names, so what
    a screen draws is the header the statement carries rather than a second list of the columns this
    application reads. The five required columns and the seven the reader reads when they are there
    are what is named; Venmo's other nine columns are read past.
    """
    assert the_columns_found(the_statement()) == (
        "ID",
        "Datetime",
        "Type",
        "Status",
        "Note",
        "From",
        "To",
        "Amount (total)",
        "Amount (fee)",
        "Funding Source",
        "Beginning Balance",
        "Ending Balance",
    )


def test_VNM_R05_a_record_with_no_id_and_no_datetime_is_not_a_statement_row() -> None:
    """`VNM-R05`, `VNM-R10`: the two balance records are not activity, and a record with one field
    is.

    The month's beginning and ending balance stand around the activity in records that name no id,
    no date and no type, so they are not rows and are counted as nothing at all — the ending one is
    the month's closing balance, which is `VNM-R10`'s. A record that carries one of the two fields
    *is* a row, and one that carries an id and no date is a row Spendle cannot store: it is counted
    and reported rather than passed over in silence.
    """
    mapped = the_mapped()

    assert len(mapped.rows) == THE_ROWS_IN_THE_FILE, "a balance record was read as a row"
    assert all(one.source_id in THE_LINE_OF for one in mapped.rows if isinstance(one, StatementRow))

    without_a_date = the_one_row({"ID": THE_PAYMENT_OUT, "Type": "Payment", "Status": "Complete"})
    assert isinstance(without_a_date, Rejection)
    assert without_a_date.reason == THE_EMPTY_DATE_REASON

    without_an_id = the_one_row({"Datetime": "2026-10-24T09:12:40", "Type": "Payment"})
    assert isinstance(without_an_id, Rejection)
    assert without_an_id.reason == THE_NO_ID_REASON


# --- a row is stored only when Venmo completed it (`VNM-R06`) ------------------------------------


@pytest.mark.parametrize(
    ("status", "stored"),
    [
        ("Complete", True),
        ("Pending", False),
        ("Failed", False),
        ("Reversed", False),
        ("Something else", False),
        ("", False),
    ],
)
def test_VNM_R06_only_a_complete_row_is_stored(status: str, stored: bool) -> None:
    """`VNM-R06`, `VNM-S07`: `Complete` is the one word that means the row happened.

    A row Venmo did not complete is not a row Spendle refused — nothing has happened yet — so it is
    counted in the report as **not complete** rather than among the rejected rows, and nothing of it
    is stored. `Reversed` is deliberately not stored: unlike PayPal, whose own file sends a reversal
    as a row of its own, `015` names `Complete` and no second word, so a status this reader does not
    know is a row it does not store.
    """
    row = the_one_row(a_row(status=status))

    assert isinstance(row, StatementRow)
    assert row.is_completed is stored
    assert row.status == status


# --- what a row of a statement becomes (`VNM-R07`) -----------------------------------------------


def test_VNM_R07_the_source_id_the_date_the_amount_and_the_two_names() -> None:
    """`VNM-R07`, `VNM-S08`: the row's id is its `ID`, its date its `Datetime`, its money `Amount
    (total)`.

    Money out puts the holder in `From` and the other party in `To`, so the payee is the party the
    sign does not put the holder on — `To` for money out and `From` for money in — and the
    description is the note's first line where there is one and that party's name where there is
    not.
    """
    mapped = the_mapped()
    paid = mapped.rows_to_store[1]

    assert paid.source_id == THE_PAYMENT_OUT
    assert paid.line == THE_LINE_OF[THE_PAYMENT_OUT]
    assert paid.posted_date == date(2026, 10, 24)
    assert paid.amount == Money(-3250)
    assert paid.payee == "Corner Bookshop"
    assert paid.description == "Corner Bookshop", "a row with no note is called by its party"


def test_VNM_R07_the_sign_says_which_party_the_holder_is() -> None:
    """`VNM-R07`: money in has no sign and money out a leading `-`, and the payee follows the sign.

    The statement names the account in its title, so the reader needs no list of the household's own
    names to know which side of the row the holder is on: a value with a leading `-` is money out
    with the other party in `To`, and a value with no sign is money in with them in `From`. The
    reader never guesses a sign, and the row keeps the sign the file wrote.
    """
    mapped = the_mapped()
    arrived = mapped.rows_to_store[0]
    left = mapped.rows_to_store[1]

    assert arrived.amount == Money(1800), "a value with no sign is money in"
    assert arrived.payee == "Jordan Lee", "money in names the payer in From"
    assert left.amount == Money(-3250)
    assert left.payee == "Corner Bookshop", "money out names the payee in To"


def test_VNM_R07_a_note_of_two_lines_is_read_to_its_first_line() -> None:
    """`VNM-R07`, `VNM-S09`: a note that wraps is one description, and its first line is it.

    A member's own note may hold several lines, and the file quotes it as one field. The row's
    description is the note's first line, which is what a list of transactions shows; a row whose
    note is empty is called by the other party's name, which is the same rule's second half.
    """
    wrapped = the_one_row(a_row(note="Pizza night\nSplit with Jordan"))
    empty = the_one_row(a_row(note=""))

    assert isinstance(wrapped, StatementRow)
    assert wrapped.description == "Pizza night"
    assert isinstance(empty, StatementRow)
    assert empty.description == "Jordan Lee"


def test_VNM_R07_a_date_is_read_as_the_files_own_day() -> None:
    """`VNM-R07`, `VNM-S08`: the value is a local wall clock, and its own day is the row's date.

    `2025-09-12T23:10:08` is the form a real statement wrote (`docs/research/venmo.md` section 3),
    and it is a *local* value with no zone: 12 September is the day the file states, and moving it
    by a zone the file does not name would make the row disagree with the statement a member is
    reconciling against — the same reading `ACC-R49` gives an OFX stamp. Which zone the file writes
    its values in is research item 8, settled by a check against a real statement rather than
    guessed at here.
    """
    row = the_one_row(a_row(stamp="2025-09-12T23:10:08"))

    assert isinstance(row, StatementRow)
    assert row.posted_date == date(2025, 9, 12)


def test_VNM_R07_a_date_that_is_not_the_files_own_form_rejects_its_row() -> None:
    """`VNM-R07`, `VNM-S08`: a date in another form is never guessed at.

    The fixture's own bad row is `10/14/2026`, and the sentence is the one the approved report draws
    (`docs/mocks/phase-24-venmo/states.html`, line 151). A value that states a zone is refused the
    same way: the form the rule names has none, and reading an offset the file states would move the
    day in one direction or the other with nothing saying it should. The rest of the file still
    maps, because a row's problem is its own row's.
    """
    mapped = the_mapped()
    rejected = mapped.rejected[0]

    assert rejected.line == THE_LINE_OF[THE_BAD_DATE]
    assert rejected.reason == THE_DATE_REASON
    assert len(mapped.rows_to_store) == THE_ROWS_TO_STORE, "a rejected row stopped the file"

    with_a_zone = the_one_row(a_row(stamp="2026-10-14T18:30:00-04:00"))
    assert isinstance(with_a_zone, Rejection)
    assert with_a_zone.reason == (
        "The Datetime value 2026-10-14T18:30:00-04:00 is not in the form 2026-10-14T18:30:00."
    )


@pytest.mark.parametrize(
    ("written", "minor_units"),
    [
        ("- $48.00", -4800),
        ("-$48.00", -4800),
        ("$18.00", 1800),
        ("+ $18.00", 1800),
        ("1,234.50", 123450),
        ("- $1,234.50", -123450),
    ],
)
def test_VNM_R07_an_amount_is_read_as_the_file_writes_it(written: str, minor_units: int) -> None:
    """`VNM-R07`, `VNM-S08`: money is a sign, a space and a symbol, parsed once (`SPD-R02`).

    One rule reads a statement's amount and a synced row's (`ACC-R42`), so a comma is a thousands
    separator and a point is the decimal mark. The file's own money out is written `- $48.00` and a
    credit carries no sign at all; whether a real credit ever carries a `+` is research item 7, and
    the reader reads either form as money in rather than refusing a row over a mark that changes
    nothing.
    """
    row = the_one_row(a_row(total=written))

    assert isinstance(row, StatementRow)
    assert row.amount == Money(minor_units)


def test_VNM_R07_a_total_that_is_not_an_amount_rejects_its_row() -> None:
    """`VNM-R07`: the value is read and quoted back if it is not an amount, and a blank one is not.

    The reason names the column the value came from, which is what the approved report's own column
    shows, and a row with no amount at all is the same refusal said the other way: nothing is
    guessed at, and the rest of the file still imports.
    """
    not_a_number = the_one_row(a_row(total="12.3.4"))
    nothing = the_one_row(a_row(total=""))

    assert isinstance(not_a_number, Rejection)
    assert not_a_number.reason == "The Amount (total) value 12.3.4 is not a number."
    assert isinstance(nothing, Rejection)
    assert nothing.reason == "The Amount (total) column is empty, and a row needs one."


def test_VNM_R07_a_total_of_nothing_is_not_a_transaction() -> None:
    """`VNM-R07`, `ACC-R26`: an amount that comes to nothing is refused for its own row.

    The rule is about transactions rather than about how one was entered, so it reads a statement's
    row exactly as it reads a synced one.
    """
    row = the_one_row(a_row(total="0"))

    assert isinstance(row, Rejection)
    assert row.reason == "The Amount (total) value 0 is not a transaction."


def test_VNM_R07_a_row_with_no_id_or_nothing_to_be_called_is_rejected() -> None:
    """`VNM-R07`: a row's own text can stop it, and the reason says which part of it did.

    The source id is the file's `ID` and nothing else can identify the row, and a row with no note
    and neither party named has nothing to be called — which the schema refuses for every row
    (`description_is_not_blank`), so the reader refuses it with a reason rather than letting
    PostgreSQL answer an import with a 500.
    """
    no_id = the_one_row(a_row(id=""))
    nothing_to_be_called = the_one_row(a_row(note="", from_="", to=""))

    assert isinstance(no_id, Rejection)
    assert no_id.reason == THE_NO_ID_REASON
    assert isinstance(nothing_to_be_called, Rejection)
    assert nothing_to_be_called.reason == THE_NO_DESCRIPTION_REASON


# --- the fee is a column of the row (`VNM-R08`) --------------------------------------------------


def test_VNM_R08_a_non_zero_fee_is_read_and_a_blank_one_is_no_fee() -> None:
    """`VNM-R08`, `VNM-S10`: a row's own `Amount (fee)` is the fee, and a blank column is none.

    Venmo states a fee in a column of the row rather than as a row of its own, and leaves the column
    empty on a row that carries none — so a blank is a fact about the row and not a fault, and a fee
    of nothing makes no second row. What the fee row *is* — its source id with `:fee`, the same date
    and the words *Venmo fee* — is the rule the act that stores it applies (`VNM-R08` with
    `PPL-R14`).
    """
    with_a_fee = the_one_row(a_row(total="- $100.00", fee="$1.75"))
    without_one = the_one_row(a_row(total="- $32.50"))

    assert isinstance(with_a_fee, StatementRow)
    assert with_a_fee.fee == Money(175)
    assert with_a_fee.amount == Money(-10000), "the row's amount is the total, fee and all"
    assert isinstance(without_one, StatementRow)
    assert without_one.fee == Money(0)


def test_VNM_R08_a_fee_that_is_not_an_amount_rejects_its_row() -> None:
    """`VNM-R08`: a fee that cannot be read stops the row it belongs to.

    A fee is half of a pair of rows (`PPL-R14`), so a fee that is not an amount would be a row with
    a guessed figure beside it: the row is refused with the column named rather than stored with
    half of itself.
    """
    row = the_one_row(a_row(total="- $100.00", fee="1.2.3"))

    assert isinstance(row, Rejection)
    assert row.reason == "The Amount (fee) value 1.2.3 is not a number."


# --- a statement is in US dollars (`VNM-R09`) ----------------------------------------------------


def test_VNM_R09_a_statement_is_in_us_dollars() -> None:
    """`VNM-R09`, `VNM-S11`, `SPD-R07`: the file carries no currency, and the household keeps one.

    Venmo writes a statement in US dollars and nothing else, and its file has no currency column at
    all, so there is nothing in the file to compare with the household's money: a household whose
    money is in another currency is refused the import with its own currency named, rather than
    having every amount of the statement read as dollars it is not. The words are the approved
    page's (`docs/mocks/phase-24-venmo/states.html`).
    """
    assert check_the_households_currency("USD") == "USD"
    assert check_the_households_currency("usd") == "USD"

    with pytest.raises(StatementIsNotInTheHouseholdsCurrency) as refused:
        check_the_households_currency("CAD")

    assert refused.value.message == THE_CURRENCY_REASON
    assert refused.value.household_currency == "CAD"


# --- the two balance records, and the month's closing balance (`VNM-R10`) -------------------------


def test_VNM_R10_the_two_balances_are_read_and_are_not_rows() -> None:
    """`VNM-R10`, `VNM-S12`: the month's opening and closing balances are read, and neither is a
    transaction.

    The file states both around the activity, and the approved page draws them as *Balance on 1 Oct
    2026* and *Balance on 31 Oct 2026* with what Spendle keeps after the import
    (`docs/mocks/phase-24-venmo/import-statement.html`). What is stored of the two is the **ending**
    balance, as the mapped account's snapshot (`SYN-R24`); nothing of either is a row.
    """
    mapped = the_mapped()

    assert mapped.beginning_balance == Money(21240)
    assert mapped.ending_balance == Money(8615)
    assert THE_BEGINNING_BALANCE == "$212.40"
    assert THE_ENDING_BALANCE == "$86.15"


def test_VNM_R10_a_file_with_no_ending_balance_still_maps_its_rows() -> None:
    """`VNM-R10`, `VNM-S12`: a statement whose closing balance cannot be read still imports.

    A balance is not a row, so nothing of the month's activity depends on it: the rows map, and the
    ending balance is nothing rather than a refusal — which is what the report's own sentence says
    when it tells a member that Spendle kept no balance (`docs/mocks/phase-24-venmo/states.html`).
    """
    mapped = the_mapped("no-balance.CSV")

    assert mapped.ending_balance is None
    assert mapped.beginning_balance == Money(21240)
    assert len(mapped.rows_to_store) == 1

    without_one = the_one_row(a_row(), ending=None)
    assert isinstance(without_one, StatementRow), "a file with no ending balance still maps"


# --- the counts, and the reading of a member's bytes (`VNM-R04`, `VNM-R05`) -----------------------


def test_the_counts_of_a_file_are_of_its_own_rows() -> None:
    """`VNM-R06`, `ACC-R41`: the rows to store, the ones not completed, the refusals.

    The three are read from the file's own rows, so a preview's counts and the report's cannot
    disagree about what a statement holds: the fixture's six activity records are four rows to
    store, one row Venmo did not complete, and one row refused for its date.
    """
    mapped = the_mapped()

    assert mapped.rows_in_the_file == THE_ROWS_IN_THE_FILE
    assert [row.line for row in mapped.rows_to_store] == [
        THE_LINE_OF[THE_PAYMENT_IN],
        THE_LINE_OF[THE_PAYMENT_OUT],
        THE_LINE_OF[THE_TRANSFER],
        THE_LINE_OF[THE_THOUSANDS],
    ]
    assert [row.source_id for row in mapped.rows_to_store][-1] == THE_THOUSANDS
    assert mapped.rows_to_store[-1].amount == Money(-123450)
    assert [row.line for row in mapped.rejected] == [THE_LINE_OF[THE_BAD_DATE]]
    assert mapped.not_completed == THE_NOT_COMPLETED
    assert mapped.rows_to_store[2].fee == Money(175), "the transfer carries the month's one fee"


def test_the_reader_reads_a_statement_to_its_end() -> None:
    """`VNM-R04`, `ACC-R45`: a member's bytes become every record, each with the line it came from.

    The reader is the adapter's (`PLAN.md` §3 puts a file reader there), and what crosses back is
    the domain's own shape. The header is *not* the first record here — finding it is the domain's
    rule to apply — so the reader hands over every record with the line it was read from, and the
    line a record is reported at is the last line it occupies: the fixture's first activity row
    holds a note of two lines, and its record is the one that ends on line 6.
    """
    from spendle.sync.adapters.statement_file import StatementFiles

    file = the_statement()

    assert len(file.records) == 11, "the fixture holds eleven records over twelve lines"
    assert [record.line for record in file.records] == [1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12]
    assert file.records[4].values[5] == "Pizza night\nSplit with Jordan", "the note is one field"
    assert file.records[-1].values[0] == "", "the closing balance record names nothing"

    read_again = StatementFiles().read(a_statement_of(a_row(), a_row()))
    assert [record.line for record in read_again.records] == [1, 2, 3, 4, 5, 6, 7]


def test_the_reader_refuses_a_file_that_is_not_text() -> None:
    """`ACC-R45`: a file that is not text at all has no record in it to read.

    A member really can hand Spendle bytes that are not a CSV — a ZIP, a photograph of a statement —
    and they are refused whole rather than decoded as though they were text, in words that say what
    to download instead.
    """
    from spendle.sync.adapters.statement_file import StatementFiles
    from spendle.sync.domain.errors import StatementFileIsNotText

    with pytest.raises(StatementFileIsNotText) as refused:
        StatementFiles().read(b"PK\x03\x04\x14\x00\x00\x00\x08\x00\x80")

    assert refused.value.message == (
        "This file is not text. Download the statement again from Venmo with Download CSV."
    )


def test_the_reader_refuses_a_statement_it_cannot_read_to_its_end() -> None:
    """`ACC-R45`: an unclosed quoted field stops the reading, and nothing of the file is stored.

    A note the file never closes swallows every record after it, so the reading stops where the
    quoting does rather than answering with a row built from the rest of the file — which is what
    makes "nothing from it was stored" true rather than lucky.
    """
    from spendle.sync.adapters.statement_file import StatementFiles
    from spendle.sync.domain.errors import StatementFileCannotBeRead

    with pytest.raises(StatementFileCannotBeRead) as refused:
        StatementFiles().read(
            b',ID,Datetime,Type,Status,Amount (total)\n,1,2026-10-28T18:04:11,"a note\nthat never\n'
        )

    assert "line 3" in refused.value.message
    assert "Spendle stored nothing." in refused.value.message


# --- the fixture, and the two sentences a skip is shown with --------------------------------------


def test_a_fixture_states_its_columns_in_the_real_statements_own_order() -> None:
    """`VNM-R05`: the fixture's header is the real statement's own 21 names, in the file's order.

    The research read them from a real statement (`docs/research/venmo.md` section 3), so the names
    and their order are the file's rather than this application's: a fixture that spelled a column
    differently would test a file Venmo does not write.
    """
    header: Sequence[str] = the_header_of(the_statement())

    assert header == ("", *THE_COLUMNS)
    assert header[1] == "ID"
    assert header[8] == "Amount (total)"
    assert header[-1] == "Disclaimer"


# --- the month, and the balance an import leaves (`VNM-R10`) ------------------------------------


def the_mapped_of(
    *rows: dict[str, str],
    beginning: str | None = THE_BEGINNING_BALANCE,
    ending: str | None = THE_ENDING_BALANCE,
) -> MappedStatement:
    """A statement written around these rows, read by the reader and mapped (`VNM-R04` to `R10`)."""
    from spendle.sync.adapters.statement_file import StatementFiles

    content = a_statement_of(*rows, beginning=beginning, ending=ending)
    return map_the_statement(StatementFiles().read(content))


def test_VNM_R10_the_month_of_a_statement_is_the_month_its_rows_state() -> None:
    """`VNM-R10`: the calendar month a statement covers, read from the newest date its rows state.

    A statement states no date beside its balances — the two balance records name no id, no date and
    no type — so the month a statement is *of* is the month its own activity falls in, and the day
    its closing balance is dated by is that month's last day. The fixture's newest row is 28
    October, so the statement is October's and its closing balance belongs to the 31st, which is
    what the approved page draws as *Balance on 31 Oct 2026* (`docs/mocks/phase-24-venmo/`).
    """
    month = the_month_of(the_mapped())

    assert month is not None
    assert month.first_day == date(2026, 10, 1)
    assert month.last_day == date(2026, 10, 31)


def test_VNM_R10_the_month_is_read_from_the_newest_date_the_file_states() -> None:
    """`VNM-R10`: a pending row states a date, and a row refused for one states none.

    The month is the file's own fact rather than a fact about the rows Spendle will store: a
    statement whose newest row is pending is still that month's. A file whose only dated record is
    the one refused for its date states no month at all, and a February statement is dated by
    February's own last day — the calendar's, leap year and all.
    """
    november = the_month_of(the_mapped_of(a_row(stamp="2026-11-03T09:00:00")))
    february = the_month_of(the_mapped_of(a_row(stamp="2028-02-14T09:00:00")))
    refused_for_its_date = the_month_of(the_mapped_of(a_row(stamp="10/14/2026")))

    assert november is not None
    assert november.last_day == date(2026, 11, 30)
    assert february is not None
    assert february.last_day == date(2028, 2, 29)
    assert refused_for_its_date is None, "a row whose date cannot be read states no month"


def test_VNM_R10_the_closing_balance_is_the_snapshot_the_month_dates() -> None:
    """`VNM-R10`, `SYN-R39`, `VNM-S12`: the ending balance, as the balance an import stores.

    The balance the snapshot carries is the file's own closing one and the day it is dated by is the
    month's last day, because the file states no date beside it: the account's balance history is
    then a month at a time, and a second import of the same month writes the same day again rather
    than a second snapshot beside it (`ACC-R14`).
    """
    closing = the_closing_balance_of(the_mapped())

    assert closing is not None
    assert closing.amount == Money(8615)
    assert closing.balance_date == date(2026, 10, 31)


def test_VNM_R10_a_file_with_no_readable_closing_balance_leaves_no_snapshot() -> None:
    """`VNM-R10`, `VNM-S12`: the three files that store no snapshot, and none of them is a refusal.

    A file that states no closing balance, and a file whose closing balance is not an amount: the
    rows import, no snapshot is written, and the report says so. A file that states a closing
    balance but no dated row has no month to date a snapshot by, so it is the third: Spendle
    invents no day for a balance rather than filing it under one (`SYN-R39`).
    """
    assert the_closing_balance_of(the_mapped_of(a_row(), ending=None)) is None
    assert the_closing_balance_of(the_mapped_of(a_row(), ending="not an amount")) is None
    assert the_closing_balance_of(the_mapped_of(a_row(stamp="10/14/2026"))) is None


def test_the_sentences_of_a_skip_are_the_approved_pages_own() -> None:
    """`VNM-R06`, `VNM-R11`: the words the preview's own column shows for a row it will not store.

    Both are the approved page's (`docs/mocks/phase-24-venmo/import-statement.html`): a row Venmo
    did not complete, and a row Spendle already holds. They are here rather than in a screen because
    the count and the sentence beside it are one fact, and a screen that wrote its own would be a
    second copy of it. The word is *transaction* for what an account holds and *row* only for a line
    of the file, which is the vocabulary the mocks were rewritten to.
    """
    assert NOT_COMPLETED == "Skip. Venmo did not complete it."
    assert ALREADY_IN_SPENDLE == "Skip. Spendle has this transaction."
