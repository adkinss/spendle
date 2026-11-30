"""Writing a file down: the quoting, the line ending and the encoding (`ACC-R54`, `ACC-R55`).

The rules are the domain's and they are in `test_exporting.py`; what is tested here is the adapter's
half — the `csv` module, as `PLAN.md` section 3 puts it, and the bytes it makes of the rows it is
handed. Three things a file of transactions cannot get wrong are here: a description with a comma or
a quote in it, the line ending a spreadsheet expects, and the encoding of a description outside
ASCII.

The last test reads a written file back with the reader an import uses, because the one promise that
matters is `ACC-S52`'s: a file Spendle wrote is a file Spendle can read.
"""

from __future__ import annotations

from spendle.accounts.adapters.csv_file import CsvFiles
from spendle.accounts.adapters.csv_writer import CsvWriter

HEADER = ("description", "amount")
A_ROW = ("SQ *COFFEE, INC", "-12.34")


def test_ACC_S52_a_field_with_a_comma_in_it_is_quoted() -> None:
    """`ACC-R55` with `ACC-S52`: a description a bank wrote with a comma is one field, not two."""
    assert (
        CsvWriter().write([HEADER, A_ROW]) == b'description,amount\r\n"SQ *COFFEE, INC",-12.34\r\n'
    )


def test_ACC_S52_a_field_with_a_quote_in_it_is_quoted_twice() -> None:
    """`ACC-R55` with `ACC-S52`: a quote inside a field is written twice and reads back once."""
    written = CsvWriter().write([HEADER, ('He said "hi"', "-12.34")])

    assert written == b'description,amount\r\n"He said ""hi""",-12.34\r\n'


def test_ACC_S52_a_description_outside_ascii_survives_as_utf8() -> None:
    """`ACC-R55`: the file is UTF-8, which is what the reader decodes (`adapters/text_file.py`)."""
    written = CsvWriter().write([HEADER, ("Café — coffee", "-12.34")])

    assert written.decode("utf-8").splitlines()[1] == "Café — coffee,-12.34"


def test_ACC_S52_a_written_file_reads_back_with_the_reader_an_import_uses() -> None:
    """`ACC-R55` with `ACC-S52`: every field survives the round trip, quoting and all.

    The description holds all three of the characters a CSV has to quote — a comma, a quote and a
    line break — so the one field that could be read as two rows is the field this is about.
    """
    awkward = 'SQ *COFFEE, INC — he said "hi"\nand left'

    written = CsvWriter().write([HEADER, (awkward, "-12.34"), ("Plain", "1.00")])
    read_back = CsvFiles().read(written)

    assert read_back.header == HEADER
    assert [row.values for row in read_back.rows] == [(awkward, "-12.34"), ("Plain", "1.00")]
