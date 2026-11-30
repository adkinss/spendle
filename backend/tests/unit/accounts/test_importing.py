"""Reading a file's rows into transactions: `ACC-R39` to `ACC-R44`.

What a database cannot decide is here: which of a file's columns is what, how its dates read, what a
row becomes in minor units, and what a row that becomes nothing is refused with. Every amount goes
through the one rule of `SPD-R02` (`ACC-R42`), and every refusal carries the line it came from, so a
report can name both (`ACC-R47`).

Two decisions are the slice's rather than the spec's, and each is in its note. A mapping that names
a category column is refused, because `ACC-R39` lets a mapping carry one and `004` owns the
categories: there is no category to resolve a name to yet, so accepting the column would drop what
the member mapped. And the file's own size is what `ACC-R44` measures, before a byte of it is
decoded, so a file over the limit is refused whatever it holds.
"""

from __future__ import annotations

from datetime import date

import pytest

from spendle.accounts.domain.errors import (
    CategoryColumnNotSupported,
    ContradictoryColumnMapping,
    FileTooLarge,
    IncompleteColumnMapping,
    TooManyRows,
    UnknownColumnInTheFile,
    UnknownDateFormat,
    UnknownDateOrder,
)
from spendle.accounts.domain.importing import (
    MAXIMUM_FILE_BYTES,
    MAXIMUM_ROWS,
    PREVIEW_ROWS,
    ColumnMapping,
    CsvFile,
    DateFormat,
    DateOrder,
    MappedFile,
    MappedRow,
    RawRow,
    Rejection,
    check_file_size,
    check_row_count,
    map_rows,
    parse_date_format,
    parse_date_order,
    the_columns_of,
    the_rows_to_show,
)
from spendle.shared.domain.money import Money

#: The header these tests read, and the three columns `ACC-R39` requires of every mapping.
HEADER = ("Date", "Description", "Amount")
#: The mapping every test uses unless it is about the mapping itself.
THREE_COLUMNS = ColumnMapping(
    date_column="Date", description_column="Description", amount_column="Amount"
)


def a_file(*rows: str, header: tuple[str, ...] = HEADER) -> CsvFile:
    """A file as the reader hands one over: its header, then a record per row with its line.

    The line is the record's own place in the file, which is what a rejection names (`ACC-R47`): the
    first data row is line 2, because line 1 is the header.
    """
    return CsvFile(
        header=header,
        rows=tuple(
            RawRow(line=number, values=tuple(text.split(",")))
            for number, text in enumerate(rows, start=2)
        ),
    )


def the_rows(*rows: str, columns: ColumnMapping = THREE_COLUMNS) -> MappedFile:
    """The rows of a file, read with the three columns every test maps unless it says otherwise."""
    return map_rows(a_file(*rows), columns=the_columns_of(columns, header=HEADER))


def test_ACC_R39_the_mapping_names_the_files_own_columns() -> None:
    """`ACC-R39`: a mapping names columns the file holds; one that names another is refused."""
    asked = ColumnMapping(
        date_column="When", description_column="Description", amount_column="Amount"
    )
    with pytest.raises(UnknownColumnInTheFile) as refusal:
        the_columns_of(asked, header=HEADER)
    assert refusal.value.field == "date_column"
    assert "When" in refusal.value.message


def test_ACC_R39_a_mapping_needs_an_amount_column_or_a_debit_and_a_credit_pair() -> None:
    """`ACC-R39`: one signed amount, or a pair — neither is a mapping with nothing to read."""
    with pytest.raises(IncompleteColumnMapping) as nothing:
        the_columns_of(
            ColumnMapping(date_column="Date", description_column="Description"), header=HEADER
        )
    assert nothing.value.field == "amount_column"
    with pytest.raises(ContradictoryColumnMapping) as both:
        the_columns_of(
            ColumnMapping(
                date_column="Date",
                description_column="Description",
                amount_column="Amount",
                debit_column="Debit",
                credit_column="Credit",
            ),
            header=("Date", "Description", "Amount", "Debit", "Credit"),
        )
    assert both.value.field == "amount_column"
    with pytest.raises(IncompleteColumnMapping) as half:
        the_columns_of(
            ColumnMapping(
                date_column="Date", description_column="Description", debit_column="Debit"
            ),
            header=("Date", "Description", "Debit"),
        )
    assert half.value.field == "credit_column"


def test_ACC_R39_every_column_of_a_mapping_names_one_the_file_holds() -> None:
    """`ACC-R39`: a field that names no column at all is a mapping a file cannot be read with."""
    with pytest.raises(UnknownColumnInTheFile) as missing:
        the_columns_of(
            ColumnMapping(date_column="", description_column="Description", amount_column="Amount"),
            header=HEADER,
        )
    assert missing.value.field == "date_column"

    with pytest.raises(UnknownColumnInTheFile) as absent:
        the_columns_of(
            ColumnMapping(
                date_column="Date", description_column="Description", amount_column="Amount"
            ),
            header=("Date", "Description"),
        )
    assert absent.value.field == "amount_column"


