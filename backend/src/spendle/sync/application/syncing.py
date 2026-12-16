"""The sync itself: `SYN-R21` to `SYN-R28`, `SYN-R34` to `SYN-R45` and `SYN-R47`, as one act.

One sync of one connection, in three steps, and the order is the whole of the design. **Read** the
connection, its state and its window, and read the credential for this call and no other
(`SYN-R09`, `SYN-R12`) — and begin the run, so the sync that is happening is a row the next
request meets (`SYN-R27`); **call** the bank, outside any transaction, with the window of
`SYN-R23` and with `SYN-R42`'s three retries; then **write** everything the answer came to in one
transaction, the run's own end among it, so what a run stored and the record of that run commit
together (`SPD-R26`).

Four decisions are worth naming here, and each is in the slice's note.

- **The window is the household's, and so is every date.** Where the household is comes from
  `Households` rather than from the viewer's own zone, which `IDN-R13` lets a member set to
  something the household does not live in.
- **The whole answer is read before the first write.** Every row that will be stored is made
  first, and an answer whose values cannot be read (`SYN-R43`'s "change nothing") — or one that
  names this connection in its `errlist` (`SYN-R41`) — is therefore a failure that stored nothing
  rather than a half-written run.
- **Only what the Owner has mapped is stored.** The connection's reported rows are read once and
  the `MAPPED` ones — and only those — decide which accounts the answer's rows belong to
  (`SYN-R15`), which is how an ignored account stores nothing and an unmapped one stops syncing
  (`SYN-R16`, `SYN-R20`).
- **A run is one row, written at its start and at its end.** `SYN-R47` asks for a run's two times
  and its outcome, and the row exists from the first of them: what a second sync is refused by is
  the unfinished row, which is the schema's own rule rather than a lock this act keeps
  (`SYN-R27`).

`SYN-R21`'s *schedule* — the hour the day's sync runs at, and which connections a pass owes one —
is `sync.domain.schedule`'s and `sync.application.scheduling`'s, because a daily job is a job
rather than a sync. `SYN-R22`'s hour between requests is this act's, and it is the second thing
read after the state: it holds for a sync a hand started and for one the day's job started, which
is what makes it the protocol's request limit rather than a button's.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.errors import InvalidMoney
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.matching import MatchableRow
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.connections import (
    Attempt,
    attempt_with,
    institution_of,
    the_connection,
    the_plaid_read,
    what_the_source_reported,
)
from spendle.sync.application.ports import (
    BankProvider,
    Database,
    PayPal,
    Plaid,
    Repositories,
    TheInsightsRun,
)
from spendle.sync.application.retrying import Sleeper, attempt_with_retries, wait_for
from spendle.sync.domain import mapping, paypal
from spendle.sync.domain.connections import Connection, require_an_owner
from spendle.sync.domain.errors import (
    ConnectionIsGone,
    ConnectionWaitsForTheOwner,
    FileConnectionCannotSync,
    UnstorableTransaction,
)
from spendle.sync.domain.feeds import is_before_the_switch
from spendle.sync.domain.reported import ReportedSet, ReportedTransaction
from spendle.sync.domain.runs import RunCounts, RunInProgress, RunOutcome, SyncRun
from spendle.sync.domain.schedule import require_an_hour_has_passed
from spendle.sync.domain.services import Service
from spendle.sync.domain.states import AttemptOutcome, may_run, state_after
from spendle.sync.domain.storing import (
    SyncedTransaction,
    a_storable_transaction,
    may_be_stored,
    money_of,
    posted_date_of,
)
from spendle.sync.domain.window import window_for

#: `SYN-R42`: what a run says when it failed and the failure came with no words of its own.
NO_REASON_GIVEN = "the bank's answer could not be read"


@dataclass(frozen=True)
class SyncedAccount:
    """`SYN-R24`, `SYN-R34` to `SYN-R39`: one reported account's rows, as the sync will store them.

    The balance and its date are the account's own report, `taken_at` is the instant the source
    said that balance was for, and the transactions are the rows that will be written into the
    linked account — already parsed, already dated, and already refused if they could not be.
    """

    account_id: str
    #: Nothing when the source stated none (`PLD-R11`): the rows are stored and no snapshot is.
    balance: Money | None
    balance_date: date
    taken_at: datetime
    transactions: tuple[SyncedTransaction, ...] = ()


@dataclass(frozen=True)
class WhatTheAnswerStores:
    """`SYN-R15`, `SYN-R34` to `SYN-R39`, `PPL-R16`: one answer read as the rows it will write.

    Three facts and they travel together, because they are one reading of one answer: the accounts
    and their rows, how many rows the sync refused or passed over, and the sentence the run's record
    carries about what it did not store. The sentence is nothing for a run with nothing to say,
    which is the common case; `PPL-R16`'s rows in another currency are the one reason this version
    has one.
    """

    accounts: tuple[SyncedAccount, ...] = ()
    rejected: int = 0
    sentence: str | None = None
    #: `SYN-R62`: how many rows were dated on or before a feed's switch-over date and so not stored.
    before_the_switch: int = 0


def require_a_sync_may_run(connection: Connection) -> None:
    """`SYN-R26`, `SYN-R12`, `SYN-R54`, `SYN-R58`: whether this connection is one a run reads.

    A removed connection holds no credential at all, so it is refused as gone rather than as
    waiting; a connection that reads files is never read by a run, whatever its state, and is
    refused in the words `SYN-R54` asks for; and the two states that wait for the Owner get the
    state's own sentence back (`SYN-R30`, in the words of the connection's service — `PPL-R19`),
    because what the Owner has to read is what the state means and what to do about it.
    """
    if not connection.is_live:
        raise ConnectionIsGone()
    if not connection.reads_by_sync:
        raise FileConnectionCannotSync(connection.service)
    if not may_run(connection.state):
        raise ConnectionWaitsForTheOwner(
            connection.state,
            service=connection.service,
            outcome=connection.last_attempt_outcome,
        )


def what_the_sync_stores(
    reported: ReportedSet,
    *,
    connection: Connection,
    synced: Mapping[str, mapping.ReportedAccount],
    zone: str,
    at: datetime,
    clock: Clock,
) -> WhatTheAnswerStores:
    """`SYN-R15`, `SYN-R34` to `SYN-R39`, `PPL-R12`, `PPL-R16`: the rows an answer comes to.

    `synced` is the connection's own reported rows keyed by the source's account id, filtered to
    the ones an Owner has mapped — so an account the answer names that is not in it stores
    nothing, which is what `SYN-R15` means by "only mapped accounts are synced". A transaction the
    sync cannot store is counted and passed over rather than failing the run (`SYN-S38`), and the
    answer's balance is read as the same kind of value its transactions are: money, by `SPD-R02`'s
    rule.

    **A PayPal row in another currency is counted before the mapping is read** (`PPL-R16`). Such an
    account can never be mapped — `SYN-R17` refuses it and names the currency — so reading the
    mapping first would pass its rows over in silence, and a member would never learn that their
    EUR balance is not in Spendle at all. The count is of the rows the status filter kept
    (`PPL-R12`: a pending row is not counted), the balance of such an account is not snapshotted,
    and the run's sentence names the currencies it passed over.
    """
    accounts: list[SyncedAccount] = []
    rejected = 0
    before_the_switch = 0
    rejected_for_currency = 0
    other_currencies: list[str] = []
    for answer in reported.accounts:
        if connection.service is Service.PAYPAL and not mapping.is_the_households_currency(
            answer.currency
        ):
            here = sum(1 for one in answer.transactions if may_be_stored(one.status))
            rejected += here
            rejected_for_currency += here
            other_currencies.append(answer.currency)
            continue
        row = synced.get(answer.id)
        if row is None or row.spendle_account_id is None:
            continue
        made, refused, row_currencies = _the_rows_of(
            answer.transactions,
            connection=connection,
            account_id=row.spendle_account_id,
            zone=zone,
            at=at,
            clock=clock,
        )
        # `SYN-R62`: a feed made onto an account that held rows stores nothing dated on or before
        # the newest of them, and counts each such row as before the switch.
        rows = tuple(
            one for one in made if not is_before_the_switch(one.posted_date, row.switch_over_date)
        )
        before_the_switch += len(made) - len(rows)
        rejected += refused
        rejected_for_currency += len(row_currencies)
        other_currencies.extend(row_currencies)
        accounts.append(
            SyncedAccount(
                account_id=row.spendle_account_id,
                balance=money_of(answer.balance) if answer.balance.strip() else None,
                balance_date=posted_date_of(answer.balance_date, zone=zone),
                taken_at=answer.balance_date,
                transactions=rows,
            )
        )
    sentence = (
        None
        if rejected_for_currency == 0
        else paypal.the_sentence_about_other_currencies(
            rows=rejected_for_currency, currencies=list(dict.fromkeys(other_currencies))
        )
    )
    return WhatTheAnswerStores(
        accounts=tuple(accounts),
        rejected=rejected,
        sentence=sentence,
        before_the_switch=before_the_switch,
    )


def the_rows_a_source_gives(
    one: ReportedTransaction, *, connection: Connection
) -> tuple[ReportedTransaction, ...]:
    """`PPL-R14`: the rows one reported transaction is, which is one of them for most sources.

    A PayPal row with a fee is two rows — the row and the fee PayPal took — and the fee row is made
    from the row it belongs to, so both are dated, refused and stored by one rule rather than two.
    Every other source reports one row at a time, which is why this answers a one-item tuple rather
    than nothing at all: the caller's loop is the same for both.
    """
    if connection.service is not Service.PAYPAL:
        return (one,)
    fee_row = paypal.the_fee_row_of(one)
    return (one,) if fee_row is None else (one, fee_row)


def leaves_out_of_reports(one: ReportedTransaction, *, connection: Connection) -> bool:
    """`PPL-R15`, `ACC-R23`: whether the source's own vocabulary keeps this row out of the figures.

    Only PayPal's funding credits are marked (`sync.domain.paypal` holds that rule and its T-code
    groups), and the fee row of such a row is not marked: a fee is money that left the wallet rather
    than the funding of a purchase, so the sign of its own amount is what decides it.
    """
    if connection.service is not Service.PAYPAL:
        return False
    return paypal.leaves_out_of_reports(one)


def _the_rows_of(
    transactions: Sequence[ReportedTransaction],
    *,
    connection: Connection,
    account_id: str,
    zone: str,
    at: datetime,
    clock: Clock,
) -> tuple[tuple[SyncedTransaction, ...], int, list[str]]:
    """`SYN-R36`, `SYN-R37`, `SYN-S38`, `PPL-R12`, `PPL-R14`, `PLD-R15`: one account's rows, how
    many were refused, and the currency of each row refused for it.

    A row is refused rather than raised: an amount of zero (`ACC-R26`), an amount that is not a
    number (`SPD-R02`) and a description of nothing are all counted and passed over, so one bad
    row costs its own row and nothing else in the answer. A row a source named a status for that is
    not one that happened is passed over *without* being counted (`PPL-R12`): a pending or denied
    transaction is not a row Spendle refused, and counting it would make a run's rejections say
    something about the source's own bookkeeping.

    **A row and its fee row are refused together** (`PPL-R14`). The rule is that the pair equals the
    net amount PayPal moved, so storing the gross without the fee would overstate the wallet by the
    fee itself: a fee whose text is not an amount is one refusal, counted once, for the whole pair.
    """
    rows: list[SyncedTransaction] = []
    refused = 0
    other_row_currencies: list[str] = []
    for one in transactions:
        if not may_be_stored(one.status):
            continue
        # `PLD-R15`: a row in a currency other than the household's is counted and passed over, and
        # its currency is named in the run's sentence. Only a service that states a currency for
        # each row reaches this.
        if one.currency is not None and not mapping.is_the_households_currency(one.currency):
            refused += 1
            other_row_currencies.append(one.currency)
            continue
        try:
            made = [
                a_storable_transaction(
                    id=new_id(clock),
                    household_id=connection.household_id,
                    account_id=account_id,
                    reported=part,
                    zone=zone,
                    at=at,
                    left_out_of_reports=leaves_out_of_reports(part, connection=connection),
                )
                for part in the_rows_a_source_gives(one, connection=connection)
            ]
        except (UnstorableTransaction, InvalidMoney):
            refused += 1
            continue
        rows.extend(made)
    return tuple(rows), refused, other_row_currencies


def the_matchable_row(row: SyncedTransaction) -> MatchableRow:
    """`BIL-R22`, `BIL-R25`: one row this run stored, as the matching rule reads it.

    The five facts a match is read from, as this run has them: the row's own id, the account the
    Owner mapped, the day the source's instant became in the household's zone (`SYN-R35`), the
    amount as `Money.parse` read it (`SYN-R36`) and the description exactly as the source wrote it
    — which is the text `BIL-R22` looks a bill's match text for in. `ACC-R23`'s flag is the row's
    own: it is false for every row a source reports except PayPal's funding credits (`PPL-R15`),
    and a member who marks a row afterwards is changing a row rather than this run's record of it.
    """
    return MatchableRow(
        transaction_id=row.id,
        account_id=row.account_id,
        posted_date=row.posted_date,
        amount_minor=row.amount.minor_units,
        description=row.description,
        left_out_of_reports=row.left_out_of_reports,
    )


class SynchroniseConnection:
    """`SYN-S15`, `S19`, `S26`, `S27`, `S31` to `S34`, `S43`, `S44`: one sync, and its record.

    The act is an Owner's (`SYN-R01`), and it answers the run it made, which is the record a
    screen reads the counts from. Nothing here decides a rule: the window is
    `sync.domain.window`'s, what may be stored is `storing`'s, what a run leaves behind is
    `runs`'s, and how many times a bank that did not answer is called is `retrying`'s. The wait
    between those calls is handed in as a `Sleeper`, because it is the clock's own kind of seam
    (`FCT-R03`).
    """

    def __init__(
        self,
        *,
        database: Database,
        provider: BankProvider,
        paypal: PayPal,
        plaid: Plaid,
        clock: Clock,
        sleeper: Sleeper = wait_for,
        insights: TheInsightsRun,
    ) -> None:
        self._database = database
        self._provider = provider
        self._paypal = paypal
        self._plaid = plaid
        self._clock = clock
        self._sleeper = sleeper
        self._insights = insights

    async def __call__(self, *, viewer: Viewer, connection_id: str) -> SyncRun:
        """`SYN-R01`, `SYN-R22`: an Owner starting a sync by hand, or the refusal that stops it."""
        require_an_owner(viewer)
        return await self.synchronise(connection_id=connection_id, household_id=viewer.household_id)

    async def synchronise(self, *, connection_id: str, household_id: str) -> SyncRun:
        """The run this call made, or the refusal of a connection, its state, its hour or a run.

        Two callers reach one act. An Owner reaches it through `__call__`, which is the only part
        of this that is about a role (`SYN-R01`); the day's job reaches it directly, because a
        scheduled run is nobody's act (`SYN-R21`). Everything below the role is the same for both
        — the hour between requests (`SYN-R22`), the state that waits for the Owner (`SYN-R26`),
        the run already going (`SYN-R27`) and the retries (`SYN-R42`) — and the household is what
        scopes the read either way.
        """
        started_at = self._clock.now()

        async with self._database.repositories() as repositories:
            connection = await the_connection(
                repositories, connection_id=connection_id, household_id=household_id
            )
            require_a_sync_may_run(connection)
            zone = await repositories.households.time_zone_of(connection.household_id)
            # `SYN-R22`, `SYN-R46`: the hour is between one connection's runs, and the server is
            # what keeps it — read here, before the run is written, because a refused sync is not
            # a run.
            require_an_hour_has_passed(
                started_at,
                last_run_at=await repositories.runs.last_started_at(connection.id),
                zone=zone,
            )
            window = window_for(
                now=started_at,
                last_successful_sync_at=connection.last_successful_sync_at,
                zone=zone,
            )
            stored = await repositories.connections.access_url(connection.id)
            plaid_read = await the_plaid_read(repositories, connection, pages=True)
            reported_rows = await repositories.reported.all_for(connection.id)
            synced = {row.source_account_id: row for row in reported_rows if row.is_synced}
            # `SYN-R41`: the source's own ids for this connection, which is how an answer's error
            # is read as this connection's rather than as another one's.
            conn_ids = {row.conn_id for row in reported_rows}
            # `SYN-R27`: the run begins here, inside the transaction that read the connection, so
            # a second sync of it is refused by the row this one has just written.
            begun = RunInProgress(
                id=new_id(self._clock), connection_id=connection.id, started_at=started_at
            )
            await repositories.runs.begin(begun)

        attempt = await attempt_with_retries(
            lambda: attempt_with(
                connection,
                stored,
                bank=self._provider,
                paypal=self._paypal,
                plaid=self._plaid,
                plaid_read=plaid_read,
                since=window.since,
                until=window.until,
                now=self._clock.now(),
            ),
            sleeper=self._sleeper,
        )
        ended_at = self._clock.now()
        attempt, what = self._what_to_store(
            attempt,
            connection=connection,
            synced=synced,
            conn_ids=conn_ids,
            zone=zone,
            at=ended_at,
        )

        async with self._database.repositories() as repositories:
            run = await self._record_the_run(
                repositories,
                run_id=begun.id,
                attempt=attempt,
                connection=connection,
                what=what,
                synced=synced,
                started_at=started_at,
                ended_at=ended_at,
            )
            # `SYN-R07`, `SYN-R32`, `SYN-R33`, `SYN-R41`: the attempt and the state it left, which
            # is the state every screen draws this connection in.
            await repositories.connections.save_attempt(
                connection.id,
                at=ended_at,
                outcome=attempt.outcome,
                state=state_after(attempt.outcome),
            )
            # `PLD-R18`: refused keys are the household's, so every Plaid connection it holds is
            # `NEEDS_ATTENTION` with this connection, in the same transaction.
            if attempt.outcome is AttemptOutcome.PLAID_KEYS_REFUSED:
                await repositories.connections.refuse_plaid_keys(
                    connection.household_id, at=ended_at
                )
        # `INS-R09`: the engine runs after a *successful* sync, and it is asked here rather than
        # inside the block above. The run reads the rows this one just stored, through a transaction
        # of its own, and a second transaction cannot see rows the first has not committed — so a
        # call made inside that block would read the household's old data and find nothing. A run
        # that failed, a connection refused and a pass passed over all reached their own return
        # above, so only a success arrives here.
        if run.outcome is RunOutcome.SUCCEEDED:
            await self._insights()
        return run

    def _what_to_store(
        self,
        attempt: Attempt,
        *,
        connection: Connection,
        synced: Mapping[str, mapping.ReportedAccount],
        conn_ids: Collection[str],
        zone: str,
        at: datetime,
    ) -> tuple[Attempt, WhatTheAnswerStores]:
        """`SYN-R41`, `SYN-R43`: the whole answer read, or the failure it turned out to be.

        Two failures are read here, and both of them mean *nothing is written*. An entry in the
        answer's `errlist` that names this connection is `SYN-R41`'s partial failure: it becomes
        its own outcome, with the source's code and text as the run's sentence, and the run stores
        nothing — what a source could not serve is not half a sync, and the rule's other half is
        that another connection's entry changes nothing here at all. An answer whose balances
        cannot be read is `SYN-R43`'s: a balance has no count to be rejected into the way a
        transaction has (`SYN-S38`), so it is read as an unreadable answer rather than as a row to
        pass over.
        """
        if attempt.reported is None:
            return attempt, WhatTheAnswerStores()
        error = attempt.reported.error_about(conn_ids=conn_ids)
        if error is not None:
            return (
                Attempt(outcome=AttemptOutcome.REPORTED_AN_ERROR, problem=error.sentence),
                WhatTheAnswerStores(),
            )
        try:
            what = what_the_sync_stores(
                attempt.reported,
                connection=connection,
                synced=synced,
                zone=zone,
                at=at,
                clock=self._clock,
            )
        except InvalidMoney as unreadable:
            return (
                Attempt(outcome=AttemptOutcome.UNREADABLE, problem=str(unreadable)),
                WhatTheAnswerStores(),
            )
        return attempt, what

    async def _what_the_bank_said_later(
        self,
        repositories: Repositories,
        *,
        attempt: Attempt,
        connection: Connection,
        synced: Mapping[str, mapping.ReportedAccount],
        at: datetime,
    ) -> tuple[int, int]:
        """`PLD-R09`, `PLD-R16`, `ACC-R80`: the cursor kept, and the two counts of the bank's word.

        Only a Plaid read has changes. The new cursor is written in the run's own transaction, so
        what a run stored and where the next one starts commit together (`PLD-R09`). `modified` and
        `removed` are never applied (`SYN-R40`, `SYN-R44`): each id a mapped account holds is
        marked, and counted, and an id Spendle never stored changes nothing and counts nothing
        (`PLD-R13`). `removed` is marked after `modified` so that a row named by both ends
        `WITHDRAWN`.
        """
        changes = attempt.changes
        if changes is None:
            return 0, 0
        await repositories.plaid_items.save_cursor(connection.id, cursor=changes.cursor)
        changed = 0
        withdrawn = 0
        for row in synced.values():
            if row.spendle_account_id is None:
                continue
            changed += await repositories.synced.mark(
                account_id=row.spendle_account_id,
                source_ids=changes.modified,
                mark="CHANGED",
                at=at,
            )
            withdrawn += await repositories.synced.mark(
                account_id=row.spendle_account_id,
                source_ids=changes.removed,
                mark="WITHDRAWN",
                at=at,
            )
        return changed, withdrawn

    async def _record_the_run(
        self,
        repositories: Repositories,
        *,
        run_id: str,
        attempt: Attempt,
        connection: Connection,
        what: WhatTheAnswerStores,
        synced: Mapping[str, mapping.ReportedAccount],
        started_at: datetime,
        ended_at: datetime,
    ) -> SyncRun:
        """`SYN-R38`, `SYN-R47`: the rows, and the run begun above finished with what it did.

        A call that failed completes the run with its end and its sentence and nothing else,
        because there is nothing else to write: `SYN-R44` keeps every stored row exactly as it
        was. A call that succeeded stores what it has and counts what it did as it goes — and
        writes what the source reported down beside them, so `SYN-R45`'s "the source stopped
        reporting this" stays a comparison of two times rather than a state somebody has to
        remember to set.
        """
        if attempt.reported is None:
            run = SyncRun.failed(
                id=run_id,
                connection_id=connection.id,
                started_at=started_at,
                ended_at=ended_at,
                error_text=attempt.problem or NO_REASON_GIVEN,
            )
            await repositories.runs.finish(run)
            return run

        added = 0
        duplicates = 0
        snapshots = 0
        stored: list[MatchableRow] = []
        for account in what.accounts:
            for row in account.transactions:
                # `CAT-R16`: a source's answer carries no category, so every row arriving here is
                # one a rule applies to — and the rule's answer is stored with the row it is
                # about, in this run's own transaction (`SPD-R26`).
                category_id = await repositories.rules.category_for(
                    household_id=row.household_id,
                    account_id=row.account_id,
                    description=row.description,
                    payee=row.payee,
                    amount=row.amount,
                )
                if await repositories.synced.add_transaction(
                    id=row.id,
                    household_id=row.household_id,
                    account_id=row.account_id,
                    posted_date=row.posted_date,
                    amount=row.amount,
                    description=row.description,
                    source_id=row.source_id,
                    at=row.at,
                    payee=row.payee,
                    category_id=category_id,
                    # `PPL-R15`: the funding credit of a purchase is stored out of the figures, and
                    # the flag travels with the row rather than being decided again here.
                    left_out_of_reports=row.left_out_of_reports,
                ):
                    added += 1
                    stored.append(the_matchable_row(row))
                else:
                    duplicates += 1
            if account.balance is None:
                continue
            snapshots += 1
            await repositories.synced.record_balance(
                id=new_id(self._clock),
                account_id=account.account_id,
                balance=account.balance,
                balance_date=account.balance_date,
                taken_at=account.taken_at,
                synced_at=ended_at,
            )
        # `BIL-R25`: a sync is the third way a transaction is created, so the rows this run stored
        # are given to the bills area inside the same transaction as the run's own record — once
        # for the run rather than once per row, because a match is decided over what is open
        # (`BIL-R24`) and the answer cannot depend on the order a source listed its rows in. A row
        # the account already had pays nothing: it was given to the matcher when it was first
        # stored.
        await repositories.bill_matching.match(stored, household_id=connection.household_id)
        changed, withdrawn = await self._what_the_bank_said_later(
            repositories, attempt=attempt, connection=connection, synced=synced, at=ended_at
        )
        await repositories.reported.record(
            connection.id,
            accounts=what_the_source_reported(
                attempt.reported,
                connection_id=connection.id,
                at=ended_at,
                clock=self._clock,
                institution=institution_of(connection),
            ),
        )
        run = SyncRun.succeeded(
            id=run_id,
            connection_id=connection.id,
            started_at=started_at,
            ended_at=ended_at,
            counts=RunCounts(
                added=added,
                updated=0,
                duplicate=duplicates,
                rejected=what.rejected,
                snapshots=snapshots,
                changed_at_bank=changed,
                withdrawn_at_bank=withdrawn,
                before_the_switch=what.before_the_switch,
            ),
            # `PPL-R16`: a success with something to say about what it did not store says it here,
            # which is the record's one place for words (`SYN-R49`). Nothing for most runs.
            error_text=what.sentence or attempt.problem,
        )
        await repositories.runs.finish(run)
        return run
