"""Importing a file a member holds: the preview a member checks, and the import that stores it.

`PPL-R20` to `PPL-R23` for PayPal's activity file and `VNM-R10` to `VNM-R13` for Venmo's statement,
and the shape is the accounts area's own import one area over: a file is read whole and mapped
before anything is written, the preview counts what it would do, the import stores it in one
transaction (`ACC-R45`) and answers the report `ACC-R47` ends with, and the run it records is
written inside that same transaction (`SYN-R47`). **One address and one act serve both services**,
because the file path is one path: which reader and which rules read a file is the *connection's own
service's* business (`the_reading_of`), so a page that says *Import file* or *Import statement*
posts to the same place and the server reads the file that service writes.

**The account is the connection's own, and it is chosen on Edit.** `PPL-R20` puts a file's rows on
the account the connection's household-currency balance is mapped to, so a connection with nothing
mapped is refused before a row of the file is read — the file has nowhere to go, and that is the
Owner's decision rather than the file's fault.

**One file comes to one set of rows, and both acts read it once.** `the_rows_a_file_comes_to` makes
every row a file comes to — the row and its fee row, `PPL-R14` — and both the preview and the import
count and store *those*, so what a preview promises is what the import writes. That promise is the
whole point of `ACC-R45`'s all-or-nothing rule made visible before it is applied.

**A Venmo statement is US dollars and nothing else** (`VNM-R09`): the household's own currency is
read before a row of the file is, so a household whose money is in another currency is refused with
its own currency named rather than having every amount of the statement read as dollars it is not.

**The run is begun and finished in the import's own transaction.** A sync begins its run before it
calls the bank, because the call is long and a second sync must meet the unfinished row (`SYN-R27`);
an import reads a file that is already in memory, so there is no window for a second act to meet,
and a run that failed half-way could never be finished — the row a later sync would then be refused
by (`SyncAlreadyRunning`) would be one nothing could clear. The schema's own rule still holds: one
run per connection at a time, so an import asked for while a sync of the same connection runs is
refused in the same words a second sync is.

**A file refused whole leaves a failed run** (`SYN-R47`'s `FAILED`, `VNM-R13`). The refusal's own
transaction stores nothing at all (`ACC-R45`), and the run is written after that transaction has
rolled back, in one of its own: a member who hands Spendle a file that is not text, cannot be read
to its end, has no column a statement needs, is over the limits or is not in the household's
currency reads *that* in the connection's history — with no counts and the refusal's own sentence —
rather than finding the attempt missing from it. A connection with no mapped account is deliberately
not this case: nothing of the file is read at all, and the refusal is the Owner's decision to make
(`PPL-R20`).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.errors import SpendleError
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.money import Money
from spendle.shared.domain.prose import and_listed
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.connections import readable_connection
from spendle.sync.application.ports import (
    ActivityFiles,
    Database,
    Repositories,
    RowIdentity,
    StatementFiles,
    TheInsightsRun,
)
from spendle.sync.domain import activity, mapping, paypal, statement
from spendle.sync.domain.activity import (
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
from spendle.sync.domain.errors import (
    ActivityFileCannotBeRead,
    ActivityFileHasNoColumns,
    ActivityFileIsNotText,
    ActivityFileIsTooLarge,
    NoAccountChosenForTheImport,
    StatementFileCannotBeRead,
    StatementFileHasNoColumns,
    StatementFileIsNotText,
    StatementIsNotInTheHouseholdsCurrency,
    TooManyActivityRows,
)
from spendle.sync.domain.runs import RunCounts, RunInProgress, SyncRun
from spendle.sync.domain.services import Service
from spendle.sync.domain.statement import (
    MappedStatement,
    StatementRow,
    TheClosingBalance,
    TheMonthOfAStatement,
    check_the_households_currency,
    map_the_statement,
    the_closing_balance_of,
    the_month_of,
)
from spendle.sync.domain.states import AttemptOutcome, ConnectionState
from spendle.sync.domain.storing import (
    SyncedTransaction,
    an_imported_transaction,
    the_fee_row_of_an_import,
)

#: `ACC-R41`, `ACC-R47`: a row either service's file comes to, in the file's own order.
type ARowOfAFile = FileRow | StatementRow
#: `ACC-R47`: a row either service's own rules refused, with the line and the reason a report names.
type ARefusal = Rejection | statement.Rejection
#: `PPL-R22`, `VNM-R04`: a file either service's rules mapped, in the one shape both acts read.
type AMappedFile = MappedFile | MappedStatement
#: `ACC-R45`, `VNM-R12`: the refusals that mean the member's own file cannot be imported, which are
#: the ones that leave a failed run. The nine are named rather than caught by their base class,
#: because what a failed run is *for* is the member's own file: a refusal of anything else — a
#: connection that is gone, a run already in progress — is not a fact about a file, and recording it
#: as one would say the member handed Spendle a bad file. Each service's whole-file refusals are
#: here; each service's *row* refusals are deliberately not, because a row that cannot be read is
#: counted in the report and the rest of the file still imports (`ACC-R43`). A tuple rather than a
#: union, because this is what an `except` clause catches.
A_REFUSED_FILE: tuple[type[SpendleError], ...] = (
    ActivityFileIsNotText,
    ActivityFileCannotBeRead,
    ActivityFileHasNoColumns,
    ActivityFileIsTooLarge,
    TooManyActivityRows,
    StatementFileIsNotText,
    StatementFileCannotBeRead,
    StatementFileHasNoColumns,
    StatementIsNotInTheHouseholdsCurrency,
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
class PreviewedFile:
    """`PPL-R20`, `ACC-R41`: what a file would do, before anything is stored.

    The five counts are the approved pages' own, in their own order: the rows to add, the fee rows
    beside them, the rows Spendle already holds, the rows the file's own service has not completed,
    and the rows that could not be read. `will_be_stored` is the number the import will store — the
    figure `ACC-R45`'s all-or-nothing promise is made visible by before it is applied.

    `statement_month`, `beginning_balance` and `snapshot` are `VNM-R10`'s own facts, and all three
    are nothing for a PayPal file, which states no balance at all: the approved statement page draws
    the month and the two balances the file states around its activity, and what the import will
    store of them is the **closing** one, as the mapped account's snapshot.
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
    rejected: tuple[ARefusal, ...]
    will_be_stored: int
    statement_month: TheMonthOfAStatement | None = None
    beginning_balance: Money | None = None
    snapshot: TheClosingBalance | None = None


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
class ImportedFile:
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
    rejected: tuple[ARefusal, ...]
    run: SyncRun
    #: `VNM-R10`: the balance the import stored for the mapped account, or nothing when the file
    #: states none, states one that cannot be read, or states one with no month to date it by. The
    #: report says which of the three it is by carrying nothing, and the approved page draws its
    #: sentence — *Spendle kept no balance* — from that.
    snapshot: TheClosingBalance | None = None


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
    raise NoAccountChosenForTheImport(connection.service)


