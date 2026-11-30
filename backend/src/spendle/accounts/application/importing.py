"""Importing a file: the preview a member checks, and the import that stores it (`ACC-R39`-`R48`).

One helper reads a file — `_the_files_rows` — so the preview and the import that follows it cannot
read the same bytes with the same mapping and disagree. Everything the two share is there: the
read, the mapping's checks against the file's own header, and the row-by-row mapping that turns a
file into `MappedRow`s and `Rejection`s.

Three decisions are the slice's rather than the spec's, and each is in its note:

- **The preview counts the whole file, and shows the first twenty rows.** `ACC-R41` fixes what a
  preview *shows*; the counts beside it are of every row, duplicates included, because the button
  that says how many rows will be stored (`ACC-R45`'s promise, made visible before it is applied)
  must not promise a number the import then changes.
- **The report is the answer to the import**, rather than a route a client reads afterwards:
  `ACC-R47` ends an import with the report, and the body of the act is where it belongs.
- **An import is one act in the trail** (`SPD-R28`), with the counts and no rows: every row it
  stored survives with the file's own name on it (`ACC-R48`), so the record is what happened rather
  than a second copy of the file.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from spendle.accounts.application.accounts import readable_account
from spendle.accounts.application.ports import CsvFiles, Database, Repositories
from spendle.accounts.domain.accounts import Account, Actor, require_a_writer
from spendle.accounts.domain.importing import (
    ColumnMapping,
    MappedFile,
    MappedRow,
    Rejection,
    check_file_size,
    check_row_count,
    map_rows,
    require_import_allowed,
    the_columns_of,
    the_rows_to_show,
)
from spendle.accounts.domain.transactions import (
    Origin,
    Transaction,
    fingerprint_of,
    new_transaction,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51` with `SPD-R28`: the one act of this slice the trail records.
IMPORT_COMPLETED_KIND = "import_completed"


@dataclass(frozen=True)
class DuplicateRow:
    """`ACC-R46`, `ACC-R47`: a row of the file the account already holds, and which row it is."""

    line: int
    as_the_file_reads: str
    already_stored: Transaction | None


@dataclass(frozen=True)
class PreviewedFile:
    """`ACC-R41`: what a file's rows turn into, before anything is stored.

    `rows` is the first twenty rows *of the file*, a refused one in its place, and the counts beside
    them are of every row the file holds: `accepted`, `duplicates` (the rows whose identity this
    account already has, `ACC-R46`) and `rejected`.
    """

    file_name: str
    account_id: str
    rows_in_the_file: int
    rows: tuple[MappedRow | Rejection, ...]
    accepted: int
    duplicates: int
    rejected: tuple[Rejection, ...]
    will_be_stored: int


@dataclass(frozen=True)
class ImportedFile:
    """`ACC-R47`: what an import did, row by row, and what it stored."""

    file_name: str
    account_id: str
    imported_at: datetime
    imported_by_member_id: str
    rows_in_the_file: int
    imported: tuple[Transaction, ...]
    duplicates: tuple[DuplicateRow, ...]
    rejected: tuple[Rejection, ...]


class PreviewCsvImport:
    """`ACC-S37`, `ACC-R41`: a file's first rows as they would be, and nothing stored."""

    def __init__(self, *, database: Database, files: CsvFiles) -> None:
        self._database = database
        self._files = files

    async def __call__(
        self,
        *,
        viewer: Viewer,
        account_id: str,
        file_name: str,
        content: bytes,
        mapping: ColumnMapping,
    ) -> PreviewedFile:
        """The rows, their counts, and the duplicates the import would skip (`ACC-R41`, `ACC-R46`).

        The file is read whole before a row of it is answered, and the duplicate count comes from a
        single read of the rows this account already holds: a preview that promised to store a row
        the import then skipped would be the one lie `ACC-R45`'s "nothing is stored until the last
        step" cannot afford.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        check_file_size(len(content))

        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            require_import_allowed(account)
            mapped = _the_files_rows(self._files, content=content, mapping=mapping)
            check_row_count(mapped.rows_in_the_file)
            accepted = mapped.accepted
            identities = [_the_identity_of(row, account_id=account.id) for row in accepted]
            already_stored = await repositories.transactions.stored_by_fingerprint(
                account_id=account.id, fingerprints=identities
            )
            duplicates = sum(1 for identity in identities if identity in already_stored)

        return PreviewedFile(
            file_name=file_name,
            account_id=account.id,
            rows_in_the_file=mapped.rows_in_the_file,
            rows=the_rows_to_show(mapped.rows),
            accepted=len(accepted),
            duplicates=duplicates,
            rejected=mapped.rejected,
            will_be_stored=len(accepted) - duplicates,
        )


class ImportCsvTransactions:
    """`ACC-S37`, `ACC-R47`: the file is stored, and the report says what became of every row."""

    def __init__(self, *, database: Database, files: CsvFiles, clock: Clock) -> None:
        self._database = database
        self._files = files
        self._clock = clock

    async def __call__(
        self,
        *,
        viewer: Viewer,
        account_id: str,
        file_name: str,
        content: bytes,
        mapping: ColumnMapping,
    ) -> ImportedFile:
        """`ACC-R45` to `ACC-R48`: every accepted row stored, or none of them.

        The whole file is read and mapped before the first write, which is what makes `ACC-R45`'s
        all-or-nothing rule hold without a rollback to explain: a file that cannot be read, a
        mapping that cannot be used and a file over the limits are all refused before anything is
        stored, and the writes that follow are one transaction's (`SPD-R26`) — a failure among them
        takes the whole block with it.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        check_file_size(len(content))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            require_import_allowed(account)
            mapped = _the_files_rows(self._files, content=content, mapping=mapping)
            check_row_count(mapped.rows_in_the_file)
            stored, duplicates = await _store_the_rows(
                repositories,
                mapped=mapped,
                account=account,
                viewer=viewer,
                file_name=file_name,
                now=now,
                clock=self._clock,
            )
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=IMPORT_COMPLETED_KIND,
                at=now,
                details=import_details(
                    file_name=file_name,
                    account_id=account.id,
                    rows_in_the_file=mapped.rows_in_the_file,
                    imported=len(stored),
                    duplicates=len(duplicates),
                    rejected=len(mapped.rejected),
                ),
            )

        return ImportedFile(
            file_name=file_name,
            account_id=account.id,
            imported_at=now,
            imported_by_member_id=viewer.member_id,
            rows_in_the_file=mapped.rows_in_the_file,
            imported=tuple(stored),
            duplicates=duplicates,
            rejected=mapped.rejected,
        )


