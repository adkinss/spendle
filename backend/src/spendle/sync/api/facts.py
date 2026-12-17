"""What a response says about a connection (`SYN-R07`, `SYN-R11`, `SYN-R30`), and about the accounts
its bank reported (`SYN-R14` to `SYN-R20`). Two things about a connection, and neither is the
credential: the facts of `SYN-R07` — the name, the state, the times — and the state's own sentence,
which `SYN-R30` asks for in words and `SYN-R31` asks to be the thing a screen shows rather than a
colour. A response names which bank answered and holds no part of the secret — not the Access URL,
not its password, not the token that was pasted (`SYN-R11`, `SPD-R30`). The shape is
`accounts/api/facts.py`'s: the thing the act made, under the name of the thing. The reported
accounts are the same shape. What the source said about an account is here as the source said it,
and what an Owner decided about it is beside it, so the screen draws one row per reported account
rather than joining two resources to draw its table.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from pydantic import BaseModel

from spendle.sync.application.claim import Claim
from spendle.sync.application.importing import ImportedFile, PreviewedFile
from spendle.sync.application.mapping import ReportedAccountsView, ReportedAccountView
from spendle.sync.domain.connections import Connection
from spendle.sync.domain.mapping import why_not_mappable
from spendle.sync.domain.runs import SyncRun
from spendle.sync.domain.schedule import next_sync_allowed_at
from spendle.sync.domain.states import the_meaning_of


class ConnectionFacts(BaseModel):
    """`SYN-R07`, `SYN-R30`: one connection's facts, with the state said in words. `state_text` is
    the state's meaning — `SYN-R30`'s words for SimpleFIN and `PPL-R19`'s for PayPal, chosen by
    `sync.domain.states.the_meaning_of` — rather than a second copy of it: the screen prints this
    string, and `SYN-R31`'s "text and not colour alone" is satisfied by its being here at all. Every
    instant is text, as `accounts/api/facts.py` renders one (`SPD-R05`), so a response is JSON
    without a serialiser being told about `datetime`.

    `created_by_member_id` is `SYN-R07`'s "the member who created it", which the approved
    Connections screen prints as the card's own line ("Created 3 Nov 2026 by Sam"). Slice 3.9 adds
    it: the column has been stored since 3.4 and the audit record has carried it all along, but no
    response did, so the fact the rule names had nowhere to be read.
    """

    id: str
    name: str
    #: `SYN-R53`: the service the connection was made with, which is part of the facts every read
    #: answers with. It is the code a client branches on; the word a screen names it with is the
    #: screen's own (`SYN-R54`, `SYN-R55`).
    service: str
    #: `SYN-R58`: the way it reads, which is what tells one row's third act from another's — Sync
    #: now for a connection by sync, Import file for one by file (`SYN-R54`). The approved page
    #: prints the word *by sync* or *by file* beside the service.
    way: str
    state: str
    state_text: str
    created_by_member_id: str
    created_at: str
    last_successful_sync_at: str | None
    last_attempt_at: str | None
    last_attempt_outcome: str | None


class ClaimFacts(BaseModel):
    """`SYN-R04`, `SYN-R11`: the claim address as it may be written down, and what it made."""

    claim_address: str
    connection: ConnectionFacts


class MadeClaimFacts(BaseModel):
    """`SYN-R04`: the answer to a claim, which is what that claim came to."""

    claim: ClaimFacts


class MadeConnectionFacts(BaseModel):
    """`SYN-R07`: the answer to an act on one connection, which is that connection."""

    connection: ConnectionFacts


class DisconnectedFacts(MadeConnectionFacts):
    """`SYN-R12`, `PLD-R20`: a disconnect's answer: the connection, and what became of its Item.

    `item_removal` is nothing for every service but Plaid. For Plaid it is `REMOVED`, or
    `NOT_REMOVED` when `/item/remove` failed and the Item can still show in Plaid's Dashboard,
    which the page says.
    """

    item_removal: str | None = None


class AbandonedFacts(BaseModel):
    """`SYN-R08`, `PLD-R20`: an abandon's answer when it has one: what became of a Plaid Item."""

    item_removal: str