@dataclass(frozen=True)
class TheWordsOfAFile:
    """`PPL-R14`, `VNM-R06`, `VNM-R08`, `VNM-R11`: the words a file's own service writes with.

    Every one of these is a sentence or a word a *member reads*, and each service's approved pages
    draw their own: PayPal's preview says *Skip. PayPal has not completed it.* and *Skip. Spendle
    has this row.*, Venmo's says *Skip. Venmo did not complete it.* and *Skip. Spendle has this
    transaction.*, and a fee row is described in the words of the service that took the fee. One
    record rather than four lookups, so a service added later meets the whole set at once.
    """

    not_completed: str
    already_in_spendle: str
    fee_suffix: str
    fee_description: str


#: `PPL-R22`, `VNM-R06`, `VNM-R08`, `VNM-R11`: each service's own words, read where a line of a file
#: is counted or a fee row is written.
THE_WORDS_OF: dict[Service, TheWordsOfAFile] = {
    Service.PAYPAL: TheWordsOfAFile(
        not_completed=activity.NOT_COMPLETED,
        already_in_spendle=activity.ALREADY_IN_SPENDLE,
        fee_suffix=paypal.FEE_SUFFIX,
        fee_description=paypal.THE_FEE_DESCRIPTION,
    ),
    Service.VENMO: TheWordsOfAFile(
        not_completed=statement.NOT_COMPLETED,
        already_in_spendle=statement.ALREADY_IN_SPENDLE,
        fee_suffix=statement.FEE_SUFFIX,
        fee_description=statement.THE_FEE_DESCRIPTION,
    ),
}


@dataclass(frozen=True)
class TheFileRead:
    """`PPL-R21`, `VNM-R04`: one connection's file, read and mapped by its own service's rules.

    `month`, `beginning_balance` and `snapshot` are `VNM-R10`'s own facts and are nothing for
    PayPal's file, which states no balance at all: what a statement carries around its activity is
    carried beside the rows rather than inside them, because the rows' own shape is each service's.
    """

    rows: AMappedFile
    columns_found: tuple[str, ...]
    month: TheMonthOfAStatement | None = None
    beginning_balance: Money | None = None
    snapshot: TheClosingBalance | None = None


