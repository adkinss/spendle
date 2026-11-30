"""Writing a file down: the `csv` module, and the bytes a member's browser saves.

`PLAN.md` section 3 puts the `csv` module in the adapters layer, exactly as `adapters/csv_file.py`
does for reading, so the application reaches it through the `CsvWriter` port and the domain never
imports a library to write text.

Three things this decides are the dialect's and not the spec's. A line ends with CRLF, which is what
a bank's own export and a spreadsheet both expect. A field holding a comma, a quote or a line break
is quoted, which is the `csv` module's rule and the reason `ACC-S52`'s round trip works: the same
module reads it back. And the file is UTF-8, which is what `adapters/text_file.py` decodes on the
way in.

Nothing is added for a spreadsheet's benefit — no byte-order mark, no `sep=` line — because a file
Spendle wrote should be the file Spendle reads, and a file with a mark in front of its first column
name is a file whose first column name is not the one a mapping looks for (`ACC-R39`).
"""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence

#: The line ending of every file this writes, which is what a bank's export uses.
LINE_ENDING = "\r\n"


class CsvWriter:
    """A file of rows, written whole (`ACC-R54`, `ACC-R55`)."""

    def write(self, rows: Sequence[Sequence[str]]) -> bytes:
        """`ACC-R55`: the rows as a CSV file's bytes, the header row and all of them.

        Every value is text by the time it arrives — the domain decided what each field says
        (`spendle.accounts.domain.exporting`) — so this is the quoting and the encoding and nothing
        else, and there is no rule here a test of the file's contents could be misled by.
        """
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator=LINE_ENDING)
        writer.writerows(rows)
        return buffer.getvalue().encode("utf-8")
