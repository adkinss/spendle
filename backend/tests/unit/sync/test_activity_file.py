"""The PayPal activity file as a reader's rules: `PPL-R21` to `R23` (slice 23.6).

No route, no socket and no database: a file is a header and rows, and what a test holds is the row
each line of it becomes — or the reason it becomes none. The reader that turns a member's bytes into
these records, and the rows a stored file leaves, are
`tests/integration/sync/test_paypal_import.py`'s, because a file has to be uploaded to exist.

**What is here is the file's own vocabulary, which is not the API's.** The columns are read by their
names rather than by their positions (`PPL-R21`), a date is written `MM/DD/YYYY` rather than
arriving as an instant (`PPL-R22`), an amount is written with a comma and a point, and a status is a
word (*Completed*) rather than a code (`S`). The rules that follow the reading — the source id, the
payee and description, the fee, the funding flag and the currency — are `PPL-R23`'s, and they are
the same rules a sync applies; the integration tests read them as stored rows.

**The sentences a report shows are the approved page's** (`docs/mocks/phase-23-paypal/states.html`),
written out here rather than read from the module under test, so a sentence that drifts fails rather
than agreeing with itself.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

import pytest

from spendle.shared.domain.money import Money
from spendle.sync.domain.activity import (
    ALREADY_IN_SPENDLE,
    NOT_COMPLETED,
    ActivityFile,
    ActivityRow,
    FileRow,
    Rejection,
    check_file_size,
    check_row_count,
    map_rows,
    the_columns_found,
)
from spendle.sync.domain.errors import (
    ActivityFileHasNoColumns,
    ActivityFileIsTooLarge,
    TooManyActivityRows,
)

#: `PPL-R21`: the eight columns a file must hold, in the order PayPal writes them.
THE_HEADER: tuple[str, ...] = (
    "Date",
    "Name",
    "Type",
    "Status",
    "Currency",
    "Gross",
    "Fee",
    "Transaction ID",
)
#: `PPL-R21`: the two a file may hold as well, which are read when they are there.
THE_HEADER_AND_THE_OPTIONAL_TWO: tuple[str, ...] = (
    *THE_HEADER,
    "Subject",
    "Transaction Event Code",
)
#: The sentences a report or a preview shows about a row, as the approved page draws them.
THE_DATE_REASON = "The date 2026-11-05 is not in the form MM/DD/YYYY."
THE_GROSS_REASON = "The Gross value 12.3.4 is not a number."
THE_CURRENCY_REASON = "The row is in EUR. Spendle keeps one currency, USD."
THE_NO_ID_REASON = "The row has no Transaction ID, and a row needs one."
THE_NO_DESCRIPTION_REASON = "The row has no name, no subject and no type, and a row needs one."
THE_NO_TRANSACTION_REASON = "The Gross value 0.00 is not a transaction."


def a_file(*rows: Sequence[str], header: Sequence[str] = THE_HEADER) -> ActivityFile:
    """A file of these rows, numbered from two the way a reader numbers them (`ACC-R47`)."""
    return ActivityFile(
        header=tuple(header),
        rows=tuple(
            ActivityRow(line=line, values=tuple(values)) for line, values in enumerate(rows, 2)
        ),
    )


def a_row(*values: str, header: Sequence[str] = THE_HEADER) -> FileRow | Rejection:
    """The one row of a one-row file, mapped, which is what a test is about."""
    return map_rows(a_file(values, header=header)).rows[0]


def a_row_of(
    *,
    date: str = "11/05/2026",
    name: str = "Corner Bookshop",
    type: str = "Express Checkout payment",
    status: str = "Completed",
    currency: str = "USD",
    gross: str = "-42.00",
    fee: str = "0.00",
    source_id: str = "TX-1",
    subject: str | None = None,
    event_code: str | None = None,
) -> FileRow | Rejection:
    """One row of a file, written in the header's own order, with the fields a test changes.

    `subject` and `event_code` are nothing unless a test names one, and naming either of them builds
    a file of ten columns rather than eight (`PPL-R21`): the two are the columns a download may or
    may not carry, and which of the two files this is decides what a row reads.
    """
    values = [date, name, type, status, currency, gross, fee, source_id]
    header: Sequence[str] = THE_HEADER
    if subject is not None or event_code is not None:
        header = THE_HEADER_AND_THE_OPTIONAL_TWO
        values += [subject or "", event_code or ""]
    return a_row(*values, header=header)


# --- the columns, read by their names (`PPL-R21`) -------------------------------------------------


def test_PPL_R21_the_columns_are_read_by_their_names_whatever_their_order() -> None:
    """`PPL-R21`: no column mapping is asked for, and a file's own order does not matter.

    The position of a field moves when the holder leaves one out of the download, so a reader that
    went by position would read a date as a name on one account and as an amount on another. Every
    column is found by its own name here, a column the application does not read is passed over, and
    the same row reads the same way whatever the header's order is.
    """
    header = (
        "Transaction ID",
        "Balance",
        "Gross",
        "Fee",
        "Currency",
        "Status",
        "Type",
        "Name",
        "Date",
    )
    row = a_row(
        "TX-1",
        "1234.56",
        "1,234.50",
        "-3.20",
        "USD",
        "Completed",
        "Express Checkout payment",
        "Corner Bookshop",
        "11/05/2026",
        header=header,
    )

    assert isinstance(row, FileRow)
    assert row.source_id == "TX-1"
    assert row.posted_date == date(2026, 11, 5)
    assert row.amount == Money(123_450)
    assert row.fee == Money(-320)
    assert row.payee == "Corner Bookshop"
    assert row.description == "Corner Bookshop"


@pytest.mark.parametrize(
    ("without", "missing", "sentence"),
    [
        (
            ("Gross", "Transaction ID"),
            ("Gross", "Transaction ID"),
            "This file has no Gross column and no Transaction ID column.",
        ),
        (("Fee",), ("Fee",), "This file has no Fee column."),
        (
            ("Date", "Name", "Status"),
            ("Date", "Name", "Status"),
            "This file has no Date column, no Name column and no Status column.",
        ),
    ],
)
def test_PPL_R21_a_file_without_a_column_is_refused_whole_naming_each_one(
    without: tuple[str, ...], missing: tuple[str, ...], sentence: str
) -> None:
    """`PPL-R21`, `PPL-S23`: every column that is missing is named, and nothing is stored.

    A file is refused *whole* rather than row by row: a column the file has not got is a fact about
    the download rather than about a row, so the answer names each one and the sentence says what to
    do about it — download the file again from PayPal in the CSV format.
    """
    header = tuple(column for column in THE_HEADER if column not in without)

    with pytest.raises(ActivityFileHasNoColumns) as refused:
        map_rows(a_file(("11/05/2026",), header=header))

    assert refused.value.missing == missing
    assert sentence in refused.value.message
    assert "Spendle stored nothing." in refused.value.message


def test_PPL_R21_subject_and_the_event_code_are_read_when_the_file_has_them() -> None:
    """`PPL-R21`: the two optional columns are read when the file has them, and nothing otherwise.

    `Transaction Event Code` is the T-code the funding flag is read from (`PPL-R15`), and a file
    downloaded without it is still a file: the row is read, and nothing is left out of the figures
    because nothing says what kind of movement it was.
    """
    with_them = a_row_of(
        name="Visa ••4412", type="General credit card deposit", gross="42.00", event_code="T0700"
    )
    without_them = a_row_of(name="Visa ••4412", type="General credit card deposit", gross="42.00")

    assert isinstance(with_them, FileRow)
    assert with_them.event_code == "T0700"
    assert with_them.left_out_of_reports is True, "a card funding credit is not income"
    assert isinstance(without_them, FileRow)
    assert without_them.event_code is None
    assert without_them.left_out_of_reports is False


def test_PPL_R21_the_columns_found_are_the_files_own_in_its_own_order() -> None:
    """The approved page names the columns it found (`docs/mocks/phase-23-paypal/import-file.html`).

    The page shows *Spendle found all the columns that it needs* over the header's own names, so the
    fact a screen draws is the file's own header rather than a second list of the columns the
    application reads.
    """
    found = the_columns_found(a_file(("11/05/2026",), header=THE_HEADER_AND_THE_OPTIONAL_TWO))

    assert found == THE_HEADER_AND_THE_OPTIONAL_TWO


# --- the date, the amounts and the status of a row (`PPL-R22`) -----------------------------------


def test_PPL_R22_a_date_is_read_as_month_first() -> None:
    """`PPL-R22`, `PPL-S24`: `11/05/2026` is 5 November, and it is the date the row is stored on.

    The file writes the localized completion date, so there is nothing to convert: the date a row is
    stored on is the date the file wrote. `MM/DD/YYYY` says which number is which, so no order is
    asked for and no second reading of an ambiguous date is possible.
    """
    row = a_row_of(date="11/05/2026")

    assert isinstance(row, FileRow)
    assert row.posted_date == date(2026, 11, 5)


def test_PPL_R22_a_date_that_does_not_match_rejects_its_row_with_a_reason() -> None:
    """`PPL-R22`, `PPL-S24`: a date that is not in the file's form is never guessed at.

    The reason names the value and the form it should have been written in, which is what the
    report's own column shows (`docs/mocks/phase-23-paypal/states.html`, line 14). The rest of the
    file still maps, because a row's problem is its own row's.
    """
    row = a_row_of(date="2026-11-05")

    assert isinstance(row, Rejection)
    assert row.reason == THE_DATE_REASON
    assert row.line == 2


def test_PPL_R22_a_gross_or_a_fee_that_is_not_a_number_rejects_its_row() -> None:
    """`PPL-R22`, `PPL-S24`: the value is read with a comma and a point, and quoted back if it is
    not.

    `12.3.4` is not an amount however it is read, so the row is refused rather than stored with a
    guessed figure — and the fee is read the same way, because a fee row that cannot be read would
    be half of a pair (`PPL-R14`).
    """
    gross = a_row_of(gross="12.3.4")
    fee = a_row_of(fee="1.2.3")

    assert isinstance(gross, Rejection)
    assert gross.reason == THE_GROSS_REASON
    assert isinstance(fee, Rejection)
    assert fee.reason == "The Fee value 1.2.3 is not a number."


def test_PPL_R22_an_amount_with_a_comma_is_read_as_thousands() -> None:
    """`PPL-R22`, `ACC-R42`, `PPL-S24`: `1,234.50` is 123450 minor units and `-3.20` is -320.

    One rule reads a file's amounts and a synced one's (`SPD-R02`), so a comma is a thousands
    separator and a point is the decimal mark — never the other way round.
    """
    row = a_row_of(
        name="Northfield Bank", type="Bank deposit to PayPal account", gross="1,234.50", fee="-3.20"
    )

    assert isinstance(row, FileRow)
    assert row.amount == Money(123_450)
    assert row.fee == Money(-320)


@pytest.mark.parametrize(
    ("status", "stored"),
    [
        ("Completed", True),
        ("Reversed", True),
        ("Pending", False),
        ("Denied", False),
        ("Something else", False),
    ],
)
def test_PPL_R22_only_completed_and_reversed_rows_are_stored(status: str, stored: bool) -> None:
    """`PPL-R22`, `PPL-S24`: a status PayPal has not completed is skipped, and it is not a refusal.

    A pending row is not a row Spendle refused — nothing has happened yet — so it is counted in the
    report as not completed rather than among the rejected rows, exactly as `PPL-R12` reads the same
    word for a sync. A reversal is stored, because PayPal sends the reversal as a row of its own.
    """
    row = a_row_of(name="Garden Supply Co", status=status, gross="-18.75")

    assert isinstance(row, FileRow)
    assert row.is_completed is stored
    assert row.status == status


def test_PPL_R22_the_counts_of_a_file_are_of_its_own_rows() -> None:
    """`PPL-R22`, `ACC-R41`: the rows that would be stored, the ones not completed, the refusals.

    The three are read from the file's own rows, so a preview's counts and the report's cannot
    disagree about what a file holds: one row of each kind, and the file holds four.
    """
    mapped = map_rows(
        a_file(
            ("11/05/2026", "Shop", "Payment", "Completed", "USD", "-42.00", "0.00", "TX-1"),
            ("11/05/2026", "Garden", "Payment", "Pending", "USD", "-18.75", "0.00", "TX-2"),
            ("2026-11-05", "Bank", "Deposit", "Completed", "USD", "250.00", "0.00", "TX-3"),
            ("11/04/2026", "Jordan", "Payment", "Reversed", "USD", "100.00", "-3.20", "TX-4"),
        )
    )

    assert mapped.rows_in_the_file == 4
    assert [row.line for row in mapped.rows_to_store] == [2, 5]
    assert [row.line for row in mapped.rejected] == [4]
    assert mapped.not_completed == 1
    third = mapped.rows[2]
    assert isinstance(third, Rejection)
    assert third.reason == THE_DATE_REASON


# --- what a row of a file becomes (`PPL-R23`) -----------------------------------------------------


def test_PPL_R23_the_source_id_is_the_transaction_id_and_the_names_are_read() -> None:
    """`PPL-R23`, `PPL-R13`: the row is identified by PayPal's own id of the event, and named.

    The *Transaction ID* in the file and `transaction_id` in the API are both PayPal's id of one
    event, which is what holds a row a file brought in and the same row a sync brings in as one row
    (`ACC-R25`). The description is the first of the three names that is not blank and the payee is
    the other party's name — the same rule, over the file's own `Name`, `Subject` and `Type`.
    """
    named = a_row_of(subject="Invoice 42", event_code="T0006")
    unnamed = a_row_of(name="")

    assert isinstance(named, FileRow)
    assert named.source_id == "TX-1"
    assert named.description == "Corner Bookshop"
    assert named.payee == "Corner Bookshop"
    assert isinstance(unnamed, FileRow)
    assert unnamed.description == "Express Checkout payment", "the type names a row with no name"
    assert unnamed.payee is None


def test_PPL_R23_a_row_with_no_transaction_id_is_rejected() -> None:
    """`PPL-R23`: the source id is the file's *Transaction ID*, and a row without one has no
    identity.

    Nothing else can identify it: the fingerprint rule (`ACC-R24`) names a row a source gave no id
    for, and PayPal gives every row of this file one, so a blank column is a row Spendle cannot keep
    apart from another — refused with the column named rather than stored under a guessed id.
    """
    row = a_row_of(source_id="")

    assert isinstance(row, Rejection)
    assert row.reason == THE_NO_ID_REASON


def test_PPL_R23_a_row_in_another_currency_is_rejected_with_its_currency_named() -> None:
    """`PPL-R23`, `PPL-R16`, `PPL-S24`: a row the household cannot keep is refused with its reason.

    A sync counts such a row and names the currency in the run's own sentence (`PPL-R16`); a file's
    report names the row's line and the currency, which is the approved page's own sentence
    (`docs/mocks/phase-23-paypal/states.html`, line 87). Either way the row is not stored, because
    amounts in two currencies would compare wrongly (`SPD-R07`).
    """
    row = a_row_of(currency="EUR")

    assert isinstance(row, Rejection)
    assert row.reason == THE_CURRENCY_REASON


def test_PPL_R23_a_row_with_nothing_to_be_called_is_rejected() -> None:
    """`PPL-R23`, `ACC-R43`: a row with no name, no subject and no type has no description.

    `description_is_not_blank` is a rule about every stored row, so a file's row with nothing to be
    called is refused with a reason rather than stored with an empty description — and the rest of
    the file still imports.
    """
    row = a_row_of(name="", type="")

    assert isinstance(row, Rejection)
    assert row.reason == THE_NO_DESCRIPTION_REASON


def test_PPL_R23_a_gross_of_nothing_is_not_a_transaction() -> None:
    """`PPL-R23`, `ACC-R26`: an amount that comes to nothing is refused for its own row.

    The rule is about transactions rather than about how one was entered, so it reads a file's row
    exactly as it reads a synced one.
    """
    row = a_row_of(gross="0.00")

    assert isinstance(row, Rejection)
    assert row.reason == THE_NO_TRANSACTION_REASON


def test_PPL_R23_the_fee_of_a_row_is_the_files_own_fee_column() -> None:
    """`PPL-R23`, `PPL-R14`: the fee comes from *Fee*, and a fee of nothing makes no second row.

    What the second row is — its source id, its amount and its description — is
    `sync.domain.paypal`'s own rule, applied by the act that stores the rows; what this holds is
    that a file's *Fee* column is what that rule reads, and that a fee of zero is no fee at all.
    """
    with_a_fee = a_row_of(fee="-3.20")
    without_one = a_row_of(fee="0.00")

    assert isinstance(with_a_fee, FileRow)
    assert with_a_fee.fee == Money(-320)
    assert isinstance(without_one, FileRow)
    assert without_one.fee == Money(0)


# --- the limits, and the reading of a member's bytes (`ACC-R44`, `PPL-R20`) -----------------------


def test_PPL_R20_the_limits_are_the_ones_the_accounts_import_holds() -> None:
    """`PPL-R20`, `ACC-R44`: a PayPal file is at most 5 MB and 20,000 rows, as every import is.

    The two numbers are the accounts area's rule, and the sync area declares them again because a
    domain module may not reach into another area (`PLAN.md` §3). This test is what keeps the two
    from drifting apart: they are one rule, so they are one number.
    """
    from spendle.accounts.domain.importing import MAXIMUM_FILE_BYTES as THE_ACCOUNTS_FILE_LIMIT
    from spendle.accounts.domain.importing import MAXIMUM_ROWS as THE_ACCOUNTS_ROW_LIMIT
    from spendle.sync.domain.activity import MAXIMUM_FILE_BYTES, MAXIMUM_ROWS

    assert MAXIMUM_FILE_BYTES == THE_ACCOUNTS_FILE_LIMIT
    assert MAXIMUM_ROWS == THE_ACCOUNTS_ROW_LIMIT


def test_PPL_R20_a_file_over_a_limit_is_refused_whole() -> None:
    """`PPL-R20`, `ACC-R44`: a file bigger than either limit is refused with the limit it broke.

    Nothing is read row by row: the size is a fact about the file and the row count a fact about
    what was read, and either one stops the import before a row of it is stored.
    """
    from spendle.sync.domain.activity import MAXIMUM_FILE_BYTES, MAXIMUM_ROWS

    assert check_file_size(MAXIMUM_FILE_BYTES) == MAXIMUM_FILE_BYTES
    assert check_row_count(MAXIMUM_ROWS) == MAXIMUM_ROWS
    with pytest.raises(ActivityFileIsTooLarge):
        check_file_size(MAXIMUM_FILE_BYTES + 1)
    with pytest.raises(TooManyActivityRows):
        check_row_count(MAXIMUM_ROWS + 1)


def test_the_reader_reads_a_files_header_and_rows() -> None:
    """`PPL-R21`, `ACC-R45`: a member's bytes become a header and rows, each with its own line.

    The reader is the adapter's (`PLAN.md` §3 puts a file reader there), and what crosses back is
    the domain's own shape. The line a row is reported at is the line it was read from, which is
    what a report names — and the header is the file's first record rather than a row.
    """
    from spendle.sync.adapters.activity_file import ActivityFiles

    content = (
        b"Date,Name,Type,Status,Currency,Gross,Fee,Transaction ID\n"
        b"11/05/2026,Corner Bookshop,Express Checkout payment,Completed,USD,-42.00,0.00,TX-1\n"
        b"11/04/2026,Jordan Lee,General payment,Completed,USD,100.00,-3.20,TX-2\n"
    )

    file = ActivityFiles().read(content)

    assert file.header == THE_HEADER
    assert [row.line for row in file.rows] == [2, 3]
    assert file.rows[0].values[7] == "TX-1"


def test_the_reader_refuses_a_file_that_is_not_text() -> None:
    """`ACC-R45`: a file that is not text at all has no row in it to read.

    PayPal's download is a ZIP of several files once a year holds more rows than one file may, so a
    member really can hand Spendle bytes that are not a CSV — refused whole, in words that say what
    to download instead. The bytes below begin with a ZIP's own header and end with one that no
    UTF-8 sequence holds, which is what a ZIP's compressed body is made of.
    """
    from spendle.sync.adapters.activity_file import ActivityFiles
    from spendle.sync.domain.errors import ActivityFileIsNotText

    with pytest.raises(ActivityFileIsNotText) as refused:
        ActivityFiles().read(b"PK\x03\x04\x14\x00\x00\x00\x08\x00\x80")

    assert "CSV" in refused.value.message


# --- the two sentences a skip is shown with -------------------------------------------------------


def test_the_sentences_of_a_skip_are_the_approved_pages_own() -> None:
    """`PPL-R22`, `PPL-R17`: the words the preview's own column shows for a row it will not store.

    Both are the approved page's (`docs/mocks/phase-23-paypal/import-file.html`): a row PayPal has
    not completed, and a row Spendle already holds. They are here rather than in a screen because
    the count and the sentence beside it are one fact, and a screen that wrote its own would be a
    second copy of it.
    """
    assert NOT_COMPLETED == "Skip. PayPal has not completed it."
    assert ALREADY_IN_SPENDLE == "Skip. Spendle has this row."
