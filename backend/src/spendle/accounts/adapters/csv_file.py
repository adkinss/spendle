"""Reading a CSV file to its end: the bytes a member uploaded become a file's own rows.

`PLAN.md` section 3 puts file readers in the adapters layer, so the `csv` module and the decoding of
a file's bytes live here, and the application reaches them through the `CsvFiles` port. What the
reading answers is the domain's own shape — `CsvFile`, `RawRow` — because the rules that follow are
about rows and lines rather than about a stream.

`ACC-R45` is the whole reason this module is one function with one refusal: a file that cannot be
read to its end is refused *whole*, so reading it is finished before anything is parsed, let alone
stored.
`strict=True` is what makes an unclosed quoted field that refusal rather than a value that quietly
swallows the rest of the file: the reader stops where the quoting does.

The line a record is reported at is the last line it occupies (`reader.line_num`), which is the line
the record's fields were read from: a record whose quoted field runs over two lines reports the
second one, and the report a member reads says where the file's own text stopped.
"""

from __future__ import annotations

import csv
import io

from spendle.accounts.domain.errors import FileCannotBeRead, FileIsNotText
from spendle.accounts.domain.importing import CsvFile, RawRow

#: The encoding a CSV file is read as. A byte-order mark is the first thing a spreadsheet writes.
ENCODING = "utf-8-sig"


class CsvFiles:
    """The CSV files a member imports, read whole (`ACC-R39`, `ACC-R45`)."""

    def read(self, content: bytes) -> CsvFile:
        """`ACC-R39`, `ACC-R45`: the file's header and rows, or the refusal of a file that stops.

        The header is the file's first record and the mapping's columns are its names (`ACC-R39`);
        every record after it is a row, with the line it was read from, which is what a rejection
        names. A file of only a header is a file with no rows, and it is not a refusal: it imports
        nothing and stores nothing.
        """
        reader = csv.reader(io.StringIO(_text_of(content)), strict=True)
        records: list[RawRow] = []
        try:
            for values in reader:
                records.append(RawRow(line=reader.line_num, values=tuple(values)))
        except csv.Error as refusal:
            raise FileCannotBeRead(reader.line_num, str(refusal)) from refusal
        if not records:
            # An empty file is a file whose header names no column, which is the mapping's refusal
            # rather than this one's: there is nothing here to read a row *of*.
            return CsvFile(header=(), rows=())
        first, *rest = records
        return CsvFile(header=tuple(first.values), rows=tuple(rest))


def _text_of(content: bytes) -> str:
    """`ACC-R45`: the file as text, or the refusal of a file that is not text at all."""
    try:
        return content.decode(ENCODING)
    except UnicodeDecodeError as refusal:
        raise FileIsNotText() from refusal