class TheReadings:
    """`PPL-R21`, `VNM-R04`: the two file readers, and the rules each one's file is read by.

    A reader is the adapters layer's (`PLAN.md` §3) and the rules are each service's own domain
    module, so what is here is the *choice* between them: `VNM-R01` gives a connection one way in
    and one file, and the service it carries is what says which reader and which rules read what the
    member handed over. Nothing sniffs the file's bytes to guess: a statement handed to a PayPal
    connection is read as an activity file and refused for the columns it has not got, which is the
    honest answer about a file that connection was never going to read.
    """

    def __init__(self, *, activities: ActivityFiles, statements: StatementFiles) -> None:
        self._activities = activities
        self._statements = statements

    def of(self, service: Service, content: bytes) -> TheFileRead:
        """`PPL-R21`, `VNM-R04`: this connection's own file, read and mapped by its own rules."""
        if service is Service.VENMO:
            return self._of_a_statement(content)
        return self._of_an_activity_file(content)

    def _of_an_activity_file(self, content: bytes) -> TheFileRead:
        """`PPL-R21`: PayPal's file, read to its header and mapped by `sync.domain.activity`."""
        file = self._activities.read(content)
        return TheFileRead(
            rows=map_rows(file),
            columns_found=the_columns_found(file),
        )

    def _of_a_statement(self, content: bytes) -> TheFileRead:
        """`VNM-R04`, `VNM-R10`: Venmo's statement, its header found and its balances read."""
        file = self._statements.read(content)
        mapped = map_the_statement(file)
        return TheFileRead(
            rows=mapped,
            columns_found=statement.the_columns_found(file),
            month=the_month_of(mapped),
            beginning_balance=mapped.beginning_balance,
            snapshot=the_closing_balance_of(mapped),
        )


def is_left_out_of_reports(row: ARowOfAFile) -> bool:
    """`PPL-R15`, `VNM-R07`: whether the row's own file says it is left out of every figure.

    PayPal's file names a funding row's event code, and `PPL-R15` leaves such a row out of the
    reports its money would otherwise be counted in. A statement carries no such column and has no
    such rule (`VNM-R07`), so none of its rows is — the question is the *file's* rather than the
    row's, which is why it is asked here: a statement's row holds no such flag at all.
    """
    return isinstance(row, FileRow) and row.left_out_of_reports


def the_rows_a_file_comes_to(
    mapped: AMappedFile,
    *,
    connection: Connection,
    account_id: str,
    at: datetime,
    clock: Clock,
) -> tuple[RowOfTheFile, ...]:
    """`PPL-R14`, `VNM-R08`, `PPL-R23`: every row a file's rows come to, in the file's own order.

    A row with a fee is two rows — the row and the fee the service took — and the fee row is made
    from the row it belongs to, so both are stored by one rule rather than two (`PPL-R14`,
    `VNM-R08`). A row the file's service has not completed is not among them: it is skipped and
    counted (`PPL-R22`, `VNM-R06`).
    """
    made: list[RowOfTheFile] = []
    words = THE_WORDS_OF[connection.service]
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
            left_out_of_reports=is_left_out_of_reports(row),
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
            suffix=words.fee_suffix,
            description=words.fee_description,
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


def _the_lines_as_the_file_reads(rows: AMappedFile) -> dict[int, str]:
    """`ACC-R47`: every line of a file as the file reads it, keyed by its line.

    A refusal is not in the answer: a report names a refused row from the refusal itself, and this
    is what a duplicate's own line is shown as — the record a member compares against the file they
    downloaded.
    """
    return {
        row.line: row.as_the_file_reads
        for row in rows.rows
        if isinstance(row, (FileRow, StatementRow))
    }


