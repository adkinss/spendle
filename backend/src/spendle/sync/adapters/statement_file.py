"""Reading a Venmo statement to its end: the bytes a member uploaded become the file's records.

`PLAN.md` section 3 puts file readers in the adapters layer, so the `csv` module lives here and the
application reaches it through the `StatementFiles` port. What the reading answers is the domain's
own shape — `StatementFile`, `StatementRecord` — because the rules that follow are about records
and lines rather than about a stream.

**The header is not this reader's to choose.** A statement opens with records that name the account
and the section, and *finding* the header among them is `VNM-R04`'s rule, which lives with the
other rules (`sync.domain.statement`): what crosses this boundary is every record the file holds,
each with the line it was read from.

**A file that cannot be read to its end is refused whole** (`ACC-R45` with `VNM-R05`), and
`strict=True` is what makes an unclosed quoted field that refusal rather than a value that quietly
swallows the rest of the file: a member's own note may wrap onto several lines, so this is a real
way for a statement to be broken. The line a record is reported at is the last line it occupies
(`reader.line_num`), which is the line the record's fields were read from — the line a report names
(`ACC-R47`).
"""

from __future__ import annotations

import csv
import io

from spendle.sync.domain.errors import StatementFileCannotBeRead, StatementFileIsNotText
from spendle.sync.domain.statement import StatementFile, StatementRecord

#: The encoding a Venmo statement is written in. The statement the research read is ASCII with no
#: byte-order mark (`docs/research/venmo.md` section 3), and `utf-8-sig` reads PayPal's download
#: alike, so one decoding serves both services.
ENCODING = "utf-8-sig"


class StatementFiles:
    """The Venmo statements a member imports, read whole (`VNM-R04`, `VNM-R05`)."""

    def read(self, content: bytes) -> StatementFile:
        """`VNM-R04`, `ACC-R45`: every record the file holds, or the refusal of a file that stops.

        Every record is handed over, the header among them, because which of them is the header is
        a rule about the file rather than about this reading. A file of only its preamble is a file
        whose header was not found, and it is not a refusal here: the columns' own rule refuses it
        with the columns it needs named (`require_the_columns`).
        """
        reader = csv.reader(io.StringIO(_the_text_of(content)), strict=True)
        records: list[StatementRecord] = []
        try:
            for values in reader:
                records.append(StatementRecord(line=reader.line_num, values=tuple(values)))
        except csv.Error as refusal:
            raise StatementFileCannotBeRead(reader.line_num, str(refusal)) from refusal
        return StatementFile(records=tuple(records))


def _the_text_of(content: bytes) -> str:
    """`VNM-R05`, `ACC-R45`: the statement as text, or the refusal of a file that is not text.

    A member can hand Spendle anything — a PDF of a statement, a photograph of a screen — and those
    bytes are refused here rather than decoded as though they were text, which is the same rule the
    accounts area's own file readers apply to a member's file.
    """
    try:
        return content.decode(ENCODING)
    except UnicodeDecodeError as refusal:
        raise StatementFileIsNotText() from refusal