def test_ACC_R39_a_column_is_read_once() -> None:
    """`ACC-R39`: two fields naming one column is one column, and what it holds cannot be both."""
    with pytest.raises(ContradictoryColumnMapping) as twice:
        the_columns_of(
            ColumnMapping(date_column="Date", description_column="Date", amount_column="Amount"),
            header=HEADER,
        )
    assert twice.value.field == "description_column"


def test_ACC_R39_a_category_column_has_nothing_to_be_stored_in() -> None:
    """`ACC-R39` with `004`: a category column is refused until the categories exist.

    The slice's decision, in its note: accepting the column and storing nothing from it would drop
    what the member mapped without saying so, and a category is a row no area of phase 2 has yet.
    """
    asked = ColumnMapping(
        date_column="Date",
        description_column="Description",
        amount_column="Amount",
        category_column="Category",
    )
    with pytest.raises(CategoryColumnNotSupported) as refusal:
        the_columns_of(asked, header=("Date", "Description", "Amount", "Category"))
    assert refusal.value.field == "category_column"


def test_ACC_R39_the_optional_columns_carry_a_payee_and_a_memo() -> None:
    """`ACC-R39`: a payee and a memo are the two optional columns a row keeps."""
    header = ("Date", "Description", "Amount", "Payee", "Memo")
    file = a_file(
        "2026-11-02,SQ *COFFEE CO.,-18.40,Coffee Co,card 4471",
        "2026-11-03,Cafe,-2.00,,",
        header=header,
    )
    mapped = map_rows(
        file,
        columns=the_columns_of(
            ColumnMapping(
                date_column="Date",
                description_column="Description",
                amount_column="Amount",
                payee_column="Payee",
                memo_column="Memo",
            ),
            header=header,
        ),
    )
    assert mapped.accepted == (
        MappedRow(
            line=2,
            posted_date=date(2026, 11, 2),
            amount=Money.from_minor(-1840),
            description="SQ *COFFEE CO.",
            payee="Coffee Co",
            note="card 4471",
            as_the_file_reads="2026-11-02,SQ *COFFEE CO.,-18.40,Coffee Co,card 4471",
        ),
        MappedRow(
            line=3,
            posted_date=date(2026, 11, 3),
            amount=Money.from_minor(-200),
            description="Cafe",
            payee=None,
            note=None,
            as_the_file_reads="2026-11-03,Cafe,-2.00,,",
        ),
    )


def test_ACC_R39_a_debit_column_is_negative_and_a_credit_column_is_positive() -> None:
    """`ACC-R39` with `ACC-S40`: the pair reads as the two signs a transaction carries."""
    header = ("Date", "Description", "Debit", "Credit")
    file = a_file("2026-11-02,Rent,250.00,", "2026-11-03,Refund,,250.00", header=header)
    mapped = map_rows(
        file,
        columns=the_columns_of(
            ColumnMapping(
                date_column="Date",
                description_column="Description",
                amount_column=None,
                debit_column="Debit",
                credit_column="Credit",
            ),
            header=header,
        ),
    )
    assert [row.amount.minor_units for row in mapped.accepted] == [-25000, 25000]


def test_ACC_R40_each_format_reads_the_shape_it_names() -> None:
    """`ACC-R40`: the three formats the mock offers, and the day each one reads."""
    for text, format in (
        ("2026-11-02", DateFormat.ISO),
        ("11/02/2026", DateFormat.MONTH_FIRST),
        ("02/11/2026", DateFormat.DAY_FIRST),
    ):
        mapped = the_rows(
            f"{text},Coffee,-18.40",
            columns=ColumnMapping(
                date_column="Date",
                description_column="Description",
                amount_column="Amount",
                date_format=format,
            ),
        )
        assert [row.posted_date for row in mapped.accepted] == [date(2026, 11, 2)]


def test_ACC_R40_the_order_is_what_reads_an_ambiguous_date() -> None:
    """`ACC-R40`: where the format is ambiguous, the order is the fact that decides the day."""
    written = "02/11/2026,Coffee,-18.40"
    as_written = the_rows(
        written,
        columns=ColumnMapping(
            date_column="Date",
            description_column="Description",
            amount_column="Amount",
            date_format=DateFormat.DAY_FIRST,
            date_order=DateOrder.DAY_FIRST,
        ),
    )
    assert as_written.accepted[0].posted_date == date(2026, 11, 2)
    as_month_first = the_rows(
        written,
        columns=ColumnMapping(
            date_column="Date",
            description_column="Description",
            amount_column="Amount",
            date_format=DateFormat.MONTH_FIRST,
            date_order=DateOrder.MONTH_FIRST,
        ),
    )
    assert as_month_first.accepted[0].posted_date == date(2026, 2, 11)


def test_ACC_R40_a_date_that_does_not_match_is_rejected_and_never_guessed() -> None:
    """`ACC-R40` with `ACC-S38`: the 31st of February is refused, and the other rows still read."""
    mapped = the_rows(
        "31/02/2026,CORNER STORE,-9.10",
        "02/11/2026,SQ *COFFEE CO.,-18.40",
        columns=ColumnMapping(
            date_column="Date",
            description_column="Description",
            amount_column="Amount",
            date_format=DateFormat.DAY_FIRST,
        ),
    )
    assert [row.line for row in mapped.rejected] == [2]
    assert "31/02/2026" in mapped.rejected[0].reason
    assert [row.line for row in mapped.accepted] == [3]


