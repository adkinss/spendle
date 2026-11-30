"""The export's columns and the text of one row: `ACC-S51` with `ACC-R54` and `ACC-R55`.

`ACC-R54` names the ten facts a file holds and `ACC-R55` fixes how two of them are written, so what
is tested here is text: the header, one row's ten values, the two amount columns, the date, and the
empty field a fact a row has not got becomes.

Nothing here reads a table or a route. A row is built by `tests.support.accounts.transaction`, and
the answer is compared as the strings a file holds — which is what a member's own spreadsheet reads
and what `ACC-S52`'s import reads back.
"""

from __future__ import annotations

from datetime import date

from spendle.accounts.domain.exporting import (
    EXPORT_COLUMNS,
    the_csv_rows,
    the_file_name,
    the_row_of,
)
from spendle.accounts.domain.listing import TransactionFilters
from spendle.accounts.domain.transactions import Origin
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from tests.support import accounts as accounts_api

#: The month `ACC-S51` filters to, and the file name it makes.
NOVEMBER = YearMonth(2026, 11)
FOOD = "3b1f0c6a-6f3a-4c9a-9d5e-2b1f4a7c8e10"


def test_ACC_S51_the_header_names_the_ten_facts_the_requirement_lists() -> None:
    """`ACC-R54`: ten columns, in the order the requirement names them."""
    assert EXPORT_COLUMNS == (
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


def test_ACC_S51_a_row_carries_the_ten_facts_of_the_transaction() -> None:
    """`ACC-R54`: one row, every fact of `ACC-R18`, in the header's own order."""
    row = accounts_api.transaction(
        account_id="account-1",
        posted_date=date(2026, 11, 5),
        amount=Money.from_minor(-1234567),
        description="SQ *HARBOUR CYCLE",
        payee="Harbour Cycle",
        note="Card purchase 11/05",
        category_id=FOOD,
        origin=Origin.IMPORT,
        source_id="202611050001",
    )

    assert the_row_of(row) == (
        "account-1",
        "2026-11-05",
        "-1234567",
        "-12345.67",
        "SQ *HARBOUR CYCLE",
        "Harbour Cycle",
        "Card purchase 11/05",
        FOOD,
        "IMPORT",
        "202611050001",
    )


def test_ACC_S51_an_amount_is_minor_units_and_a_decimal_without_thousands_separators() -> None:
    """`ACC-R54` with `ACC-R55`: the two amount columns, and the separator a file must not have.

    The decimal is the one `Money.format` would not write: no symbol, no thousands separators, two
    decimals and the sign the value carries, so a re-import reads the same minor units back.
    """
    for minor, expected in (
        (987654321, "9876543.21"),
        (-987654321, "-9876543.21"),
        (0, "0.00"),
        (5, "0.05"),
        (-1, "-0.01"),
        (100, "1.00"),
    ):
        row = accounts_api.transaction(amount=Money.from_minor(minor))
        values = the_row_of(row)
        assert values[2] == str(minor), f"{minor} is not written in minor units"
        assert values[3] == expected, f"{minor} is not written as {expected}"


def test_ACC_S51_a_date_is_a_plain_iso_day_with_no_zone_in_it() -> None:
    """`ACC-R55`: an ISO date that no time zone moves (`ACC-S36`'s rule, in a file)."""
    row = accounts_api.transaction(posted_date=date(2026, 12, 1))

    assert the_row_of(row)[1] == "2026-12-01"


def test_ACC_S51_a_fact_a_row_has_not_got_is_an_empty_field() -> None:
    """`ACC-R54`: a manual row with no payee, note, category or source writes ten fields anyway."""
    row = accounts_api.transaction(
        payee=None, note=None, category_id=None, source_id=None, origin=Origin.MANUAL
    )

    assert the_row_of(row) == (
        "account-1",
        "2026-11-20",
        "-1234",
        "-12.34",
        "A hand-written row",
        "",
        "",
        "",
        "MANUAL",
        "",
    )


def test_ACC_S51_an_origin_is_written_as_the_word_the_row_carries() -> None:
    """`ACC-R18` with `SPD-R16`: the three origins, as a client reads them everywhere else."""
    written = {
        origin: the_row_of(accounts_api.transaction(origin=origin))[8]
        for origin in (Origin.MANUAL, Origin.IMPORT, Origin.SYNC)
    }

    assert written == {Origin.MANUAL: "MANUAL", Origin.IMPORT: "IMPORT", Origin.SYNC: "SYNC"}


def test_ACC_S51_the_file_is_the_header_and_one_row_for_each_transaction() -> None:
    """`ACC-R55`: a header row, then the rows, in the order the read handed them over."""
    rows = [
        accounts_api.transaction(id="first", description="First"),
        accounts_api.transaction(id="second", description="Second"),
    ]

    assert the_csv_rows(rows) == (
        EXPORT_COLUMNS,
        the_row_of(rows[0]),
        the_row_of(rows[1]),
    )


def test_ACC_S51_a_file_of_no_rows_is_the_header_row_alone() -> None:
    """`ACC-R55`: a match of nothing is a file with its header and nothing under it."""
    assert the_csv_rows([]) == (EXPORT_COLUMNS,)


def test_ACC_S51_the_file_is_named_for_the_month_it_was_asked_for() -> None:
    """`ACC-R54`: a month names the file, and a request that named none gets the plain one."""
    assert the_file_name(TransactionFilters(month=NOVEMBER)) == "transactions-2026-11.csv"
    assert the_file_name(TransactionFilters()) == "transactions.csv"
