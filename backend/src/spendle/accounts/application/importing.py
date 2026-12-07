"""Importing a file: the preview a member checks, and the import that stores it (`ACC-R39`-`R53`).

Two formats arrive here and they end the same way. A CSV file is read into a header and rows and a
mapping says which column is what (`_the_files_rows`); an OFX or QFX file states its own account,
currency and transactions, so `_the_statements_rows` reads the statement and maps it. From there
the two are one path: `_the_preview_of` counts what a file would store, and `_import_the_rows`
stores it and answers the report `ACC-R47` ends an import with. That is what `ACC-R53` means by an
OFX import following the limits, the all-or-nothing rule and the report of a CSV's — a fix to
either belongs to both — and it is why neither use case writes a row of its own.

The decisions of each format are in the note of the slice that made them: the CSV mapping's five
(`domain/importing.py`) and the OFX statement's three (`domain/ofx.py`). The four below are about
the two formats at once, and each is in the note as well:

- **A row the account holds only as deleted is brought back, not skipped** (`ACC-R56`): the identity
  read asks for a row whatever its delete, so a file that names a row whose delete is in force
  restores that row — the same change as `ACC-R20`'s undo — rather than counting it a duplicate or
  writing a second row. The whole of it is
  `docs/amendments/002-accounts-transactions-deleted-and-duplicates.md` (D35).
- **The preview counts the whole file, and shows the first twenty rows.** `ACC-R41` fixes what a
  preview *shows*; the counts beside it are of every row, duplicates included, because the button
  that says how many rows will be stored (`ACC-R45`'s promise, made visible before it is applied)
  must not promise a number the import then changes.
- **The report is the answer to the import**, rather than a route a client reads afterwards:
  `ACC-R47` ends an import with the report, and the body of the act is where it belongs.
- **An import is one act in the trail** (`SPD-R28`), with the counts and no rows: every row it
  stored survives with the file's own name on it (`ACC-R48`), so the record is what happened
  rather than a second copy of the file.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from spendle.accounts.application.accounts import readable_account
from spendle.accounts.application.ports import (
    CsvFiles,
    Database,
    OfxFiles,
    Repositories,
    TheInsightsRun,
)
from spendle.accounts.application.rows import matchable_row_of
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
from spendle.accounts.domain.ofx import (
    OfxStatement,
    map_transactions,
    require_the_households_currency,
    the_statement_of,
)
from spendle.accounts.domain.transactions import (
    Origin,
    Transaction,
    fingerprint_of,
    new_transaction,
    restored,
)
from spendle.shared.domain.categorisation import CategorySource
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51` with `SPD-R28`: the one act of this slice the trail records.
IMPORT_COMPLETED_KIND = "import_completed"


@dataclass(frozen=True)
class DuplicateRow:
    """`ACC-R46`, `ACC-R47`: a row of the file a *live* row already holds, and which row it is."""

    line: int
    as_the_file_reads: str
    already_stored: Transaction | None


@dataclass(frozen=True)
class RestoredRow:
    """`ACC-R56`, `ACC-R47`: a row a file brought back, and the line it came from.

    The row a `DuplicateRow` names the live row a file's line *already is*; this names the row whose
    delete the file lifted, which is the row the file's line is now again. `restored` is never
    nothing, because the row it is could not have been read as deleted without existing.
    """

    line: int
    as_the_file_reads: str
    restored: Transaction


@dataclass(frozen=True)
class PreviewedFile:
    """`ACC-R41`: what a file's rows turn into, before anything is stored.

    `rows` is the first twenty rows *of the file*, a refused one in its place, and the counts
    beside them are of every row the file holds: `accepted`, `duplicates` (the rows whose identity
    a *live* row of this account already has, `ACC-R46`), `restored` (the rows whose identity only
    a row whose delete is in force holds, which the import would bring back, `ACC-R56`) and
    `rejected`.

    `file_account_id` and `file_currency` are what an OFX file says about itself (`ACC-R49`), and
    both are nothing for a CSV, which states neither: the account a CSV goes into is the member's
    choice alone (`ACC-R48`), and its amounts are in the household's currency because nothing in
    the file says otherwise.
    """

    file_name: str
    account_id: str
    rows_in_the_file: int
    rows: tuple[MappedRow | Rejection, ...]
    accepted: int
    duplicates: int
    restored: int
    rejected: tuple[Rejection, ...]
    will_be_stored: int
    file_account_id: str | None = None
    file_currency: str | None = None


@dataclass(frozen=True)
class ImportedFile:
    """`ACC-R47`: what an import did, row by row, and what it stored."""

    file_name: str
    account_id: str
    imported_at: datetime
    imported_by_member_id: str
    rows_in_the_file: int
    imported: tuple[Transaction, ...]
    restored: tuple[RestoredRow, ...]
    duplicates: tuple[DuplicateRow, ...]
    rejected: tuple[Rejection, ...]
    file_account_id: str | None = None
    file_currency: str | None = None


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

        The file is read whole before a row of it is answered, and the duplicate count comes from
        a single read of the rows this account already holds: a preview that promised to store a
        row the import then skipped would be the one lie `ACC-R45`'s "nothing is stored until the
        last step" cannot afford.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        check_file_size(len(content))

        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            require_import_allowed(account)
            mapped = _the_files_rows(self._files, content=content, mapping=mapping)
            check_row_count(mapped.rows_in_the_file)
            return await _the_preview_of(
                repositories, mapped=mapped, account=account, file_name=file_name
            )


class ImportCsvTransactions:
    """`ACC-S37`, `ACC-R47`: the file is stored, and the report says what became of every row."""

    def __init__(
        self, *, database: Database, files: CsvFiles, clock: Clock, insights: TheInsightsRun
    ) -> None:
        self._database = database
        self._files = files
        self._clock = clock
        self._insights = insights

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
        stored, and the writes that follow are one transaction's (`SPD-R26`) — a failure among
        them takes the whole block with it.

        `INS-R09`: once that transaction has committed the engine runs, and it is asked outside the
        block for that reason — a run reads the rows this import just stored through a transaction
        of its own, and an uncommitted row is one no second transaction can see.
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
            imported = await _import_the_rows(
                repositories,
                mapped=mapped,
                account=account,
                viewer=viewer,
                file_name=file_name,
                now=now,
                clock=self._clock,
            )
        await self._insights()
        return imported


class PreviewOfxImport:
    """`ACC-R49`, `ACC-R53`: a file's own statement as it would be, and nothing stored."""

    def __init__(self, *, database: Database, files: OfxFiles) -> None:
        self._database = database
        self._files = files

    async def __call__(
        self, *, viewer: Viewer, account_id: str, file_name: str, content: bytes
    ) -> PreviewedFile:
        """`ACC-R49`, `ACC-R51`, `ACC-R52`: the statement read and its currency checked, nothing
        stored.

        There is no mapping to judge: the account, the currency and the transactions are the
        file's own (`ACC-R49`), and what the member chose is the account it would go into
        (`ACC-R48`). A file that is malformed, that states no account block or that is in another
        currency is refused before a transaction of it is read (`ACC-R51`, `ACC-R52`).
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        check_file_size(len(content))

        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            require_import_allowed(account)
            statement, mapped = _the_statements_rows(self._files, content=content)
            check_row_count(mapped.rows_in_the_file)
            return await _the_preview_of(
                repositories,
                mapped=mapped,
                account=account,
                file_name=file_name,
                file_account_id=statement.account_id,
                file_currency=statement.currency,
            )


class ImportOfxTransactions:
    """`ACC-S47` to `ACC-S50`: the statement is stored, and the report says what became of it."""

    def __init__(
        self, *, database: Database, files: OfxFiles, clock: Clock, insights: TheInsightsRun
    ) -> None:
        self._database = database
        self._files = files
        self._clock = clock
        self._insights = insights

    async def __call__(
        self, *, viewer: Viewer, account_id: str, file_name: str, content: bytes
    ) -> ImportedFile:
        """`ACC-R49` to `ACC-R53`: every accepted transaction stored, or none of them.

        The order is the CSV import's, because `ACC-R53` says it is: the file is read and its
        statement checked (`ACC-R51`, `ACC-R52`), its transactions are mapped and counted
        (`ACC-R44`), and only then is the first row written — so a file that cannot be read to its
        end, or whose amounts are in another currency, is refused with nothing stored at all.

        `INS-R09`: the engine is asked once the block below has committed, for the reason the CSV
        import records — a run reads what was just stored, and only a committed row is there to
        read.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        check_file_size(len(content))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            require_import_allowed(account)
            statement, mapped = _the_statements_rows(self._files, content=content)
            check_row_count(mapped.rows_in_the_file)
            imported = await _import_the_rows(
                repositories,
                mapped=mapped,
                account=account,
                viewer=viewer,
                file_name=file_name,
                now=now,
                clock=self._clock,
                file_account_id=statement.account_id,
                file_currency=statement.currency,
            )
        await self._insights()
        return imported


