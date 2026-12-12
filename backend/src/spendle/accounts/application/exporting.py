"""Exporting the list as a file: `ACC-S51` with `ACC-R54` and `ACC-R55`.

The export is the list's own read with a file on the end of it, so it asks the same questions in the
same order: which accounts the viewer may see (`ACC-R37`, `ACC-R12`, through the list's own
`the_accounts_it_covers`), which rows the filters match, and what each row says. The rows come back
in the list's order from the same clause the list's count and page are read with
(`adapters/transactions.py`), so a file and a screen cannot hold different transactions.

Two things are the slice's rather than the spec's, and both are in its note: the file holds every
match rather than one page of them, and the writing is a port, because `PLAN.md` section 3 keeps the
`csv` module out of the application layer.

Nothing is stored and nothing is recorded: an export is a read, and `SPD-R20`'s promise is that a
household's data comes out in a documented format rather than that the coming-out is an act.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.accounts.application.listing import the_accounts_it_covers, the_rows_a_tag_names
from spendle.accounts.application.ports import CsvWriter, Database
from spendle.accounts.domain.exporting import the_csv_rows, the_file_name
from spendle.accounts.domain.listing import TransactionFilters
from spendle.shared.domain.viewer import Viewer


@dataclass(frozen=True)
class ExportedCsv:
    """`ACC-R54`, `ACC-R55`: a file of transactions, and how many rows are in it.

    The count is here because the caller writes a header naming the file, and because a test — or a
    client — can say how many rows it holds without parsing it.
    """

    file_name: str
    rows: int
    content: bytes


class ExportTransactionsCsv:
    """`ACC-S51`, `ACC-R54`: the rows a member may see, as one CSV file."""

    def __init__(self, *, database: Database, writer: CsvWriter) -> None:
        self._database = database
        self._writer = writer

    async def __call__(self, *, viewer: Viewer, filters: TransactionFilters) -> ExportedCsv:
        """`ACC-R54`, `ACC-R55`: the matches as a file, and the count of them.

        A viewer who may see no account is answered with a file of no rows rather than read for,
        which is the list's own rule and for the same reason (`ACC-R37`): there is no row the
        filters could match, and saying so without a query is the honest way to say it.
        """
        async with self._database.repositories() as repositories:
            account_ids = await the_accounts_it_covers(repositories, viewer=viewer, filters=filters)
            carrying = await the_rows_a_tag_names(repositories, filters=filters)
            rows = (
                []
                if not account_ids
                else await repositories.transactions.all_matching(
                    household_id=viewer.household_id,
                    account_ids=account_ids,
                    filters=filters,
                    carrying=carrying,
                )
            )
        return ExportedCsv(
            file_name=the_file_name(filters),
            rows=len(rows),
            content=self._writer.write(the_csv_rows(rows)),
        )
