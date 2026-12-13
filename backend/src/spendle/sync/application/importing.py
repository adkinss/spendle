"""Importing a PayPal activity file: the preview a member checks, and the import that stores it.

`PPL-R20` to `PPL-R23`, and the shape is the accounts area's own import one area over: a file is
read whole and mapped before anything is written, the preview counts what it would do, the import
stores it in one transaction (`ACC-R45`) and answers the report `ACC-R47` ends with, and the run it
records is written inside that same transaction (`SYN-R47`, `PPL-R23`). What a file's rows *are* is
`sync.domain.activity`'s; what is here is the order of the acts and the facts a member reads.

**The account is the connection's own, and it is chosen on Edit.** `PPL-R20` puts a file's rows on
the account the connection's household-currency balance is mapped to, so a connection with nothing
mapped is refused before a row of the file is read — the file has nowhere to go, and that is the
Owner's decision rather than the file's fault.

**One file comes to one set of rows, and both acts read it once.** `the_rows_a_file_comes_to` makes
every row a file comes to — the row and its fee row, `PPL-R14` — and both the preview and the import
count and store *those*, so what a preview promises is what the import writes. That promise is the
whole point of `ACC-R45`'s all-or-nothing rule made visible before it is applied.

**The run is begun and finished in the import's own transaction.** A sync begins its run before it
calls the bank, because the call is long and a second sync must meet the unfinished row (`SYN-R27`);
an import reads a file that is already in memory, so there is no window for a second act to meet,
and a run that failed half-way could never be finished — the row a later sync would then be refused
by (`SyncAlreadyRunning`) would be one nothing could clear. The schema's own rule still holds: one
run per connection at a time, so an import asked for while a sync of the same connection runs is
refused in the same words a second sync is.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.connections import readable_connection
from spendle.sync.application.ports import (
    ActivityFiles,
    Database,
    Repositories,
    RowIdentity,
    TheInsightsRun,
)
from spendle.sync.domain import mapping
from spendle.sync.domain.activity import (
    ALREADY_IN_SPENDLE,
    NOT_COMPLETED,
    ActivityFile,
    FileRow,
    MappedFile,
    Rejection,
    check_file_size,
    check_row_count,
    map_rows,
    the_columns_found,
    the_rows_to_show,
)
from spendle.sync.domain.connections import Connection, require_an_owner
from spendle.sync.domain.errors import NoAccountChosenForTheImport
from spendle.sync.domain.runs import RunCounts, RunInProgress, SyncRun
from spendle.sync.domain.states import AttemptOutcome, ConnectionState
from spendle.sync.domain.storing import (
    SyncedTransaction,
    an_imported_transaction,
    the_fee_row_of_an_import,
)


class WhatSpendleWill(StrEnum):
    """`ACC-R41` with the approved page: what the preview's last column says about one line.

    A code rather than a sentence, because two of the five are one word a screen draws (*Add*, *Add,
    left out of reports*) and three are a sentence this application writes (`will_say` below): the
    code is what a client branches on, and the sentence is what a member reads.
    """

    ADD = "ADD"
    ADD_LEFT_OUT_OF_REPORTS = "ADD_LEFT_OUT_OF_REPORTS"
    SKIP_NOT_COMPLETED = "SKIP_NOT_COMPLETED"
    SKIP_DUPLICATE = "SKIP_DUPLICATE"
    REJECT = "REJECT"


@dataclass(frozen=True)
class RowOfTheFile:
    """`PPL-R14`, `PPL-R23`: one row a file comes to, and the line of the file it came from.

    A row with a fee is two rows, and the second is the fee row (`PPL-R14`); both are made here, so
    a preview's count and the import's write cannot disagree about what a file comes to.
    """

    line: int
    row: SyncedTransaction
    is_a_fee_row: bool = False


@dataclass(frozen=True)
class PreviewRow:
    """`ACC-R41` with the approved page: one line of a preview, and what Spendle will do with it.

    The facts are what the page's own four columns draw — the date, the description and its payee,
    the amount, and what Spendle will do — and `will_say` is the sentence for the three codes that
    have one: a row PayPal has not completed, a row Spendle already holds, and a row that could not
    be read, whose reason names the line's own column.
    """

    line: int
    what: WhatSpendleWill
    posted_date: date | None = None
    description: str = ""
    payee: str | None = None
    amount: Money | None = None
    will_say: str | None = None
    is_a_fee_row: bool = False


@dataclass(frozen=True)
class PreviewedActivity:
    """`PPL-R20`, `ACC-R41`: what a file would do, before anything is stored.

    The five counts are the approved page's own, in its own order: the rows to add, the fee rows
    beside them, the rows Spendle already holds, the rows PayPal has not completed, and the rows
    that
    could not be read. `will_be_stored` is the number the import will store — the figure `ACC-R45`'s
    all-or-nothing promise is made visible by before it is applied.
    """

    file_name: str
    connection_id: str
    account_id: str
    columns_found: tuple[str, ...]
    rows_in_the_file: int
    rows: tuple[PreviewRow, ...]
    to_add: int
    fee_rows: int
    duplicates: int
    not_completed: int
    rejected: tuple[Rejection, ...]
    will_be_stored: int


@dataclass(frozen=True)
class DuplicateRow:
    """`PPL-R17`, `ACC-R47`: a line of a file this account holds, and the row it already is.

    `already_stored_id` is the row the account holds, and it is nothing in the one case only a race
    can make: the row that won was written between this import's read of the identities and its own
    write.
    """

    line: int
    as_the_file_reads: str
    already_stored_id: str | None


@dataclass(frozen=True)
class ImportedActivity:
    """`PPL-R20`, `ACC-R47`: what an import did, line by line, and the run it recorded."""

    file_name: str
    connection_id: str
    account_id: str
    imported_at: datetime
    imported_by_member_id: str
    rows_in_the_file: int
    imported: int
    fee_rows: int
    duplicates: tuple[DuplicateRow, ...]
    not_completed: int
    rejected: tuple[Rejection, ...]
    run: SyncRun


async def the_account_a_file_feeds(repositories: Repositories, *, connection: Connection) -> str:
    """`PPL-R20`: the account a file's rows go to, or the refusal that none is chosen yet.

    A PayPal connection reports one account per balance currency (`PPL-R09`), and a file's rows are
    in the household's currency, so the account they belong to is the reported account in *that*
    currency — mapped, or the file is refused before a row of it is read. A connection by file
    reports that one account as soon as it is made (`PPL-R04`), so the same read serves both ways.
    """
    for reported in await repositories.reported.all_for(connection.id):
        if not mapping.is_the_households_currency(reported.currency):
            continue
        if reported.is_synced and reported.spendle_account_id is not None:
            return reported.spendle_account_id
    raise NoAccountChosenForTheImport()


def the_rows_a_file_comes_to(
    mapped: MappedFile,
    *,
    connection: Connection,
    account_id: str,
    at: datetime,
    clock: Clock,
) -> tuple[RowOfTheFile, ...]:
    """`PPL-R14`, `PPL-R23`: every row a file's rows come to, in the file's own order.

    A row with a fee is two rows — the row and the fee PayPal took — and the fee row is made from
    the row it belongs to, so both are stored by one rule rather than two (`PPL-R14`). A row PayPal
    has not completed is not among them: it is skipped and counted (`PPL-R22`).
    """
    made: list[RowOfTheFile] = []
    for row in mapped.rows_to_store:
        parent = an_imported_transaction(
            id=new_id(clock),
            household_id=connection.household_id,
            account_id=account_id,
            posted_date=row.posted_date,
            amount=row.amount,
            description=row.description,
            source_id=row.source_id,
            at=at,
            payee=row.payee,
            left_out_of_reports=row.left_out_of_reports,
        )
        made.append(RowOfTheFile(line=row.line, row=parent))
        fee_row = the_fee_row_of_an_import(
            id=new_id(clock),
            household_id=connection.household_id,
            account_id=account_id,
            posted_date=row.posted_date,
            fee=row.fee,
            source_id=row.source_id,
            at=at,
        )
        if fee_row is not None:
            made.append(RowOfTheFile(line=row.line, row=fee_row, is_a_fee_row=True))
    return tuple(made)


def the_identity_of(row: SyncedTransaction) -> RowIdentity:
    """`ACC-R25`, `PPL-R17`: one row as the identity read needs it — five plain values.

    The id this import minted for the row is what a duplicate is named by, and the four facts beside
    it are what the accounts area identifies a row by: its source id, its date, its amount and its
    description.
    """
    return (row.id, row.source_id, row.posted_date, row.amount, row.description)


def the_lines_the_account_already_holds(
    rows: Sequence[RowOfTheFile], *, held: Mapping[str, str]
) -> dict[int, str]:
    """`PPL-R17`: the lines of a file the account already holds, keyed by the line.

    A line is judged by the row it is — its own source id, or its fingerprint — rather than by its
    fee row: the pair is stored together (`PPL-R14`), so a row the account holds is a line whose fee
    row it holds too, and a line the account does not hold is both rows to write.
    """
    return {
        one.line: held[one.row.id] for one in rows if not one.is_a_fee_row and one.row.id in held
    }


class PreviewPayPalActivity:
    """`PPL-S22`, `ACC-R41`: a file's first rows as they would be, and nothing stored.

    One read of the rows the account already holds answers the count of duplicates, so a preview
    that promised to store a row the import then skipped is not possible: the same two reads, the
    same mapping and the same rows serve both acts.
    """

    def __init__(self, *, database: Database, files: ActivityFiles, clock: Clock) -> None:
        self._database = database
        self._files = files
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, connection_id: str, file_name: str, content: bytes
    ) -> PreviewedActivity:
        """`PPL-R20` to `PPL-R23`: the rows, their counts, and the lines already in Spendle."""
        require_an_owner(viewer)
        check_file_size(len(content))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            account_id = await the_account_a_file_feeds(repositories, connection=connection)
            file = self._files.read(content)
            mapped = map_rows(file)
            check_row_count(mapped.rows_in_the_file)
            rows = the_rows_a_file_comes_to(
                mapped,
                connection=connection,
                account_id=account_id,
                at=now,
                clock=self._clock,
            )
            held = await repositories.imported.held_of(
                account_id=account_id,
                rows=[the_identity_of(one.row) for one in rows if not one.is_a_fee_row],
            )
        return _the_preview_of(
            mapped,
            rows=rows,
            held=held,
            file=file,
            connection=connection,
            account_id=account_id,
            file_name=file_name,
        )


class ImportPayPalActivity:
    """`PPL-S22`, `ACC-R47`: the file is stored, and the report says what became of every line."""

    def __init__(
        self,
        *,
        database: Database,
        files: ActivityFiles,
        clock: Clock,
        insights: TheInsightsRun,
    ) -> None:
        self._database = database
        self._files = files
        self._clock = clock
        self._insights = insights

    async def __call__(
        self, *, viewer: Viewer, connection_id: str, file_name: str, content: bytes
    ) -> ImportedActivity:
        """`PPL-R20` to `PPL-R23`: every accepted row stored, or none of them, and one run.

        The whole file is read and mapped before the first write, which is what makes `ACC-R45`'s
        all-or-nothing rule hold without a rollback to explain: a file that cannot be read, a file
        over the limits and a connection with no account are all refused before anything is stored,
        and the writes that follow are one transaction's (`SPD-R26`) — the run's own row among them.

        `INS-R09`: once that transaction has committed the engine runs, and it is asked outside the
        block for the reason the accounts area's own import records — a run reads the rows this
        import just stored through a transaction of its own, and an uncommitted row is one no second
        transaction can see.
        """
        require_an_owner(viewer)
        check_file_size(len(content))
        started_at = self._clock.now()

        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            account_id = await the_account_a_file_feeds(repositories, connection=connection)
            file = self._files.read(content)
            mapped = map_rows(file)
            check_row_count(mapped.rows_in_the_file)
            ended_at = self._clock.now()
            rows = the_rows_a_file_comes_to(
                mapped,
                connection=connection,
                account_id=account_id,
                at=ended_at,
                clock=self._clock,
            )
            held = await repositories.imported.held_of(
                account_id=account_id,
                rows=[the_identity_of(one.row) for one in rows if not one.is_a_fee_row],
            )
            already_held = the_lines_the_account_already_holds(rows, held=held)
            imported, fee_rows, duplicates = await _store_the_rows(
                repositories,
                rows=rows,
                as_read={
                    row.line: row.as_the_file_reads
                    for row in mapped.rows
                    if isinstance(row, FileRow)
                },
                already_held=already_held,
                account_id=account_id,
                viewer=viewer,
                file_name=file_name,
            )
            run = await _the_run_of_an_import(
                repositories,
                connection=connection,
                viewer=viewer,
                file_name=file_name,
                mapped=mapped,
                imported=imported,
                fee_rows=fee_rows,
                duplicates=duplicates,
                started_at=started_at,
                ended_at=ended_at,
                clock=self._clock,
            )
        await self._insights()
        return ImportedActivity(
            file_name=file_name,
            connection_id=connection.id,
            account_id=account_id,
            imported_at=ended_at,
            imported_by_member_id=viewer.member_id,
            rows_in_the_file=mapped.rows_in_the_file,
            imported=imported,
            fee_rows=fee_rows,
            duplicates=duplicates,
            not_completed=mapped.not_completed,
            rejected=mapped.rejected,
            run=run,
        )


def _the_preview_of(
    mapped: MappedFile,
    *,
    rows: Sequence[RowOfTheFile],
    held: Mapping[str, str],
    file: ActivityFile,
    connection: Connection,
    account_id: str,
    file_name: str,
) -> PreviewedActivity:
    """`ACC-R41`: the first lines of a file, the five counts, and what would be stored.

    The lines are the file's own order, a refused or skipped line in its place, and a row that would
    be stored brings its fee row with it (`PPL-R14`) — which is why the count of fee rows is read
    from the same rows the import will write rather than counted a second way.
    """
    already_held = the_lines_the_account_already_holds(rows, held=held)
    by_line: dict[int, list[RowOfTheFile]] = {}
    for one in rows:
        by_line.setdefault(one.line, []).append(one)
    lines: list[PreviewRow] = []
    for row in mapped.rows:
        if isinstance(row, Rejection):
            lines.append(
                PreviewRow(
                    line=row.line,
                    what=WhatSpendleWill.REJECT,
                    posted_date=row.posted_date,
                    description=row.description or "",
                    amount=row.amount,
                    will_say=row.reason,
                )
            )
        elif not row.is_completed:
            lines.append(
                PreviewRow(
                    line=row.line,
                    what=WhatSpendleWill.SKIP_NOT_COMPLETED,
                    posted_date=row.posted_date,
                    description=row.description,
                    payee=row.payee,
                    amount=row.amount,
                    will_say=NOT_COMPLETED,
                )
            )
        elif row.line in already_held:
            lines.append(
                PreviewRow(
                    line=row.line,
                    what=WhatSpendleWill.SKIP_DUPLICATE,
                    posted_date=row.posted_date,
                    description=row.description,
                    payee=row.payee,
                    amount=row.amount,
                    will_say=ALREADY_IN_SPENDLE,
                )
            )
        else:
            lines.extend(_a_line_to_add(one) for one in by_line[row.line])
    to_add = len(mapped.rows_to_store) - len(already_held)
    fee_rows = sum(1 for one in rows if one.is_a_fee_row and one.line not in already_held)
    return PreviewedActivity(
        file_name=file_name,
        connection_id=connection.id,
        account_id=account_id,
        columns_found=the_columns_found(file),
        rows_in_the_file=mapped.rows_in_the_file,
        rows=the_rows_to_show(lines),
        to_add=to_add,
        fee_rows=fee_rows,
        duplicates=len(already_held),
        not_completed=mapped.not_completed,
        rejected=mapped.rejected,
        will_be_stored=to_add + fee_rows,
    )


def _a_line_to_add(one: RowOfTheFile) -> PreviewRow:
    """`ACC-R41`, `PPL-R15`: one row the import would store, and what the page's own column says."""
    return PreviewRow(
        line=one.line,
        what=(
            WhatSpendleWill.ADD_LEFT_OUT_OF_REPORTS
            if one.row.left_out_of_reports
            else WhatSpendleWill.ADD
        ),
        posted_date=one.row.posted_date,
        description=one.row.description,
        payee=one.row.payee,
        amount=one.row.amount,
        is_a_fee_row=one.is_a_fee_row,
    )