async def _store_the_rows(
    repositories: Repositories,
    *,
    mapped: MappedFile,
    account: Account,
    viewer: Viewer,
    file_name: str,
    now: datetime,
    clock: Clock,
) -> tuple[list[Transaction], tuple[RestoredRow, ...], tuple[DuplicateRow, ...]]:
    """`ACC-R45` to `ACC-R47`: store the accepted rows, bring the deleted ones back, and say which.

    Three things can become of a file's line, and the identity read decides which in one batched
    query. A line whose identity a **live** row holds is a duplicate (`ACC-R46`). A line whose
    identity only a row **whose delete is in force** holds is restored: the import lifts the mark
    and keeps every other value (`ACC-R56`), which is the undo's own function (`restored`) written
    the way every other change is, inside this import's one transaction (`ACC-R45`). A line the
    account holds neither way is stored by `store`, whose answer stands for the within-file
    duplicate and the racer too (`ACC-R25`) — a line it turns away is read once more afterwards so
    the report can name the row it already is, and that is nothing in the one case only a race can
    make.

    The rows this act makes live — the stored ones and the restored ones alike — are given to the
    bills area in the act's own transaction (`BIL-R25`), once for the file rather than once per row,
    because a match is decided over what is open and a row's own order cannot matter (`BIL-R24`). A
    row the account already had live pays nothing: it was given to the matcher when it was first
    stored.
    """
    stored: list[Transaction] = []
    restored_rows: list[RestoredRow] = []
    duplicates: list[DuplicateRow] = []
    refused: list[MappedRow] = []
    held_earlier = await _the_rows_already_stored(
        repositories, account_id=account.id, rows=mapped.accepted
    )
    for row in mapped.accepted:
        held = held_earlier.get(row.line)
        if held is not None:
            if held.is_deleted:
                # `ACC-R56`: the row is here and this file is the act that made it, so the mark goes
                # and every other value stays — exactly `ACC-R20`'s undo.
                back = restored(held)
                await repositories.transactions.save(back)
                restored_rows.append(
                    RestoredRow(
                        line=row.line, as_the_file_reads=row.as_the_file_reads, restored=back
                    )
                )
            else:
                duplicates.append(
                    DuplicateRow(
                        line=row.line,
                        as_the_file_reads=row.as_the_file_reads,
                        already_stored=held,
                    )
                )
            continue
        made = await _the_transaction(
            row,
            repositories=repositories,
            account=account,
            viewer=viewer,
            file_name=file_name,
            now=now,
            clock=clock,
        )
        if await repositories.transactions.store(made):
            stored.append(made)
        else:
            refused.append(row)
    # The lines `store` turned away are duplicates too — a within-file duplicate, or a racer — and
    # the row each already is is read once now, so the report names what stopped it.
    turned_away = await _the_rows_already_stored(repositories, account_id=account.id, rows=refused)
    duplicates.extend(
        DuplicateRow(
            line=row.line,
            as_the_file_reads=row.as_the_file_reads,
            already_stored=turned_away.get(row.line),
        )
        for row in refused
    )
    await repositories.bill_matching.match(
        [matchable_row_of(one) for one in (*stored, *(row.restored for row in restored_rows))],
        household_id=viewer.household_id,
    )
    return (
        stored,
        tuple(restored_rows),
        tuple(sorted(duplicates, key=lambda duplicate: duplicate.line)),
    )