class PreviewAFile:
    """`PPL-S22`, `VNM-S14`, `ACC-R41`: a file's first rows as they would be, and nothing stored.

    One read of the rows the account already holds answers the count of duplicates, so a preview
    that promised to store a row the import then skipped is not possible: the same two reads, the
    same reading and the same rows serve both acts — and one act serves both services, because which
    file it is, is the connection's own service's business (`TheReadings`).

    **A preview stores nothing at all, a run among that.** `ACC-R41` makes the preview the check a
    member makes before the act, so a file it refuses is refused in the same words the import
    refuses it in, and only the *import* of that file leaves the failed run its history carries
    (`SYN-R47`).
    """

    def __init__(self, *, database: Database, readings: TheReadings, clock: Clock) -> None:
        self._database = database
        self._readings = readings
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, connection_id: str, file_name: str, content: bytes
    ) -> PreviewedFile:
        """`PPL-R20` to `PPL-R23`: the rows, their counts, and the lines already in Spendle."""
        require_an_owner(viewer)
        check_file_size(len(content))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            await require_the_households_money(repositories, connection=connection)
            account_id = await the_account_a_file_feeds(repositories, connection=connection)
            read = self._readings.of(connection.service, content)
            check_row_count(read.rows.rows_in_the_file)
            rows = the_rows_a_file_comes_to(
                read.rows,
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
            rows=rows,
            held=held,
            read=read,
            connection=connection,
            account_id=account_id,
            file_name=file_name,
        )


class ImportAFile:
    """`PPL-S22`, `VNM-S14`, `ACC-R47`: the file is stored, and the report says what it did."""

    def __init__(
        self,
        *,
        database: Database,
        readings: TheReadings,
        clock: Clock,
        insights: TheInsightsRun,
    ) -> None:
        self._database = database
        self._readings = readings
        self._clock = clock
        self._insights = insights

    async def __call__(
        self, *, viewer: Viewer, connection_id: str, file_name: str, content: bytes
    ) -> ImportedFile:
        """`PPL-R20` to `PPL-R23`, `VNM-R10` to `VNM-R13`: every accepted row stored, or none.

        **A file refused whole leaves a failed run, and that run is written outside the refusal's
        own transaction.** The transaction that read the file rolls back with the refusal —
        `ACC-R45` stores nothing — so the run is begun and finished in one of its own afterwards,
        and the refusal is raised again: the member reads the refusal where they always did, and the
        connection's history carries the attempt rather than leaving it out (`SYN-R47`, `VNM-R13`).

        `INS-R09`: once the storing transaction has committed the engine runs, and it is asked
        outside the block for the reason the accounts area's own import records — a run reads the
        rows this import just stored through a transaction of its own, and an uncommitted row is one
        no second transaction can see.
        """
        require_an_owner(viewer)
        check_file_size(len(content))
        started_at = self._clock.now()
        try:
            imported = await self._the_import(
                viewer=viewer,
                connection_id=connection_id,
                file_name=file_name,
                content=content,
                started_at=started_at,
            )
        except A_REFUSED_FILE as refused:
            await self._record_the_refusal(
                viewer=viewer,
                connection_id=connection_id,
                sentence=refused.message,
                at=self._clock.now(),
            )
            raise
        await self._insights()
        return imported

    async def _the_import(
        self,
        *,
        viewer: Viewer,
        connection_id: str,
        file_name: str,
        content: bytes,
        started_at: datetime,
    ) -> ImportedFile:
        """`PPL-R20` to `PPL-R23`: the whole file read and mapped, then stored in one transaction.

        The whole file is read and mapped before the first write, which is what makes `ACC-R45`'s
        all-or-nothing rule hold without a rollback to explain: a file that cannot be read, a file
        over the limits, a household whose money is not the file's and a connection with no account
        are all refused before anything is stored, and the writes that follow are one transaction's
        (`SPD-R26`) — the run's own row among them.
        """
        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            await require_the_households_money(repositories, connection=connection)
            account_id = await the_account_a_file_feeds(repositories, connection=connection)
            read = self._readings.of(connection.service, content)
            check_row_count(read.rows.rows_in_the_file)
            ended_at = self._clock.now()
            rows = the_rows_a_file_comes_to(
                read.rows,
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
                as_read=_the_lines_as_the_file_reads(read.rows),
                already_held=already_held,
                account_id=account_id,
                viewer=viewer,
                file_name=file_name,
            )
            run = await _the_run_of_an_import(
                repositories,
                connection=connection,
                account_id=account_id,
                viewer=viewer,
                file_name=file_name,
                read=read,
                imported=imported,
                fee_rows=fee_rows,
                duplicates=duplicates,
                started_at=started_at,
                ended_at=ended_at,
                clock=self._clock,
            )
        return ImportedFile(
            file_name=file_name,
            connection_id=connection.id,
            account_id=account_id,
            imported_at=ended_at,
            imported_by_member_id=viewer.member_id,
            rows_in_the_file=read.rows.rows_in_the_file,
            imported=imported,
            fee_rows=fee_rows,
            duplicates=duplicates,
            not_completed=read.rows.not_completed,
            rejected=read.rows.rejected,
            run=run,
            snapshot=read.snapshot,
        )

    async def _record_the_refusal(
        self, *, viewer: Viewer, connection_id: str, sentence: str, at: datetime
    ) -> None:
        """`SYN-R47`, `VNM-R13`, `ACC-R45`: the attempt a refused file was, in its own transaction.

        The counts are the schema's own noughts, because a refusal stores nothing (`SYN-R44`) and
        `SyncRun.failed` takes no counts for that reason; the sentence is the refusal's, which is
        what the member read and what the history's own column shows.

        **The connection's own row is left exactly as it is.** Its attempt and its state are about a
        *call* (`SYN-R07`, `SYN-R32`), and a file refused whole makes none: a connection by file
        carries `ACTIVE` whatever a member hands it, and the approved View page draws its *no
        problems* sentence beside a history holding a failed import. What the failure *is* — the
        run, its outcome and its sentence — is written here, which is where a member reads it.
        """
        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            begun = RunInProgress(
                id=new_id(self._clock), connection_id=connection.id, started_at=at
            )
            await repositories.runs.begin(begun)
            await repositories.runs.finish(
                SyncRun.failed(
                    id=begun.id,
                    connection_id=connection.id,
                    started_at=at,
                    ended_at=at,
                    error_text=sentence,
                )
            )