class ConnectionsFacts(BaseModel):
    """`SYN-R07`: the household's connections, as a list."""

    connections: list[ConnectionFacts]


def connection_facts(connection: Connection) -> ConnectionFacts:
    """One connection, as a response carries it."""
    return ConnectionFacts(
        id=connection.id,
        name=connection.name,
        service=connection.service.value,
        way=connection.way.value,
        state=connection.state.value,
        state_text=the_meaning_of(
            service=connection.service,
            state=connection.state,
            outcome=connection.last_attempt_outcome,
        ),
        created_by_member_id=connection.created_by_member_id,
        created_at=connection.created_at.isoformat(),
        last_successful_sync_at=_instant(connection.last_successful_sync_at),
        last_attempt_at=_instant(connection.last_attempt_at),
        last_attempt_outcome=(
            None
            if connection.last_attempt_outcome is None
            else connection.last_attempt_outcome.value
        ),
    )


def claim_facts(claim: Claim) -> ClaimFacts:
    """One claim, as a response carries it."""
    return ClaimFacts(
        claim_address=claim.claim_address, connection=connection_facts(claim.connection)
    )


def _instant(value: datetime | None) -> str | None:
    """An instant as the client reads it, or nothing when there is none (`SYN-R07`)."""
    return None if value is None else value.isoformat()


class TwinFacts(BaseModel):
    """`SYN-R19`, `SYN-S63`: the other connection that feeds an account this one looks like."""

    connection_id: str
    connection_name: str
    owner_member_id: str
    owner_name: str
    reported_account_id: str


class ExistingAccountFacts(BaseModel):
    """`SYN-R60`: an account the mapping form offers beside *a new account*."""

    id: str
    name: str
    type: str
    newest_posted_date: str | None


class ReportedAccountFacts(BaseModel):
    """`SYN-R14`, `R15`, `R19`, `R45`: one reported account as a response carries it. Every fact the
    rules name is here and nothing derived is left out: the state is what the Owner decided
    (`SYN-R15`), `spendle_account_id` is the account it feeds, `duplicate_of_connection_id` is
    `SYN-R19`'s "reported to the Owner as a duplicate", and `no_longer_reported` is `SYN-R45`'s
    mark, read from the two times rather than stored as a state of its own.
    """

    id: str
    source_account_id: str
    conn_id: str
    name: str
    currency: str
    state: str
    spendle_account_id: str | None
    reported_at: str
    no_longer_reported: bool
    duplicate_of_connection_id: str | None
    institution: str | None
    mask: str | None
    kind: str | None
    subtype: str | None
    not_mappable_because: str | None
    twin: TwinFacts | None
    switch_over_date: str | None
    switched_from_connection_id: str | None


class ReportedAccountCounts(BaseModel):
    """`SYN-R14`, `R15`, `R19`: the five counts the Map accounts screen totals."""

    reported: int
    mapped: int
    ignored: int
    not_tracked: int
    duplicates: int


class ReportedAccountsFacts(BaseModel):
    """`SYN-R14`: one connection's reported accounts, as the screen reads them. `reported_by` is the
    connection's own name, which is what the screen's "Reported by" column says: a row's institution
    is the connection it arrived through, and a second connection reporting the same source account
    is a second row (`SYN-R19`).
    """

    connection_id: str
    reported_by: str
    last_reported_at: str | None
    counts: ReportedAccountCounts
    accounts: list[ReportedAccountFacts]
    existing_accounts: list[ExistingAccountFacts]


class MadeReportedAccountFacts(BaseModel):
    """`SYN-R15`, `R16`, `R20`: the answer to an act on one reported account, which is that row."""

    reported_account: ReportedAccountFacts


class RunFacts(BaseModel):
    """`SYN-R47`, `SYN-R49`: what one run did — its two times, its outcome and its five counts.

    Every count is named as `SYN-R47` names it, and the run's own sentence is here — the source's
    about a failure, and what a success did not store (`PPL-R16`) or imported (`PPL-R23`), which is
    the column the approved run history heads *What happened*. Nothing else is: no credential
    (`SYN-R11`) and no transaction description, because a run record explains what happened rather
    than holding a second copy of what was stored.
    """

    id: str
    connection_id: str
    started_at: str
    ended_at: str
    outcome: str
    added: int
    updated: int
    duplicates: int
    rejected: int
    snapshots: int
    changed_at_bank: int
    withdrawn_at_bank: int
    before_the_switch: int
    error_text: str | None