def _the_files_rows(files: CsvFiles, *, content: bytes, mapping: ColumnMapping) -> MappedFile:
    """`ACC-R39` to `ACC-R43`: the file read, its mapping judged, and every row mapped or refused.

    One helper for the preview and the import, so the same bytes and the same mapping cannot be
    read two ways: the reader hands over the file's own rows and its header (`ACC-R45`), the
    mapping is judged against that header (`ACC-R39`), and only then is a row read (`ACC-R40`,
    `ACC-R42`).
    """
    file = files.read(content)
    return map_rows(file, columns=the_columns_of(mapping, header=file.header))


def _the_statements_rows(files: OfxFiles, *, content: bytes) -> tuple[OfxStatement, MappedFile]:
    """`ACC-R49` to `ACC-R53`: the statement read, its currency checked, and every row mapped.

    One helper for the preview and the import, as `_the_files_rows` is for a CSV: the reader hands
    over the file's own elements, the statement is read from them (`ACC-R49`), the currency it
    states is checked against the household's (`ACC-R51`), and only then is a transaction read
    (`ACC-R42`, `ACC-R43`). `ACC-R52` is answered inside the two of those, so a file that is
    malformed or that states no account block never reaches a row. The row count is the caller's,
    because `ACC-R44`'s limit is checked by both acts and named by whichever refuses.
    """
    statement = require_the_households_currency(the_statement_of(files.read(content)))
    return statement, map_transactions(statement)