async def _store_the_rows(
    repositories: Repositories,
    *,
    rows: Sequence[RowOfTheFile],
    as_read: Mapping[int, str],
    already_held: Mapping[int, str],
    account_id: str,
    viewer: Viewer,
    file_name: str,
) -> tuple[int, int, tuple[DuplicateRow, ...]]:
    """`PPL-R23`, `ACC-R45`: the rows a file comes to are stored, and the report counts them.

    A line the account already holds is counted as a duplicate and named, and **its fee row is not
    written either**: the pair is stored together (`PPL-R14`), and a row whose delete is in force
    stays deleted, because `PPL-R23` reads the rules a *sync* stores a row by and a sync never
    rewrites a row (`SYN-R38`, `ACC-R56`'s own last sentence).

    A row the writer turns away is a duplicate too, and the two cases it can be are the accounts
    area's own: a file that lists one row twice, whose second appearance the first write turned
    away, and two imports of one file at once. The lines those rows belong to are read once more
    afterwards — after the writes, so a within-file duplicate is in the answer — and that read names
    the row each already is, except in the one case only a race can make.
    """
    imported = 0
    fee_rows = 0
    duplicate_lines = dict(already_held)
    turned_away: list[RowOfTheFile] = []
    for row in rows:
        if row.line in duplicate_lines:
            continue
        if await _store(repositories, row.row, viewer=viewer, file_name=file_name):
            if row.is_a_fee_row:
                fee_rows += 1
            else:
                imported += 1
        else:
            duplicate_lines[row.line] = ""
            turned_away.append(row)
    if turned_away:
        held_now = await repositories.imported.held_of(
            account_id=account_id,
            rows=[the_identity_of(one.row) for one in turned_away if not one.is_a_fee_row],
        )
        for one in turned_away:
            if not one.is_a_fee_row:
                duplicate_lines[one.line] = held_now.get(one.row.id, "")
    duplicates = tuple(
        DuplicateRow(
            line=line,
            as_the_file_reads=as_read[line],
            already_stored_id=already_stored or None,
        )
        for line, already_stored in sorted(duplicate_lines.items())
    )
    return imported, fee_rows, duplicates


