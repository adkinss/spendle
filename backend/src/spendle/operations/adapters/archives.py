"""The archive: the files of an export, as the bytes of one ZIP (`OPS-R27`, `OPS-R31`).

`PLAN.md` section 3 puts file readers and writers in the adapters layer, and this is one: the `csv`
and `zipfile` modules are the standard library's business with text and bytes, and the domain
decides what each file holds (`spendle.operations.domain.exporting`). What crosses the port is
`AnEntry` — a file of columns, or the README's text — so nothing here decides what is in an export.

**Two decisions are this module's, and both are `OPS-R31`'s.** A CSV file's lines end with CRLF and
a field holding a comma, a quote or a line break is quoted, which is the `csv` module's own rule and
what `spendle.accounts.adapters.csv_writer` does for `ACC-R55`: a spreadsheet and the `csv` module
both read these files back, and neither needs a second dialect for an export. And every entry is
written with a **fixed instant** rather than the moment it was written — a ZIP records each entry's
time, so two exports of one data taken a second apart would be two different files, and "the same
rows in the same order" (`OPS-R31`) is a claim about comparing two archives.
"""

from __future__ import annotations

import csv
import io
import zipfile
from collections.abc import Sequence

from spendle.shared.domain.exporting import AFile, AnEntry, TheReadme

#: The line ending of every CSV file in an archive, which is what a bank's own export uses.
LINE_ENDING = "\r\n"
#: What a ZIP is compressed with. Deflate over the same bytes is the same bytes, which is what makes
#: two archives of one data comparable at all (not stored, which would be larger, and not a level
#: `zlib` might change between versions without this saying so).
COMPRESSION = zipfile.ZIP_DEFLATED
# : `OPS-R31`: the instant every entry is written as — the earliest a ZIP can record, and the same
# one : every time, so the archive of today and the archive of last month are comparable files.
WHEN_EVERY_ENTRY_WAS_WRITTEN = (1980, 1, 1, 0, 0, 0)


class TheArchives:
    """`OPS-R27`, `OPS-R31`: the files of an export, written as one ZIP's bytes."""

    def write(self, *, entries: Sequence[AnEntry]) -> bytes:
        """`OPS-R27`: the entries as a ZIP, each written in the order it was handed over.

        The order is the domain's (`the_entries`), because the archive's order is the page's and the
        README's; and an entry's text is its own bytes, so this decides nothing about what a file
        says.
        """
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", COMPRESSION) as archive:
            for entry in entries:
                archive.writestr(self._the_entry_for(entry), self._the_bytes_of(entry))
        return buffer.getvalue()

    def _the_entry_for(self, entry: AnEntry) -> zipfile.ZipInfo:
        """One entry's header, with the fixed instant `OPS-R31` needs it to carry."""
        info = zipfile.ZipInfo(filename=entry.file_name, date_time=WHEN_EVERY_ENTRY_WAS_WRITTEN)
        info.compress_type = COMPRESSION
        return info

    def _the_bytes_of(self, entry: AnEntry) -> bytes:
        """One entry's bytes: the README's text, or a file's rows as CSV."""
        if isinstance(entry, TheReadme):
            return entry.text.encode("utf-8")
        return _the_csv_bytes_of(entry)


def _the_csv_bytes_of(file: AFile) -> bytes:
    """`OPS-R27`: one file's rows as CSV, the header row first and every value text."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator=LINE_ENDING)
    writer.writerows(file.the_csv_rows())
    return buffer.getvalue().encode("utf-8")