class MadeRunFacts(BaseModel):
    """`SYN-R47`: the answer to a sync, which is the run it made."""

    run: RunFacts


class RunsFacts(BaseModel):
    """`SYN-R48`: one connection's run history, newest first, as `run-history.html` draws it.

    The connection is named in the answer because the screen is a screen *of* a connection: its
    heading is the connection's, and a response that held only a list would make the screen look one
    up to draw its own title. Every run in it is `RunFacts`, which is the same shape a sync answers
    with — so the row a run makes and the row the history shows are one record rather than two.

    `next_manual_sync_allowed_at` is `SYN-R22`'s limit, and it is the server's for the reason
    `SYN-R46` gives: a screen may draw the hour and may not enforce it, and a screen that worked the
    moment out from the newest run would be a second copy of the rule. It is nothing at all for a
    connection that has never synced, because no hour is running yet.
    """

    connection_id: str
    next_manual_sync_allowed_at: str | None
    runs: list[RunFacts]


def runs_facts(connection_id: str, runs: Sequence[SyncRun]) -> RunsFacts:
    """One connection's runs, as a response carries them, with `SYN-R22`'s limit named.

    The limit is the newest run's own start plus the hour the rule holds between two of them
    (`schedule.next_sync_allowed_at`). The newest is `runs[0]`, the read having answered newest
    first, and a list with nothing in it names no limit: a connection that has never synced is not
    inside any hour. A run still in progress is not in this list either (`recent_for` reads the runs
    that ended), and deliberately — a second sync of a connection being synced is `SYN-R27`'s own
    refusal rather than the hour's.
    """
    return RunsFacts(
        connection_id=connection_id,
        next_manual_sync_allowed_at=(
            None if not runs else next_sync_allowed_at(runs[0].started_at).isoformat()
        ),
        runs=[run_facts(run) for run in runs],
    )


def run_facts(run: SyncRun) -> RunFacts:
    """One run, as a response carries it."""
    return RunFacts(
        id=run.id,
        connection_id=run.connection_id,
        started_at=run.started_at.isoformat(),
        ended_at=run.ended_at.isoformat(),
        outcome=run.outcome.value,
        added=run.counts.added,
        updated=run.counts.updated,
        duplicates=run.counts.duplicate,
        rejected=run.counts.rejected,
        snapshots=run.counts.snapshots,
        changed_at_bank=run.counts.changed_at_bank,
        withdrawn_at_bank=run.counts.withdrawn_at_bank,
        before_the_switch=run.counts.before_the_switch,
        error_text=run.error_text,
    )


class ImportPreviewRowFacts(BaseModel):
    """`ACC-R41` with the approved page: one line of a preview, and what Spendle will do with it.

    `what` is the code a client branches on and `will_say` is the sentence a member reads where the
    code has one — a row PayPal has not completed, a row Spendle already holds, a row that could not
    be read. A row that would be stored carries the facts of the row it becomes: its date, its
    description, its payee and its amount, and whether it is the fee row beside its own row
    (`PPL-R14`), which is what the page's last column draws.
    """

    line: int
    what: str
    posted_date: str | None = None
    description: str = ""
    payee: str | None = None
    amount_minor: int | None = None
    will_say: str | None = None
    is_a_fee_row: bool = False