async def _the_run_of_an_import(
    repositories: Repositories,
    *,
    connection: Connection,
    viewer: Viewer,
    file_name: str,
    mapped: MappedFile,
    imported: int,
    fee_rows: int,
    duplicates: Sequence[DuplicateRow],
    started_at: datetime,
    ended_at: datetime,
    clock: Clock,
) -> SyncRun:
    """`SYN-R47`, `PPL-R23`: the run this import is, written as one row with what it did.

    The run is begun and finished here, inside the transaction that stores the rows: an import has
    no call to make, so there is no window for a second act to meet an unfinished row, and the
    record and the rows it counts commit together (`SPD-R26`). What it counts is every row it stored
    — the fee rows among them, because they are rows — the lines it passed over as duplicates, and
    the rows it refused; a row PayPal has not completed is in none of the three, because it is not a
    row Spendle refused (`PPL-R22`).

    **A connection by file has no other kind of success** (`PPL-R23`): a successful import *is* its
    last successful sync, so the time the connection carries moves with it. A connection by sync is
    left exactly as it was — an import reaches no PayPal, and its state and its times are what its
    own calls left.
    """
    begun = RunInProgress(id=new_id(clock), connection_id=connection.id, started_at=started_at)
    await repositories.runs.begin(begun)
    run = SyncRun.succeeded(
        id=begun.id,
        connection_id=connection.id,
        started_at=started_at,
        ended_at=ended_at,
        counts=RunCounts(
            added=imported + fee_rows,
            duplicate=len(duplicates),
            rejected=len(mapped.rejected),
        ),
        error_text=the_sentence_about_an_import(
            file_name=file_name,
            member_name=await repositories.members.display_name_of(viewer.member_id),
        ),
    )
    await repositories.runs.finish(run)
    if not connection.reads_by_sync:
        await repositories.connections.save_attempt(
            connection.id,
            at=ended_at,
            outcome=AttemptOutcome.SUCCEEDED,
            state=ConnectionState.ACTIVE,
        )
    return run


