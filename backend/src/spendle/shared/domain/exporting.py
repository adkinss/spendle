"""One file of an export: its name, its columns and what they mean, and its rows (`OPS-R27`).
 `OPS-R27` asks for an export as a ZIP of CSV files, and the files are made of rows four areas hold:

the accounts, the categories, the bills and the identity household each contribute what they own. No
area reaches into another's layers (`PLAN.md` section 3), so what crosses between them is this shape
and only this shape — and it is plain: text, and tuples of text, so no area can disagree with
another about what a file is. It lives beside `money` and `matching` for the same reason those do:
more than one area names it, and none of them owns it.

**A column carries its own meaning.** Each is a name and a sentence, because `OPS-R30` asks the
export's README to describe its columns: the descriptions travel with the rows they describe, so a
file and the README's account of it are written once rather than in two places that can drift.

**One value, as a field.** `as_a_field` is the one place that decides what a value looks like in a
file — an ISO date that no zone moves, `true`/`false`, and nothing at all for a fact a row has not
got — so four areas' files are written the same way (`ACC-R54`'s own rule, stated once).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class AFile:
    """`OPS-R27`: one CSV file — the name it is written as, its columns, and its rows.

    The rows are text already: an area decides what each of its own columns says (`as_a_field`), and
    the writer decides only how text is quoted and encoded (`operations/adapters/archives.py`).
    """

    file_name: str
    columns: tuple[tuple[str, str], ...]
    rows: tuple[tuple[str, ...], ...]

    @property
    def column_names(self) -> tuple[str, ...]:
        """The columns' names, in the order the file writes them."""
        return tuple(name for name, _ in self.columns)

    def the_csv_rows(self) -> tuple[tuple[str, ...], ...]:
        """The header row and then the rows, which is what a CSV file is (`OPS-R30`)."""
        return (self.column_names, *self.rows)


@dataclass(frozen=True)
class TheReadme:
    """`OPS-R30`: the file inside an archive that describes the others."""

    file_name: str
    text: str


#: What an archive holds, in the order it holds it: files of columns, and one file of prose.
type AnEntry = AFile | TheReadme


def as_a_field(value: object) -> str:
    """One value as a CSV field: ISO dates, `true`/`false`, and nothing at all for a gap.

    Three decisions and no more. A date and an instant are ISO-8601 because that is a date a
    spreadsheet reads and a date nothing has to guess about (`SPD-R05`, `SPD-R06`); a boolean is
    `true` or `false` because that is what the application's own JSON says and a reader of a file
    should not have to learn a second spelling; and a fact a row has not got is an empty field
    rather than a missing one, which is `ACC-R54`'s rule and the reason every row of a file holds
    the same number of values.
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime | date):
        return value.isoformat()
    return str(value)


def the_row_of(values: Sequence[object]) -> tuple[str, ...]:
    """One row's fields, each as `as_a_field` writes it."""
    return tuple(as_a_field(value) for value in values)