class ImportPreviewFacts(BaseModel):
    """`PPL-R20`, `VNM-R12`, `ACC-R41`: what a file would do, before anything is stored.

    The five counts are the approved pages' own, in their own order, and `will_be_stored` is the
    number the import will store — the figure `ACC-R45`'s all-or-nothing promise is made visible by
    before it is applied. `columns_found` is the file's own header read back, which is the page's
    *Spendle found all the columns that it needs* line (`PPL-R21`).

    `statement_first_day`, `statement_last_day`, `beginning_balance_minor`, `snapshot_balance_minor`
    and `snapshot_balance_date` are `VNM-R10`'s own and are nothing for a PayPal file, which states
    no balance at all: the approved statement page names the month beside the file, draws the two
    balances the statement states around its activity (*Balance on 1 Oct 2026*), and says what
    Spendle will keep of them. The closing balance's day is the month's last day, which is also the
    day the snapshot will carry.
    """

    file_name: str
    connection_id: str
    account_id: str
    columns_found: list[str]
    rows_in_the_file: int
    shown: int
    rows: list[ImportPreviewRowFacts]
    to_add: int
    fee_rows: int
    duplicates: int
    not_completed: int
    rejected: int
    will_be_stored: int
    statement_first_day: str | None = None
    statement_last_day: str | None = None
    beginning_balance_minor: int | None = None
    snapshot_balance_minor: int | None = None
    snapshot_balance_date: str | None = None


class MadeImportPreviewFacts(BaseModel):
    """`PPL-R20`: the answer to reading a file, which is what it would come to."""

    preview: ImportPreviewFacts


class RejectedActivityRowFacts(BaseModel):
    """`PPL-R22`, `ACC-R47`: a row that was not stored, with its line, its reason and its text."""

    line: int
    as_the_file_reads: str
    reason: str


class DuplicateActivityRowFacts(BaseModel):
    """`PPL-R17`, `ACC-R47`: a line this account already holds, and the row it already is.

    `already_stored_id` is nothing in the one case only a race can make: the row that won was
    written between this import's read of the identities and its own write.
    """

    line: int
    as_the_file_reads: str
    already_stored_id: str | None


class ImportReportFacts(BaseModel):
    """`PPL-R20`, `VNM-R12`, `ACC-R47`: what an import did, line by line, and the run it recorded.

    The report is the answer to the import rather than a route a client reads afterwards: `ACC-R47`
    ends an import with it, and the body of the act is where it belongs. `run` is the record
    `PPL-R23` asks for — the same `RunFacts` a sync answers with, so the row a run makes and the row
    the history shows are one record rather than two.

    `snapshot_balance_minor` and `snapshot_balance_date` are `VNM-R10`'s own and are both nothing
    when no balance was kept — a file that states none, one whose closing balance cannot be read, or
    one with no month to date a snapshot by. The approved page draws its sentence from the pair
    (*Spendle kept $86.15, the balance on 31 Oct 2026, as the balance of …*, or *Spendle kept no
    balance*), which is why the report carries the two facts rather than a sentence of its own.
    """

    file_name: str
    connection_id: str
    account_id: str
    imported_at: str
    imported_by_member_id: str
    rows_in_the_file: int
    imported: int
    fee_rows: int
    duplicates: int
    not_completed: int
    rejected: int
    rejected_rows: list[RejectedActivityRowFacts]
    duplicate_rows: list[DuplicateActivityRowFacts]
    run: RunFacts
    snapshot_balance_minor: int | None = None
    snapshot_balance_date: str | None = None


class MadeImportFacts(BaseModel):
    """`PPL-R20`, `ACC-R47`: the answer to an import, which is the report it ended with."""

    report: ImportReportFacts


def import_preview_facts(previewed: PreviewedFile) -> ImportPreviewFacts:
    """`ACC-R41`, `VNM-R10`: a file's first rows, its counts, and what an import would leave."""
    month = previewed.statement_month
    snapshot = previewed.snapshot
    return ImportPreviewFacts(
        file_name=previewed.file_name,
        connection_id=previewed.connection_id,
        account_id=previewed.account_id,
        columns_found=list(previewed.columns_found),
        rows_in_the_file=previewed.rows_in_the_file,
        shown=len(previewed.rows),
        rows=[
            ImportPreviewRowFacts(
                line=row.line,
                what=row.what.value,
                posted_date=None if row.posted_date is None else row.posted_date.isoformat(),
                description=row.description,
                payee=row.payee,
                amount_minor=None if row.amount is None else row.amount.minor_units,
                will_say=row.will_say,
                is_a_fee_row=row.is_a_fee_row,
            )
            for row in previewed.rows
        ],
        to_add=previewed.to_add,
        fee_rows=previewed.fee_rows,
        duplicates=previewed.duplicates,
        not_completed=previewed.not_completed,
        rejected=len(previewed.rejected),
        will_be_stored=previewed.will_be_stored,
        statement_first_day=None if month is None else month.first_day.isoformat(),
        statement_last_day=None if month is None else month.last_day.isoformat(),
        beginning_balance_minor=(
            None if previewed.beginning_balance is None else previewed.beginning_balance.minor_units
        ),
        snapshot_balance_minor=None if snapshot is None else snapshot.amount.minor_units,
        snapshot_balance_date=None if snapshot is None else snapshot.balance_date.isoformat(),
    )