def the_sentence_about_an_import(*, file_name: str, member_name: str) -> str:
    """`PPL-R23`, `SYN-R47`: what a run's record says an import was, in the approved page's words.

    The run history draws it as *Imported Download.CSV by Sam.*
    (`docs/mocks/phase-23-paypal/view-paypal.html`), which is the column the rule heads *What
    happened* — the record's one place for words (`SYN-R49`). The name is the importing member's,
    read at the moment the run is written.
    """
    return f"Imported {file_name} by {member_name}."


async def _store(
    repositories: Repositories, row: SyncedTransaction, *, viewer: Viewer, file_name: str
) -> bool:
    """`PPL-R23`, `ACC-R48`: one row, written with the file's name and the member who imported it.

    The port takes plain values rather than this area's record (`PLAN.md` §3), so the row is handed
    over fact by fact — which is also what makes the two areas' readings of a row independent.
    """
    return await repositories.imported.store(
        id=row.id,
        household_id=row.household_id,
        account_id=row.account_id,
        posted_date=row.posted_date,
        amount=row.amount,
        description=row.description,
        source_id=row.source_id,
        at=row.at,
        file_name=file_name,
        member_id=viewer.member_id,
        payee=row.payee,
        left_out_of_reports=row.left_out_of_reports,
    )
