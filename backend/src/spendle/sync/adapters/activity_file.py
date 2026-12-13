"""Reading a PayPal activity file to its end: the bytes a member uploaded become a header and rows.

`PLAN.md` section 3 puts file readers in the adapters layer, so the `csv` module lives here and the
application reaches it through the `ActivityFiles` port. What the reading answers is the domain's
own shape — `ActivityFile`, `ActivityRow` — because the rules that follow are about rows and lines
rather than about a stream.

**A file that cannot be read to its end is refused whole** (`ACC-R45` with `PPL-R20`), and
`strict=True` is what makes an unclosed quoted field that refusal rather than a value that quietly
swallows the rest of the file: the reader stops where the quoting does. The line a record is
reported at is the last line it occupies (`reader.line_num`), which is the line the record's fields
were read from — the line a report names (`ACC-R47`).
"""

from __future__ import annotations

import csv
import io

from spendle.sync.domain.activity import ActivityFile, ActivityRow
from spendle.sync.domain.errors import ActivityFileCannotBeRead, ActivityFileIsNotText

#: The encoding a PayPal download is written in. A byte-order mark is the first thing it writes.
ENCODING = "utf-8-sig"


class ActivityFiles:
    """The PayPal activity files a member imports, read whole (`PPL-R21`, `ACC-R45`)."""

    def read(self, content: bytes) -> ActivityFile:
        """`PPL-R21`, `ACC-R45`: the file's header and rows, or the refusal of a file that stops.

        The header is the file's first record and the columns are read by its names (`PPL-R21`);
        every record after it is a row, with the line it was read from, which is what a rejection
        names. A file of only a header is a file with no rows, and it is not a refusal: it imports
        nothing and stores nothing.
        """
        reader = csv.reader(io.StringIO(_the_text_of(content)), strict=True)
        records: list[ActivityRow] = []
        try:
            for values in reader:
                records.append(ActivityRow(line=reader.line_num, values=tuple(values)))
        except csv.Error as refusal:
            raise ActivityFileCannotBeRead(reader.line_num, str(refusal)) from refusal
        if not records:
            # An empty file is a file whose header names no column, which is the columns' own
            # refusal rather than this one's: there is nothing here to read a row *of*.
            return ActivityFile(header=(), rows=())
        first, *rest = records
        return ActivityFile(header=tuple(first.values), rows=tuple(rest))


def _the_text_of(content: bytes) -> str:
    """`PPL-R20`, `ACC-R45`: the file as text, or the refusal of a file that is not text at all.

    PayPal's download is a ZIP of several files once a year holds more rows than one file may
    (`docs/research/paypal.md` section 3), so a member really can hand Spendle bytes that are not a
    CSV. They are refused here rather than decoded as though they were text, which is the same rule
    the accounts area's own file readers apply to a member's file.
    """
    try:
        return content.decode(ENCODING)
    except UnicodeDecodeError as refusal:
        raise ActivityFileIsNotText() from refusal