def test_ACC_R40_an_order_that_disagrees_with_the_format_is_refused() -> None:
    """`ACC-R40`: a month-first format and a day-first order cannot both be right."""
    with pytest.raises(ContradictoryColumnMapping) as refusal:
        the_columns_of(
            ColumnMapping(
                date_column="Date",
                description_column="Description",
                amount_column="Amount",
                date_format=DateFormat.MONTH_FIRST,
                date_order=DateOrder.DAY_FIRST,
            ),
            header=HEADER,
        )
    assert refusal.value.field == "date_order"


def test_ACC_R40_a_format_or_an_order_that_is_not_one_is_refused() -> None:
    """`ACC-R40`: the two words a mapping carries are read like every other word of a request."""
    with pytest.raises(UnknownDateFormat):
        parse_date_format("DD.MM.YYYY")
    with pytest.raises(UnknownDateOrder):
        parse_date_order("MIDDLE_ENDIAN")


def test_ACC_R42_every_amount_is_parsed_by_one_rule_that_rounds_half_away_from_zero() -> None:
    """`ACC-R42` with `SPD-R02`: three amounts, and the minor units each one becomes."""
    mapped = the_rows("2026-11-02,One,-12.345", "2026-11-02,Two,12.344")
    assert [row.amount.minor_units for row in mapped.accepted] == [-1235, 1234]
    assert [row.amount.minor_units for row in the_rows("2026-11-02,One,12.345").accepted] == [1235]


def test_ACC_R42_a_value_that_is_not_a_number_is_rejected_with_its_line() -> None:
    """`ACC-R42`: a non-number rejects its own row, and says which line it read."""
    mapped = the_rows("2026-11-02,Coffee,-18.40", "2026-11-03,Cafe,abc")
    assert [row.line for row in mapped.accepted] == [2]
    assert mapped.rejected[0].line == 3
    assert "abc" in mapped.rejected[0].reason


def test_ACC_R42_a_row_that_comes_to_zero_is_rejected() -> None:
    """`ACC-R26` with `ACC-R42`: a row of nothing is refused at entry and never stored."""
    mapped = the_rows("2026-11-02,Coffee,0.00", "2026-11-03,Cafe,-2.00")
    assert [row.line for row in mapped.accepted] == [3]
    assert mapped.rejected[0].line == 2


def test_ACC_R43_a_row_with_no_description_is_rejected_and_the_rest_of_the_file_is_read() -> None:
    """`ACC-R43`: one bad row may not cost a member the others."""
    mapped = the_rows("2026-11-02, ,-18.40", "2026-11-03,Cafe,-2.00")
    assert [row.line for row in mapped.rejected] == [2]
    assert [row.description for row in mapped.accepted] == ["Cafe"]


def test_ACC_R41_a_preview_shows_the_first_twenty_rows_of_the_file() -> None:
    """`ACC-R41`: the first twenty rows, whatever happened to them, and no more."""
    rows = tuple(f"2026-11-02,Row {number},-1.00" for number in range(1, 31))
    mapped = the_rows(*rows)
    shown = the_rows_to_show(mapped.rows)
    assert PREVIEW_ROWS == 20
    assert len(shown) == 20
    assert [row.description for row in shown if isinstance(row, MappedRow)][:2] == [
        "Row 1",
        "Row 2",
    ]


def test_ACC_R44_a_file_over_either_limit_is_refused_naming_it() -> None:
    """`ACC-R44`: five megabytes and twenty thousand rows, and a file over either is refused."""
    check_file_size(MAXIMUM_FILE_BYTES)
    with pytest.raises(FileTooLarge) as too_big:
        check_file_size(MAXIMUM_FILE_BYTES + 1)
    assert str(MAXIMUM_FILE_BYTES) in too_big.value.message
    check_row_count(MAXIMUM_ROWS)
    with pytest.raises(TooManyRows) as too_many:
        check_row_count(MAXIMUM_ROWS + 1)
    assert str(MAXIMUM_ROWS) in too_many.value.message


def test_ACC_R41_a_file_with_no_rows_reads_and_refuses_nothing() -> None:
    """`ACC-R41` with `ACC-R43`: an empty file imports nothing and refuses nothing."""
    mapped = the_rows()
    assert mapped.rows == ()
    assert mapped.accepted == ()
    assert mapped.rejected == ()
    assert the_rows_to_show(mapped.rows) == ()


def test_a_rejection_names_the_line_and_the_row_as_the_file_wrote_it() -> None:
    """`ACC-R47`: a rejection carries the line, the reason and the row as the file reads."""
    mapped = the_rows("2026-11-03,Cafe,abc")
    rejection = mapped.rejected[0]
    assert isinstance(rejection, Rejection)
    assert rejection.line == 2
    assert rejection.as_the_file_reads == "2026-11-03,Cafe,abc"
