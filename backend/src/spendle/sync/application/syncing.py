"""The sync itself: `SYN-R21` to `SYN-R28`, `SYN-R34` to `SYN-R40` and `SYN-R47`, as one act.

One sync of one connection, in three steps, and the order is the whole of the design. **Read** the
connection, its state and its window, and read the credential for this call and no other
(`SYN-R09`, `SYN-R12`); **call** the bank once, outside any transaction, with the window of
`SYN-R23`; then **write** everything the answer came to in one transaction, so what a run stored and
the record of that run commit together (`SPD-R26`).

Three decisions are worth naming here, and each is in the slice's note.

- **The window is the household's, and so is every date.** Where the household is comes from
  `Households` rather than from the viewer's own zone, which `IDN-R13` lets a member set to
  something the household does not live in.
- **The whole answer is read before the first write.** Every row that will be stored is made first,
  and an answer whose values cannot be read (`SYN-R43`'s "change nothing") is therefore a failure
  that stored nothing rather than a half-written run.
- **Only what the Owner has mapped is stored.** The connection's reported rows are read once and the
  `MAPPED` ones — and only those — decide which accounts the answer's rows belong to (`SYN-R15`),
  which is how an ignored account stores nothing and an unmapped one stops syncing (`SYN-R16`,
  `SYN-R20`).

`SYN-R21` and `SYN-R22` are the *schedule* — the daily job at the household's sync hour and the
once-an-hour limit on a manual sync — and they are slice 3.8's; what this act is, is the sync they
will start. `SYN-R42`'s retries are slice 3.7's: a bank that did not answer fails this run once, and
the record says so.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.errors import InvalidMoney
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.connections import (
    Attempt,
    attempt_at_the_bank,
    readable_connection,
    what_the_source_reported,
)
from spendle.sync.application.ports import BankProvider, Database, Repositories
from spendle.sync.domain import mapping
from spendle.sync.domain.connections import Connection, require_an_owner
from spendle.sync.domain.errors import (
    ConnectionIsGone,
    ConnectionWaitsForTheOwner,
    UnstorableTransaction,
)
from spendle.sync.domain.reported import ReportedSet, ReportedTransaction
from spendle.sync.domain.runs import RunCounts, SyncRun
from spendle.sync.domain.states import AttemptOutcome, may_run, state_after
from spendle.sync.domain.storing import (
    SyncedTransaction,
    a_storable_transaction,
    money_of,
    posted_date_of,
)
from spendle.sync.domain.window import window_for


@dataclass(frozen=True)
class SyncedAccount:
    """`SYN-R24`, `SYN-R34` to `SYN-R39`: one reported account's rows, as the sync will store them.

    The balance and its date are the account's own report, `taken_at` is the instant the source said
    that balance was for, and the transactions are the rows that will be written into the linked
    account — already parsed, already dated, and already refused if they could not be.
    """

    account_id: str
    balance: Money
    balance_date: date
    taken_at: datetime
    transactions: tuple[SyncedTransaction, ...] = ()


def require_a_sync_may_run(connection: Connection) -> None:
    """`SYN-R26`, `SYN-R12`: whether this connection's state is one a run calls the bank for.

    A removed connection holds no credential at all, so it is refused as gone rather than as
    waiting;
    the two states that wait for the Owner get `SYN-R30`'s own sentence back, because what the Owner
    has to read is what the state means.
    """
    if not connection.is_live:
        raise ConnectionIsGone()
    if not may_run(connection.state):
        raise ConnectionWaitsForTheOwner(connection.state)


def what_the_sync_stores(
    reported: ReportedSet,
    *,
    connection: Connection,
    synced: Mapping[str, mapping.ReportedAccount],
    zone: str,
    at: datetime,
    clock: Clock,
) -> tuple[list[SyncedAccount], int]:
    """`SYN-R15`, `SYN-R34` to `SYN-R39`: the rows this answer will store, and how many it cannot.

    `synced` is the connection's own reported rows keyed by the source's account id, filtered to the
    ones an Owner has mapped — so an account the answer names that is not in it stores nothing,
    which is what `SYN-R15` means by "only mapped accounts are synced". A transaction the sync
    cannot store is counted and passed over rather than failing the run (`SYN-S38`), and the
    answer's
    balance is read as the same kind of value its transactions are: money, by `SPD-R02`'s rule.
    """
    accounts: list[SyncedAccount] = []
    rejected = 0
    for answer in reported.accounts:
        row = synced.get(answer.id)
        if row is None or row.spendle_account_id is None:
            continue
        rows, refused = _the_rows_of(
            answer.transactions,
            connection=connection,
            account_id=row.spendle_account_id,
            zone=zone,
            at=at,
            clock=clock,
        )
        rejected += refused
        accounts.append(
            SyncedAccount(
                account_id=row.spendle_account_id,
                balance=money_of(answer.balance),
                balance_date=posted_date_of(answer.balance_date, zone=zone),
                taken_at=answer.balance_date,
                transactions=rows,
            )
        )
    return accounts, rejected


def _the_rows_of(
    transactions: Sequence[ReportedTransaction],
    *,
    connection: Connection,
    account_id: str,
    zone: str,
    at: datetime,
    clock: Clock,
) -> tuple[tuple[SyncedTransaction, ...], int]:
    """`SYN-R36`, `SYN-R37`, `SYN-S38`: one account's rows as records, and how many were refused.

    A row is refused rather than raised: an amount of zero (`ACC-R26`), an amount that is not a
    number (`SPD-R02`) and a description of nothing are all counted and passed over, so one bad row
    costs its own row and nothing else in the answer.
    """
    rows: list[SyncedTransaction] = []
    refused = 0
    for one in transactions:
        try:
            rows.append(
                a_storable_transaction(
                    id=new_id(clock),
                    household_id=connection.household_id,
                    account_id=account_id,
                    reported=one,
                    zone=zone,
                    at=at,
                )
            )
        except (UnstorableTransaction, InvalidMoney):
            refused += 1
    return tuple(rows), refused


class SynchroniseConnection:
    """`SYN-S15`, `S19`, `SYN-R21` to `SYN-R28`, `SYN-R34` to `SYN-R40`, `SYN-R47`: one sync.

    The act is an Owner's (`SYN-R01`), and it answers the run it made, which is the record a screen
    reads the counts from. Nothing here decides a rule: the window is
    `spendle.sync.domain.window`'s,
    what may be stored is `storing`'s, and what a run leaves behind is `runs`'s.
    """

    def __init__(self, *, database: Database, provider: BankProvider, clock: Clock) -> None:
        self._database = database
        self._provider = provider
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, connection_id: str) -> SyncRun:
        """The run this call made, or the refusal of a viewer, a connection or its state."""
        require_an_owner(viewer)
        started_at = self._clock.now()

        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            require_a_sync_may_run(connection)
            zone = await repositories.households.time_zone_of(connection.household_id)
            window = window_for(
                now=started_at,
                last_successful_sync_at=connection.last_successful_sync_at,
                zone=zone,
            )
            access_url = await repositories.connections.access_url(connection.id)
            synced = {
                row.source_account_id: row
                for row in await repositories.reported.all_for(connection.id)
                if row.is_synced
            }

        attempt = await attempt_at_the_bank(
            self._provider, access_url, since=window.since, until=window.until
        )
        ended_at = self._clock.now()
        attempt, accounts, rejected = self._what_to_store(
            attempt, connection=connection, synced=synced, zone=zone, at=ended_at
        )

        async with self._database.repositories() as repositories:
            run = await self._record_the_run(
                repositories,
                attempt=attempt,
                connection=connection,
                accounts=accounts,
                rejected=rejected,
                started_at=started_at,
                ended_at=ended_at,
            )
            # `SYN-R07`, `SYN-R32`, `SYN-R33`: the attempt and the state it left, which is the state
            # every screen draws this connection in.
            await repositories.connections.save_attempt(
                connection.id,
                at=ended_at,
                outcome=attempt.outcome,
                state=state_after(attempt.outcome),
            )
        return run

    def _what_to_store(
        self,
        attempt: Attempt,
        *,
        connection: Connection,
        synced: Mapping[str, mapping.ReportedAccount],
        zone: str,
        at: datetime,
    ) -> tuple[Attempt, list[SyncedAccount], int]:
        """`SYN-R43`: the whole answer read, or the failure that an unreadable value is.

        A balance that is not an amount cannot be refused the way a transaction is — `SYN-S38`
        counts those and carries on — so an answer whose values cannot be read is read as a failure
        of the call. `SYN-R43`'s "SHALL change nothing: no transaction, no balance snapshot and no
        state beyond the recorded failure" is then what happens, because nothing is written yet.
        """
        if attempt.reported is None:
            return attempt, [], 0
        try:
            accounts, rejected = what_the_sync_stores(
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
                [],
                0,
            )
        return attempt, accounts, rejected

    async def _record_the_run(
        self,
        repositories: Repositories,
        *,
        attempt: Attempt,
        connection: Connection,
        accounts: Sequence[SyncedAccount],
        rejected: int,
        started_at: datetime,
        ended_at: datetime,
    ) -> SyncRun:
        """`SYN-R38`, `SYN-R47`: the rows, and the one record that says what became of them.

        A call that failed writes the record and nothing else, because there is nothing else to
        write: `SYN-R44` keeps every stored row exactly as it was. A call that succeeded stores what
        it has and counts what it did as it goes — and writes the reported accounts down beside
        them, so `SYN-R45`'s "the source stopped reporting this" stays a comparison of two times
        rather than a state somebody has to remember to set.
        """
        if attempt.reported is None:
            run = SyncRun.failed(
                id=new_id(self._clock),
                connection_id=connection.id,
                started_at=started_at,
                ended_at=ended_at,
                error_text=attempt.problem or "the bank's answer could not be read",
            )
            await repositories.runs.record(run)
            return run

        added = 0
        duplicates = 0
        for account in accounts:
            for row in account.transactions:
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
                ):
                    added += 1
                else:
                    duplicates += 1
            await repositories.synced.record_balance(
                id=new_id(self._clock),
                account_id=account.account_id,
                balance=account.balance,
                balance_date=account.balance_date,
                taken_at=account.taken_at,
                synced_at=ended_at,
            )
        await repositories.reported.record(
            connection.id,
            accounts=what_the_source_reported(
                attempt.reported, connection_id=connection.id, at=ended_at, clock=self._clock
            ),
        )
        run = SyncRun.succeeded(
            id=new_id(self._clock),
            connection_id=connection.id,
            started_at=started_at,
            ended_at=ended_at,
            counts=RunCounts(
                added=added,
                updated=0,
                duplicate=duplicates,
                rejected=rejected,
                snapshots=len(accounts),
            ),
        )
        await repositories.runs.record(run)
        return run