async def _the_preview_of(
    repositories: Repositories,
    *,
    mapped: MappedFile,
    account: Account,
    file_name: str,
    file_account_id: str | None = None,
    file_currency: str | None = None,
) -> PreviewedFile:
    """`ACC-R41` with `ACC-R46`: the first twenty rows, the counts, and what would be stored.

    Both imports answer through here, so what a preview counts cannot differ between a CSV and an
    OFX file: one read of the rows the account already holds, over both identities (`ACC-R46`),
    says which lines are duplicates of a *live* row and which are rows a file would bring back
    (`ACC-R56`), and `will_be_stored` is the number the import will make present — the figure
    `ACC-R45`'s all-or-nothing promise is made visible by before it is applied.
    """
    accepted = mapped.accepted
    held = await _the_rows_already_stored(repositories, account_id=account.id, rows=accepted)
    duplicates = [row for row in held.values() if not row.is_deleted]
    restorable = [row for row in held.values() if row.is_deleted]
    return PreviewedFile(
        file_name=file_name,
        account_id=account.id,
        rows_in_the_file=mapped.rows_in_the_file,
        rows=the_rows_to_show(mapped.rows),
        accepted=len(accepted),
        duplicates=len(duplicates),
        restored=len(restorable),
        rejected=mapped.rejected,
        will_be_stored=len(accepted) - len(duplicates),
        file_account_id=file_account_id,
        file_currency=file_currency,
    )


async def _import_the_rows(
    repositories: Repositories,
    *,
    mapped: MappedFile,
    account: Account,
    viewer: Viewer,
    file_name: str,
    now: datetime,
    clock: Clock,
    file_account_id: str | None = None,
    file_currency: str | None = None,
) -> ImportedFile:
    """`ACC-R45` to `ACC-R48`: the accepted rows are stored, and the report `ACC-R47` ends with.

    The writes are one transaction's (`SPD-R26`) and the file was read whole before the first of
    them, so `ACC-R45`'s all-or-nothing rule holds without a rollback to explain, and the trail's
    one act (`SPD-R28`) is written inside the same block — an import is recorded exactly when it
    happened, and a failure among the writes takes the record with it.
    """
    stored, restored_rows, duplicates = await _store_the_rows(
        repositories,
        mapped=mapped,
        account=account,
        viewer=viewer,
        file_name=file_name,
        now=now,
        clock=clock,
    )
    await repositories.audit.record(
        id=new_id(clock),
        household_id=viewer.household_id,
        acting_member_id=viewer.member_id,
        kind=IMPORT_COMPLETED_KIND,
        at=now,
        details=import_details(
            file_name=file_name,
            account_id=account.id,
            rows_in_the_file=mapped.rows_in_the_file,
            imported=len(stored),
            restored=len(restored_rows),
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
        restored=restored_rows,
        duplicates=duplicates,
        rejected=mapped.rejected,
        file_account_id=file_account_id,
        file_currency=file_currency,
    )


async def _the_transaction(
    row: MappedRow,
    *,
    repositories: Repositories,
    account: Account,
    viewer: Viewer,
    file_name: str,
    now: datetime,
    clock: Clock,
) -> Transaction:
    """`ACC-R18` with `ACC-R48`, and `CAT-R16`: the row a file's row becomes, category and all.

    The row is made by the same rule a manual one is (`new_transaction`), so its identity — the
    source id `ACC-R49` read out of a `FITID` where there was one, and otherwise the fingerprint
    of `ACC-R24` — is the one rule's, and its origin is `IMPORT` from the first moment: what a
    source gave this row is exactly what `ACC-R21` then keeps a member from changing.

    A file's rows carry no category at all (`ACC-R39` maps no category column for a CSV, and an
    OFX transaction has none), so every one of them is a row `CAT-R16` applies a rule to — and the
    category a rule gives it is asked for before the row is made, so what the store writes is the
    row the engine decided on. The fingerprint is the same whether a rule matched or not, because
    `ACC-R24` names a row by four facts and a category is not one of them. A category that came
    from a rule says so (`CAT-R36`): no member chose it, so a later application of another rule
    may change it (`CAT-R22`).
    """
    decided = await repositories.rules.category_for(
        household_id=viewer.household_id,
        account_id=account.id,
        description=row.description,
        payee=row.payee,
        amount=row.amount,
    )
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
        category_id=decided,
        category_source=None if decided is None else CategorySource.RULE,
        source_id=row.source_id,
        import_file_name=file_name,
        imported_by_member_id=viewer.member_id,
    )


