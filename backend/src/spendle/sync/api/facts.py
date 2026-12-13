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
from spendle.sync.application.mapping import ReportedAccountsView, ReportedAccountView
from spendle.sync.domain.connections import Connection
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
        error_text=run.error_text,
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
    )