async def require_the_households_money(
    repositories: Repositories, *, connection: Connection
) -> None:
    """`VNM-R09`, `SPD-R07`: a statement is US dollars, so the household's money has to be.

    Read before a row of the file is, because it is a fact about the household rather than about the
    file: every amount of a statement would be read as dollars, and a household whose money is in
    anything else is refused the import with its own currency named. The household is the identity
    area's row (`IDN-R03`), so it is read through this area's own port (`Households.currency_of`). A
    PayPal file names each row's own currency (`PPL-R16`) and has no such rule, so nothing is asked
    of a PayPal connection.
    """
    if connection.service is Service.VENMO:
        check_the_households_currency(
            await repositories.households.currency_of(connection.household_id)
        )


def _the_preview_of(
    *,
    rows: Sequence[RowOfTheFile],
    held: Mapping[str, str],
    read: TheFileRead,
    connection: Connection,
    account_id: str,
    file_name: str,
) -> PreviewedFile:
    """`ACC-R41`, `VNM-R10`: the first lines of a file, the five counts, and what would be stored.

    The lines are the file's own order, a refused or skipped line in its place, and a row that would
    be stored brings its fee row with it (`PPL-R14`) — which is why the count of fee rows is read
    from the same rows the import will write rather than counted a second way.

    `read` carries what a statement says around its activity as well as its rows (`VNM-R10`): the
    month it covers, the balance it opens with, and the closing balance an import would store as the
    mapped account's snapshot. All three are nothing for a PayPal file, which states no balance at
    all, so the approved statement page's band of balances is drawn from them and a PayPal page
    draws no band.
    """
    mapped = read.rows
    already_held = the_lines_the_account_already_holds(rows, held=held)
    words = THE_WORDS_OF[connection.service]
    by_line: dict[int, list[RowOfTheFile]] = {}
    for one in rows:
        by_line.setdefault(one.line, []).append(one)
    lines: list[PreviewRow] = []
    for row in mapped.rows:
        if isinstance(row, (Rejection, statement.Rejection)):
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
                    will_say=words.not_completed,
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
                    will_say=words.already_in_spendle,
                )
            )
        else:
            lines.extend(_a_line_to_add(one) for one in by_line[row.line])
    to_add = len(mapped.rows_to_store) - len(already_held)
    fee_rows = sum(1 for one in rows if one.is_a_fee_row and one.line not in already_held)
    return PreviewedFile(
        file_name=file_name,
        connection_id=connection.id,
        account_id=account_id,
        columns_found=read.columns_found,
        rows_in_the_file=mapped.rows_in_the_file,
        rows=the_rows_to_show(lines),
        to_add=to_add,
        fee_rows=fee_rows,
        duplicates=len(already_held),
        not_completed=mapped.not_completed,
        rejected=mapped.rejected,
        will_be_stored=to_add + fee_rows,
        statement_month=read.month,
        beginning_balance=read.beginning_balance,
        snapshot=read.snapshot,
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
    account_id: str,
    viewer: Viewer,
    file_name: str,
    read: TheFileRead,
    imported: int,
    fee_rows: int,
    duplicates: Sequence[DuplicateRow],
    started_at: datetime,
    ended_at: datetime,
    clock: Clock,
) -> SyncRun:
    """`SYN-R47`, `PPL-R23`, `VNM-R10`: the run this import is, and the balance it leaves.

    The run is begun and finished here, inside the transaction that stores the rows: an import has
    no call to make, so there is no window for a second act to meet an unfinished row, and the
    record and the rows it counts commit together (`SPD-R26`). What it counts is every row it stored
    — the fee rows among them, because they are rows — the lines it passed over as duplicates, and
    the rows it refused; a row the file's service has not completed is in none of the three, because
    it is not a row Spendle refused (`PPL-R22`, `VNM-R06`).

    **A statement's closing balance is written here too, and is the run's one snapshot**
    (`VNM-R10`): `ACC-R14` dates a snapshot by the balance's own day, so the month's last day is
    what it carries and a second import of the same month writes that day again rather than a
    snapshot beside it. The time it was *taken* is the import's own, because a statement states a
    date and no instant — a day Spendle made up would be a worse answer than the time the member's
    file was read.

    **A connection by file has no other kind of success** (`PPL-R23`, `VNM-R13`): a successful
    import *is* its last successful sync, so the time the connection carries moves with it. A
    connection by sync is left exactly as it was — an import reaches no PayPal, and its state and
    its times are what its own calls left.
    """
    begun = RunInProgress(id=new_id(clock), connection_id=connection.id, started_at=started_at)
    await repositories.runs.begin(begun)
    if read.snapshot is not None:
        await repositories.synced.record_balance(
            id=new_id(clock),
            account_id=account_id,
            balance=read.snapshot.amount,
            balance_date=read.snapshot.balance_date,
            taken_at=ended_at,
            synced_at=ended_at,
        )
    run = SyncRun.succeeded(
        id=begun.id,
        connection_id=connection.id,
        started_at=started_at,
        ended_at=ended_at,
        counts=RunCounts(
            added=imported + fee_rows,
            duplicate=len(duplicates),
            rejected=len(read.rows.rejected),
            snapshots=0 if read.snapshot is None else 1,
        ),
        error_text=the_sentence_about_an_import(
            file_name=file_name,
            member_name=await repositories.members.display_name_of(viewer.member_id),
            rejected=read.rows.rejected,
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


def the_sentence_about_an_import(
    *, file_name: str, member_name: str, rejected: Sequence[ARefusal]
) -> str:
    """`PPL-R23`, `SYN-R47`, `SYN-R49`: what a run's record says an import was, in the approved
    words.

    The approved history draws it member-first and names the rows the import refused
    (`docs/mocks/phase-24-venmo/view-venmo.html`): *Alex imported VenmoStatement_October_2026.csv.
    Spendle rejected 1 row, because the Datetime value 10/14/2026 is not in the form
    2026-10-14T18:30:00.* It is the column the rule heads *What happened* — the record's one place
    for words (`SYN-R49`) — and the member's name is read at the moment the run is written.

    **The clause is the report's own reason, read into this sentence.** A refused row's reason is
    one sentence (`VNM-R07`), the report draws it beside the line it is about (`ACC-R47`), and this
    sentence draws the same words, so the history and the report cannot say different things about
    one row. A reason two refused rows share is named once, and the reasons are listed as English
    lists them (`spendle.shared.domain.prose`). A file whose rows were all stored says nothing
    about refusing, because it refused none.
    """
    sentence = f"{member_name} imported {file_name}."
    if not rejected:
        return sentence
    rows = "1 row" if len(rejected) == 1 else f"{len(rejected)} rows"
    return f"{sentence} Spendle rejected {rows}, because {_the_reasons(rejected)}."


def _the_reasons(rejected: Sequence[ARefusal]) -> str:
    """The reason of every refused row, as the clause the sentence above carries it in.

    A reason is a sentence of the report's own (`VNM-R07`), so its full stop goes — the sentence
    this belongs to carries one — and its first letter is not a sentence's. A reason that is not a
    sentence at all (`NOTHING_READ`, *that row reads as no transaction*) crosses unchanged, which is
    what the two shapes have in common.
    """
    clauses = []
    for one in rejected:
        reason = one.reason
        if reason and reason not in clauses:
            clauses.append(f"{reason[0].lower()}{reason[1:].rstrip('.')}")
    return and_listed(clauses)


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