def import_report_facts(imported: ImportedFile) -> ImportReportFacts:
    """`ACC-R47`, `VNM-R10`: what an import did, row by row, and the run that recorded it."""
    snapshot = imported.snapshot
    return ImportReportFacts(
        file_name=imported.file_name,
        connection_id=imported.connection_id,
        account_id=imported.account_id,
        imported_at=imported.imported_at.isoformat(),
        imported_by_member_id=imported.imported_by_member_id,
        rows_in_the_file=imported.rows_in_the_file,
        imported=imported.imported,
        fee_rows=imported.fee_rows,
        duplicates=len(imported.duplicates),
        not_completed=imported.not_completed,
        rejected=len(imported.rejected),
        rejected_rows=[
            RejectedActivityRowFacts(
                line=refusal.line,
                as_the_file_reads=refusal.as_the_file_reads,
                reason=refusal.reason,
            )
            for refusal in imported.rejected
        ],
        duplicate_rows=[
            DuplicateActivityRowFacts(
                line=duplicate.line,
                as_the_file_reads=duplicate.as_the_file_reads,
                already_stored_id=duplicate.already_stored_id,
            )
            for duplicate in imported.duplicates
        ],
        run=run_facts(imported.run),
        snapshot_balance_minor=None if snapshot is None else snapshot.amount.minor_units,
        snapshot_balance_date=None if snapshot is None else snapshot.balance_date.isoformat(),
    )


def reported_account_facts(view: ReportedAccountView) -> ReportedAccountFacts:
    """One reported account, as a response carries it."""
    return ReportedAccountFacts(
        id=view.account.id,
        source_account_id=view.account.source_account_id,
        conn_id=view.account.conn_id,
        name=view.account.name,
        currency=view.account.currency,
        state=view.account.state.value,
        spendle_account_id=view.account.spendle_account_id,
        reported_at=view.account.reported_at.isoformat(),
        no_longer_reported=view.no_longer_reported,
        duplicate_of_connection_id=view.duplicate_of_connection_id,
        institution=view.account.institution,
        mask=view.account.mask,
        kind=view.account.kind,
        subtype=view.account.subtype,
        not_mappable_because=why_not_mappable(view.account),
        twin=(
            None
            if view.twin is None
            else TwinFacts(
                connection_id=view.twin.connection_id,
                connection_name=view.twin.connection_name,
                owner_member_id=view.twin.owner_member_id,
                owner_name=view.twin.owner_name,
                reported_account_id=view.twin.reported_account_id,
            )
        ),
        switch_over_date=(
            None
            if view.account.switch_over_date is None
            else view.account.switch_over_date.isoformat()
        ),
        switched_from_connection_id=view.account.switched_from_connection_id,
    )


def reported_accounts_facts(view: ReportedAccountsView) -> ReportedAccountsFacts:
    """One connection's reported accounts, as a response carries them."""
    return ReportedAccountsFacts(
        connection_id=view.connection.id,
        reported_by=view.connection.name,
        last_reported_at=_instant(view.last_reported_at),
        counts=ReportedAccountCounts(
            reported=view.counts.reported,
            mapped=view.counts.mapped,
            ignored=view.counts.ignored,
            not_tracked=view.counts.not_tracked,
            duplicates=view.counts.duplicates,
        ),
        accounts=[reported_account_facts(one) for one in view.accounts],
        existing_accounts=[
            ExistingAccountFacts(
                id=one.id,
                name=one.name,
                type=one.type,
                newest_posted_date=(
                    None if one.newest_posted_date is None else one.newest_posted_date.isoformat()
                ),
            )
            for one in view.existing_accounts
        ],
    )