def _the_identity_of(row: MappedRow, *, account_id: str) -> str:
    """`ACC-R24`, `ACC-R25`: the fingerprint a row of a file would be stored under.

    The function `new_transaction` itself calls, with the same four facts, so a preview's
    duplicate is the import's duplicate and no second rule is involved. It is the identity of
    every row a source gave no id: a CSV row always (`ACC-R39` maps no source column) and an OFX
    transaction whose file wrote no `FITID` (`ACC-R49`).
    """
    return fingerprint_of(
        account_id=account_id,
        posted_date=row.posted_date,
        amount=row.amount,
        description=row.description,
    )


async def _the_rows_already_stored(
    repositories: Repositories, *, account_id: str, rows: Sequence[MappedRow]
) -> Mapping[int, Transaction]:
    """`ACC-R25`, `ACC-R46`: which of these rows the account holds, by the line they came from.

    Both identities are asked, one read each: the source id a file gave a row (`ACC-R49`) and the
    fingerprint every other row is identified by. A row whose account already holds its
    fingerprint is a duplicate even when its source id is new, which is `ACC-R46`'s first half —
    the same transaction imported once as a CSV row and once as an OFX one is one row. The answer
    is keyed by the line, so a preview counts the rows it would skip and a report names the row
    each already is.

    The row comes back whatever its delete, because the two reads this is made of ask for the
    identity and not for the delete: `Transaction.is_deleted` is what tells a caller whether the
    row a line holds is a **live** one (a duplicate to skip, `ACC-R46`) or one **whose delete is in
    force** (a row the file would bring back, `ACC-R56`). Every other read leaves a deleted row out
    (`ACC-R20`), and a caller that wants to see one asks here.
    """
    if not rows:
        return {}
    fingerprints = [_the_identity_of(row, account_id=account_id) for row in rows]
    by_source_id = await repositories.transactions.stored_by_source_id(
        account_id=account_id,
        source_ids=[row.source_id for row in rows if row.source_id is not None],
    )
    by_fingerprint = await repositories.transactions.stored_by_fingerprint(
        account_id=account_id, fingerprints=fingerprints
    )
    found: dict[int, Transaction] = {}
    for row, fingerprint in zip(rows, fingerprints, strict=True):
        by_the_id = None if row.source_id is None else by_source_id.get(row.source_id)
        stored = by_the_id if by_the_id is not None else by_fingerprint.get(fingerprint)
        if stored is not None:
            found[row.line] = stored
    return found


def import_details(
    *,
    file_name: str,
    account_id: str,
    rows_in_the_file: int,
    imported: int,
    restored: int,
    duplicates: int,
    rejected: int,
) -> Mapping[str, object]:
    """`SPD-R28` with `IDN-R51`: what the trail keeps of an import — the act's counts, and no rows.

    The rows are not in it and do not need to be: each stored row survives with the file's own
    name on it (`ACC-R48`), so the record says that an import happened, which file it was, and how
    the file turned out, rather than holding a second copy of a file that may be twenty thousand
    rows long.
    """
    return {
        "file_name": file_name,
        "account_id": account_id,
        "rows_in_the_file": rows_in_the_file,
        "imported": imported,
        "restored": restored,
        "duplicates": duplicates,
        "rejected": rejected,
    }