async def _store_the_rows(
    repositories: Repositories,
    *,
    mapped: MappedFile,
    account: Account,
    viewer: Viewer,
    file_name: str,
    now: datetime,
    clock: Clock,
) -> tuple[list[Transaction], tuple[DuplicateRow, ...]]:
    """`ACC-R45` to `ACC-R47`: store the accepted rows, and say which the account already had.

    `store` is the writer's own answer — it asks and then inserts, and the schema's unique index is
    what makes a race the same answer (`ACC-R25`) — so a row it turns away is a duplicate of this
    account. The stored row a duplicate already *is* is read for the report in one query afterwards
    (`stored_by_fingerprint`), and it is nothing in the one case only a race can make: another
    import that won between this read and this write.
    """
    stored: list[Transaction] = []
    refused: list[tuple[MappedRow, Transaction]] = []
    for row in mapped.accepted:
        made = _the_transaction(
            row, account=account, viewer=viewer, file_name=file_name, now=now, clock=clock
        )
        if await repositories.transactions.store(made):
            stored.append(made)
        else:
            refused.append((row, made))
    already_stored = await repositories.transactions.stored_by_fingerprint(
        account_id=account.id,
        fingerprints=[made.fingerprint for _, made in refused if made.fingerprint is not None],
    )
    duplicates = tuple(
        DuplicateRow(
            line=row.line,
            as_the_file_reads=row.as_the_file_reads,
            already_stored=(
                None if made.fingerprint is None else already_stored.get(made.fingerprint)
            ),
        )
        for row, made in refused
    )
    return stored, duplicates


def _the_files_rows(files: CsvFiles, *, content: bytes, mapping: ColumnMapping) -> MappedFile:
    """`ACC-R39` to `ACC-R43`: the file read, its mapping judged, and every row mapped or refused.

    One helper for the preview and the import, so the same bytes and the same mapping cannot be read
    two ways: the reader hands over the file's own rows and its header (`ACC-R45`), the mapping is
    judged against that header (`ACC-R39`), and only then is a row read (`ACC-R40`, `ACC-R42`).
    """
    file = files.read(content)
    return map_rows(file, columns=the_columns_of(mapping, header=file.header))


def _the_transaction(
    row: MappedRow,
    *,
    account: Account,
    viewer: Viewer,
    file_name: str,
    now: datetime,
    clock: Clock,
) -> Transaction:
    """`ACC-R18` with `ACC-R48`: the row a file's row becomes, with its origin, file and importer.

    The row is made by the same rule a manual one is (`new_transaction`), so its identity — the
    fingerprint of `ACC-R24` — is the one rule's, and its origin is `IMPORT` from the first moment:
    what a source gave this row is exactly what `ACC-R21` then keeps a member from changing.
    """
    return new_transaction(
        id=new_id(clock),
        household_id=viewer.household_id,
        account_id=account.id,
        posted_date=row.posted_date,
        amount=row.amount,
        description=row.description,
        origin=Origin.IMPORT,
        now=now,
        payee=row.payee,
        note=row.note,
        import_file_name=file_name,
        imported_by_member_id=viewer.member_id,
    )


def _the_identity_of(row: MappedRow, *, account_id: str) -> str:
    """`ACC-R25`, `ACC-R46`: the fingerprint a row of a file would be stored under.

    A file's row carries no source id — `ACC-R39` maps no such column — so its identity is its
    account and its fingerprint, which is the function `new_transaction` itself calls, with the same
    four facts: a preview's duplicate is the import's duplicate and no second rule is involved.
    """
    return fingerprint_of(
        account_id=account_id,
        posted_date=row.posted_date,
        amount=row.amount,
        description=row.description,
    )


def import_details(
    *,
    file_name: str,
    account_id: str,
    rows_in_the_file: int,
    imported: int,
    duplicates: int,
    rejected: int,
) -> Mapping[str, object]:
    """`SPD-R28` with `IDN-R51`: what the trail keeps of an import — the act's counts, and no rows.

    The rows are not in it and do not need to be: each stored row survives with the file's own name
    on it (`ACC-R48`), so the record says that an import happened, which file it was, and how the
    file turned out, rather than holding a second copy of a file that may be twenty thousand rows
    long.
    """
    return {
        "file_name": file_name,
        "account_id": account_id,
        "rows_in_the_file": rows_in_the_file,
        "imported": imported,
        "duplicates": duplicates,
        "rejected": rejected,
    }
