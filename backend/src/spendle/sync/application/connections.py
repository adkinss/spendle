"""The acts on a connection other than the claim: validating, abandoning and disconnecting one.
`SYN-S08`, `S13`, `S29` and `S30` live here, over the ports of this package, and `SYN-S06`, `S07`
and `S09` live in `claim.py` beside them. Every rule these apply is in `domain/`; what they do is
the order and the transaction — who is asked first (`SYN-R01`), what is read (`SYN-R06`, `SYN-R12`),
and what is written together. **One call validates, and it is its own act.** `SYN-R08` asks for a
connection to be *validated*, meaning one call that proves the Access URL works. That is
`ValidateConnection`, which is what the approved mock draws on the "Waiting to be validated" panel —
deliberately not part of the claim, because the claim is "exactly one `POST` to the claim address"
(`SYN-S09`) and nothing else. The state a validation leaves is `SYN-R32`'s and `SYN-R33`'s, which is
how a lapsed subscription and a refused credential are told apart from a bank that merely did not
answer. **And the call that succeeded stores what it reported** (`SYN-R14`, slice 3.5). The
validation call is one `GET` of the bank's account list, so writing its answer down here is what
makes the reported accounts exist at all — without a second request and without a second act — and
it happens inside the same transaction as the attempt it came with, so a call and the record of it
cannot become one without the other. A call that failed writes neither: `SYN-R32`'s "SHALL NOT
change any stored data" is the rule, and an answer that could not be read reported nothing to store
(`SYN-R43`).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.errors import CredentialUnreadable, ExternalFailure
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.ports import BankProvider, Database, PayPal, Plaid, Repositories
from spendle.sync.domain import mapping
from spendle.sync.domain.connections import Connection, check_name, require_an_owner
from spendle.sync.domain.errors import (
    AddressNotPublic,
    AddressNotResolvable,
    ConnectionIsGone,
    ConnectionNotFound,
    PayPalBaseNotAllowed,
    PayPalRefusesTransactionSearch,
    PieceTooLarge,
    PlaidDataKeptChanging,
    PlaidKeysMissing,
    PlaidRefused,
    ProviderAnswerUnreadable,
    ProviderRefused,
    ProviderUnreachable,
)
from spendle.sync.domain.paypal import PayPalCredential
from spendle.sync.domain.plaid import (
    PRODUCT_NOT_READY,
    ItemRemoval,
    PlaidAccount,
    PlaidChanges,
    PlaidItem,
    PlaidKeys,
    outcome_for_plaid_code,
    reported_set_of,
)
from spendle.sync.domain.reported import ReportedSet
from spendle.sync.domain.services import Service
from spendle.sync.domain.states import (
    AttemptOutcome,
    ConnectionState,
    outcome_for_paypal_status,
    outcome_for_status,
    state_after,
)

#: `IDN-R51`: the kinds this area appends to the one trail. Two acts change what an instance can
#: reach, and each is recorded with the connection's whole record — the credential is not among it.
CONNECTION_DISCONNECTED_KIND = "connection_disconnected"
CONNECTION_ABANDONED_KIND = "connection_abandoned"


@dataclass(frozen=True)
class Attempt:
    """`SYN-R08`, `SYN-R47`: what one call to the bank came to, as the acts that make one read it.

    `reported` is what the answer held and is nothing when the call failed, because `SYN-R14` stores
    what a successful call reported and a call that failed reported nothing. `problem` is the
    source's
    own sentence about a failure, which is what a run's record keeps (`SYN-R47`) and what a state's
    screen explains (`SYN-R30`); a call that succeeded has none.
    """

    outcome: AttemptOutcome
    reported: ReportedSet | None = None
    problem: str | None = None
    #: `PLD-R09`, `PLD-R16`: what a Plaid read came to beyond the reported set: the cursor it ended
    #: at and the ids the bank said it changed or withdrew. Nothing for every other service.
    changes: PlaidChanges | None = None

    @property
    def succeeded(self) -> bool:
        """`SYN-R14`: whether this call has an answer worth writing down."""
        return self.reported is not None


def connection_details(connection: Connection) -> dict[str, object]:
    """`SYN-R07`: the connection's facts as the trail keeps them, and never its credential. Every
    fact of `SYN-R07` that is not the Access URL is here, and the Access URL is not: an audit record
    is one of the five places `SYN-R11` forbids it to appear, and the record is written by acts that
    have just deleted or replaced it.
    """
    return {
        "connection_id": connection.id,
        "name": connection.name,
        "state": connection.state.value,
        "created_by_member_id": connection.created_by_member_id,
        "created_at": connection.created_at.isoformat(),
    }


async def the_connection(
    repositories: Repositories, *, connection_id: str, household_id: str
) -> Connection:
    """`SYN-R12`, `IDN-R49`: the connection one household holds, or the refusal of absence.

    The lookup is by household, so another household's connection is refused with the same answer an
    id nobody holds gets — and it is the same read for every act, including the ones the day's job
    makes, which have no viewer to scope it with (`SYN-R21`).
    """
    held = await repositories.connections.find_by_id(connection_id, household_id=household_id)
    if held is None:
        raise ConnectionNotFound()
    return held


async def readable_connection(
    repositories: Repositories, *, viewer: Viewer, connection_id: str
) -> Connection:
    """`SYN-R12`, `IDN-R49`: the connection the viewer's household holds, or the refusal of absence.
    One helper for every read and every act, so no route scopes a read a little differently from its
    neighbour: the lookup is by the viewer's household, and another household's connection is
    refused with the same answer an id nobody holds gets.
    """
    return await the_connection(
        repositories, connection_id=connection_id, household_id=viewer.household_id
    )


async def attempt_at_the_bank(
    provider: BankProvider, access_url: str, *, since: datetime, until: datetime
) -> Attempt:
    """`SYN-R08`, `SYN-R23`, `SYN-R32`, `SYN-R33`: one call to the Access URL, read as what it
    came to.

    The window is the caller's: the validation call of `SYN-R08` passes an empty one, because it is
    made to prove the credential works rather than to fetch a period, and the sync passes the window
    of `SYN-R23`. The answer is read as what it *means* rather than as what it was — a status this
    client does not accept goes through `outcome_for_status`, which is what makes a `402` a billing
    state and a `403` a refused credential, and a bank that did not answer and a body that cannot be
    read are each their own outcome. What the source said about a failure comes back with it,
    because `SYN-R47`'s run record keeps that sentence, and an act that swallowed it would leave a
    row saying a run failed and nothing about why.

    **An address the rule refuses is one of those answers** (`SYN-R03`, `SYN-R50`). The client
    resolves every address before it calls it, and the read is checked on every call rather than
    once when it was claimed, so a name that starts resolving to a private address after it was
    stored reaches this. Until `D54` it was caught by none of the arms below and escaped the run:
    no row, no state, no sentence — a sync that failed by taking the job down rather than by being
    recorded.
    """
    try:
        return Attempt(
            outcome=AttemptOutcome.SUCCEEDED,
            reported=await provider.accounts(access_url, since=since, until=until),
        )
    except ProviderRefused as refused:
        return Attempt(outcome_for_status(refused.status), problem=str(refused))
    except ProviderUnreachable as unreachable:
        return Attempt(AttemptOutcome.UNAVAILABLE, problem=str(unreachable))
    except ProviderAnswerUnreadable as unreadable:
        return Attempt(AttemptOutcome.UNREADABLE, problem=str(unreadable))
    except (AddressNotPublic, AddressNotResolvable) as not_a_public_address:
        # Not retried, for `outcome_for_status`'s reason: the same address would be refused again.
        return Attempt(AttemptOutcome.REFUSED, problem=str(not_a_public_address))


async def attempt_at_paypal(
    paypal: PayPal, credential: PayPalCredential, *, since: datetime, until: datetime
) -> Attempt:
    """`PPL-R08`, `PPL-R18`: one read of PayPal, read as what it came to.

    The same shape as `attempt_at_the_bank`, and deliberately a second function rather than one that
    takes both providers: what can go wrong here is PayPal's own set — the two addresses the rule
    allows (`PPL-R03`), a piece even one day wide that it will not list (`PPL-R11`) — and the
    statuses are read by `outcome_for_paypal_status` rather than by SimpleFIN's, because a `402` is
    not among them: `PAYMENT_DUE` is SimpleFIN's billing state alone (`PPL-R18`).

    The `403 NOT_AUTHORIZED` gets an arm of its own rather than a status's, because the client
    raises it as its own refusal: it is the one status `PPL-R19` gives a sentence to, and the
    outcome it leaves is what says which of PayPal's two `NEEDS_ATTENTION` sentences a screen shows.
    """
    try:
        return Attempt(
            outcome=AttemptOutcome.SUCCEEDED,
            reported=await paypal.read(credential, since=since, until=until),
        )
    except PayPalRefusesTransactionSearch as refused:
        return Attempt(AttemptOutcome.NOT_AUTHORIZED, problem=str(refused))
    except ProviderRefused as refused:
        return Attempt(outcome_for_paypal_status(refused.status), problem=str(refused))
    except ProviderUnreachable as unreachable:
        return Attempt(AttemptOutcome.UNAVAILABLE, problem=str(unreachable))
    except ProviderAnswerUnreadable as unreadable:
        return Attempt(AttemptOutcome.UNREADABLE, problem=str(unreadable))
    except (PayPalBaseNotAllowed, PieceTooLarge) as refused:
        # Not retried, for `outcome_for_status`'s reason: the same address, or the same one day,
        # would be refused again.
        return Attempt(AttemptOutcome.REFUSED, problem=str(refused))


@dataclass(frozen=True)
class PlaidRead:
    """`PLD-R09`, `PLD-R01`: what a Plaid call needs besides the connection's own token.

    The household's keys and the connection's Item and cursor, read inside the transaction that
    began the run, so the call itself is made outside any transaction (`SYN-R42`). `pages` is
    whether the call reads `/transactions/sync` too: a validation proves the token with the
    accounts alone, and a sync reads both.
    """

    keys: PlaidKeys
    item: PlaidItem
    pages: bool


async def the_plaid_read(
    repositories: Repositories, connection: Connection, *, pages: bool
) -> PlaidRead | None:
    """`PLD-R01`, `PLD-R09`: the keys and the Item of a Plaid connection, and nothing for any other.

    A household with no keys cannot call Plaid, and the refusal is the one *Connect a bank* gives
    (`PLD-R04`), raised before any run is begun.
    """
    if connection.service is not Service.PLAID:
        return None
    held = await repositories.plaid_keys.find(connection.household_id)
    if held is None:
        raise PlaidKeysMissing()
    return PlaidRead(
        keys=held.keys, item=await repositories.plaid_items.find(connection.id), pages=pages
    )


#: `PLD-R18`: what the run's record says when `/transactions/sync` answered `PRODUCT_NOT_READY`. It
#: is a success that stored nothing, so the sentence is the record's one place for words
#: (`SYN-R49`), and it is the sentence of the approved drawing.
THE_TRANSACTIONS_ARE_NOT_READY = (
    "Plaid is still preparing the transactions of this bank. Spendle stored nothing."
    " The next sync tries again."
)


async def attempt_at_plaid(
    plaid: Plaid, read: PlaidRead, access_token: str, *, now: datetime
) -> Attempt:
    """`PLD-R09` to `PLD-R12`, `PLD-R18`: one read of Plaid, read as what it came to.

    `/accounts/get` is called once (`PLD-R11`), and the pages after it when the call is a sync.
    A refusal is read by its `error_code` alone (`outcome_for_plaid_code`), so the table of
    `PLD-R18` is one function rather than a branch here. A `5xx` and a transport failure are the
    bank not answering, which the run retries (`SYN-R42`).

    **`PRODUCT_NOT_READY` is no failure.** The first pull of a new Item is not finished, so the
    run succeeds with the accounts listed and nothing else: no row, no balance and no cursor,
    which is what makes the next run start from the same place. The accounts are reported without
    their balances so that they are not read as dropped by the bank (`SYN-R45`).
    """
    try:
        accounts = await plaid.accounts(read.keys, access_token)
        if not read.pages:
            return _succeeded_with(accounts, None, read, now=now)
        try:
            changes = await plaid.changes(read.keys, access_token, cursor=read.item.cursor)
        except PlaidRefused as not_ready:
            if not_ready.error_code != PRODUCT_NOT_READY:
                raise
            return _succeeded_with(
                tuple(replace(one, current=None) for one in accounts),
                None,
                read,
                now=now,
                note=THE_TRANSACTIONS_ARE_NOT_READY,
            )
        return _succeeded_with(accounts, changes, read, now=now)
    except PlaidDataKeptChanging as moved:
        return Attempt(AttemptOutcome.REFUSED, problem=str(moved))
    except PlaidRefused as refused:
        return Attempt(outcome_for_plaid_code(refused.error_code), problem=str(refused))
    except ProviderRefused as refused:
        return Attempt(AttemptOutcome.REFUSED, problem=str(refused))
    except ProviderUnreachable as unreachable:
        return Attempt(AttemptOutcome.UNAVAILABLE, problem=str(unreachable))
    except ProviderAnswerUnreadable as unreadable:
        return Attempt(AttemptOutcome.UNREADABLE, problem=str(unreadable))


def _succeeded_with(
    accounts: Sequence[PlaidAccount],
    changes: PlaidChanges | None,
    read: PlaidRead,
    *,
    now: datetime,
    note: str | None = None,
) -> Attempt:
    """One successful Plaid read as an attempt, with a sentence for the run when it has one."""
    return Attempt(
        outcome=AttemptOutcome.SUCCEEDED,
        reported=reported_set_of(accounts, changes, item_id=read.item.item_id, at=now),
        changes=changes,
        problem=note,
    )


async def attempt_with(
    connection: Connection,
    stored: str,
    *,
    bank: BankProvider,
    paypal: PayPal,
    plaid: Plaid,
    plaid_read: PlaidRead | None,
    since: datetime,
    until: datetime,
    now: datetime,
) -> Attempt:
    """`SYN-R53`, `SYN-R58`, `PPL-R01`: the connection's own service decides which client is called.

    `stored` is what the one encrypted column holds, decrypted: an Access URL for a SimpleFIN
    connection and a client ID and secret for a PayPal one (`PPL-R05`). Which of the two it is is
    the *service*'s business rather than a guess about the text, which is what makes a connection
    read through the wrong client impossible rather than merely unlikely.
    """
    if connection.service is Service.PLAID:
        if plaid_read is None:
            raise PlaidKeysMissing()
        return await attempt_at_plaid(plaid, plaid_read, stored, now=now)
    if connection.service is Service.PAYPAL:
        return await attempt_at_paypal(
            paypal, PayPalCredential.from_text(stored), since=since, until=until
        )
    return await attempt_at_the_bank(bank, stored, since=since, until=until)


def institution_of(connection: Connection) -> str | None:
    """`PLD-R12`: the institution of a Plaid connection, which is the name Link showed the member.

    Plaid's `/accounts/get` names no institution, so the one fact the Owner saw at Link is the
    connection's own name (`PLD-R07`). Every other service gives its accounts none.
    """
    return connection.name if connection.service is Service.PLAID else None


def what_the_source_reported(
    reported: ReportedSet,
    *,
    connection_id: str,
    at: datetime,
    clock: Clock,
    institution: str | None = None,
) -> list[mapping.ReportedAccount]:
    """`SYN-R14`: one answer's accounts, as the rows that will hold them. The four facts the rule
    names are the source's own, and the row's id is minted here rather than by the adapter, because
    every id in this application is a version 7 UUID made from the clock and the clock is this
    layer's seam (`SPD-R05`, `FCT-R03`). The id is used only for an account the connection has not
    reported before: the source's own id is its identity, so a re-report updates the row it already
    has. What a *sync* does with these records is the same write (`SYN-R14`, slice 3.6): the answer
    is written down beside the rows it reported, which is what keeps `reported_at` comparable with
    `last_successful_sync_at` for `SYN-R45`'s mark.
    """
    return [
        mapping.new_reported_account(
            id=new_id(clock),
            connection_id=connection_id,
            source=mapping.SourceAccount(
                source_account_id=one.id,
                conn_id=one.conn_id,
                name=one.name,
                currency=one.currency,
                institution=institution,
                mask=one.mask,
                kind=one.kind,
                subtype=one.subtype,
            ),
            reported_at=at,
        )
        for one in reported.accounts
    ]


class ValidateConnection:
    """`SYN-S29`, `S30`, `SYN-R08`, `SYN-R32`, `SYN-R33`: one call, and the state it leaves. The
    credential is read out of the table for this call and for no other, and only after the viewer
    has been found to be an Owner of the household that holds the connection (`SYN-R01`, `SYN-R12`).
    A connection that has been removed holds no credential at all, so this refuses rather than
    calling the bank with nothing.

    **Which client is called is the connection's own service** (`SYN-R53`), and for a PayPal
    connection the read is the balances rather than a window of transactions (`PPL-R09`): the two
    calls a source can answer with are different, so `attempt_with` is the one place that decides.
    """

    def __init__(
        self,
        *,
        database: Database,
        provider: BankProvider,
        paypal: PayPal,
        plaid: Plaid,
        clock: Clock,
    ) -> None:
        self._database = database
        self._provider = provider
        self._paypal = paypal
        self._plaid = plaid
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, connection_id: str) -> Connection:
        """The connection as the call left it, or the refusal of a viewer or a connection."""
        require_an_owner(viewer)
        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            # `SYN-R12`: a removed connection holds no credential, which raises `ConnectionIsGone`.
            stored = await repositories.connections.access_url(connection.id)
            plaid_read = await the_plaid_read(repositories, connection, pages=False)

        at = self._clock.now()
        attempt = await attempt_with(
            connection,
            stored,
            bank=self._provider,
            paypal=self._paypal,
            plaid=self._plaid,
            plaid_read=plaid_read,
            since=at,
            until=at,
            now=at,
        )
        state = state_after(attempt.outcome)

        async with self._database.repositories() as repositories:
            # `SYN-R14`: what a successful call reported is written down, and a call that failed
            # wrote nothing at all.
            if attempt.reported is not None:
                await repositories.reported.record(
                    connection.id,
                    accounts=what_the_source_reported(
                        attempt.reported,
                        connection_id=connection.id,
                        at=at,
                        clock=self._clock,
                        institution=institution_of(connection),
                    ),
                )
            await repositories.connections.save_attempt(
                connection.id, at=at, outcome=attempt.outcome, state=state
            )
            # `PLD-R18`: the keys are the household's, so refusing them stops every Plaid
            # connection.
            if attempt.outcome is AttemptOutcome.PLAID_KEYS_REFUSED:
                await repositories.connections.refuse_plaid_keys(connection.household_id, at=at)
        return replace(
            connection, state=state, last_attempt_at=at, last_attempt_outcome=attempt.outcome
        )


@dataclass(frozen=True)
class Disconnected:
    """`SYN-R12`, `PLD-R20`: the connection as it now stands, and what became of its Item.

    `item_removal` is nothing for every service but Plaid. For Plaid it is the one fact a failed
    `/item/remove` leaves beside a disconnect that went through, and the page says it.
    """

    connection: Connection
    item_removal: ItemRemoval | None = None


@dataclass(frozen=True)
class ItemToRemove:
    """`PLD-R20`: what a call to `/item/remove` needs, read inside the transaction that found the
    connection so that the call itself is made with no transaction open (`SYN-R42`).

    `keys` and `token` are nothing when the household holds no keys, or the token cannot be read:
    each is a removal that cannot be made, and the answer to it is `NOT_REMOVED`, as a refusal is.
    """

    keys: PlaidKeys | None
    token: str | None


async def the_item_to_remove(
    repositories: Repositories, connection: Connection
) -> ItemToRemove | None:
    """`PLD-R20`: the keys and the token of a Plaid connection, and nothing for another service."""
    if connection.service is not Service.PLAID:
        return None
    held = await repositories.plaid_keys.find(connection.household_id)
    try:
        token: str | None = await repositories.connections.access_url(connection.id)
    except CredentialUnreadable:
        token = None
    return ItemToRemove(keys=None if held is None else held.keys, token=token)


async def remove_the_item(plaid: Plaid, item: ItemToRemove | None) -> ItemRemoval | None:
    """`PLD-R20`: one call to `/item/remove`, and what it came to.

    The call is made before the token is deleted, because the token is what names the Item. Every
    way it can fail is one fact, `NOT_REMOVED`, and none of them is raised: a disconnect is what
    the Owner asked for, and an Item that Plaid still lists is the lesser harm. Nothing is called
    for a service that is not Plaid.
    """
    if item is None:
        return None
    if item.keys is None or item.token is None:
        return ItemRemoval.NOT_REMOVED
    try:
        await plaid.remove_item(item.keys, item.token)
    except ExternalFailure:
        return ItemRemoval.NOT_REMOVED
    return ItemRemoval.REMOVED


class AbandonConnection:
    """`SYN-S08`, `SYN-R08`: the staged connection, its credential and what it reported are gone.
    The row is deleted rather than marked, which is what makes abandoning different from
    disconnecting (`SYN-R13` keeps a connection and its history): a staged connection has nothing
    behind it — no mapped account, no run — so there is nothing to keep. The accounts the source
    reported go with it, for the same reason: they are that connection's own record of what it
    holds. A connection that *has* been mapped cannot be abandoned at all, and that refusal is the
    schema's rather than this act's: `accounts` points at `connections` with `ON DELETE RESTRICT`,
    so the delete fails before a mapping could quietly be taken away (`SYN-R15`).

    **A Plaid connection's Item is removed first** (`PLD-R20`), through `remove_the_item`, unless
    the connection has a mapped account: that one is refused by the schema, and ending its Item
    before the refusal would leave a connection Spendle still holds with nothing behind it.
    """

    def __init__(self, *, database: Database, plaid: Plaid, clock: Clock) -> None:
        self._database = database
        self._plaid = plaid
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, connection_id: str) -> ItemRemoval | None:
        """The connection is deleted and one record of the act is written beside it."""
        require_an_owner(viewer)
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            reported = await repositories.reported.all_for(connection.id)
            item = (
                None
                if any(one.is_synced for one in reported)
                else await the_item_to_remove(repositories, connection)
            )
        removal = await remove_the_item(self._plaid, item)
        async with self._database.repositories() as repositories:
            await repositories.reported.remove_all_for(connection.id)
            await repositories.connections.remove(connection.id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=CONNECTION_ABANDONED_KIND,
                at=now,
                details=connection_details(connection),
            )
        return removal


class DisconnectConnection:
    """`SYN-S13`, `SYN-R12`, `SYN-R13`, `PLD-R20`: the credential goes, the history stays. One
    transaction holds both writes — the state and the deleted credential, which the row's own
    check makes one statement (`SYN-R12`), and the audit record. The linked accounts are not
    touched at all: they keep every transaction, and they are marked as no longer syncing by the
    connection they point at being `DISCONNECTED` (`SYN-R13`).

    A Plaid connection's Item is removed first (`remove_the_item`), and a failed removal does not
    stop the disconnect.
    """

    def __init__(self, *, database: Database, plaid: Plaid, clock: Clock) -> None:
        self._database = database
        self._plaid = plaid
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, connection_id: str) -> Disconnected:
        """The connection as it now stands, or the refusal that it is already gone."""
        require_an_owner(viewer)
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            if not connection.is_live:
                raise ConnectionIsGone()
            item = await the_item_to_remove(repositories, connection)
        removal = await remove_the_item(self._plaid, item)
        async with self._database.repositories() as repositories:
            await repositories.connections.disconnect(connection.id)
            # `SYN-R12`, `SYN-R13`, `SYN-R60`: the mappings end with the credential, so each account
            # the connection fed keeps its history and has no feed.
            await repositories.reported.unmap_all_for(connection.id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=CONNECTION_DISCONNECTED_KIND,
                at=now,
                details=connection_details(connection),
            )
        return Disconnected(
            connection=replace(connection, state=ConnectionState.DISCONNECTED),
            item_removal=removal,
        )


class RenameConnection:
    """`SYN-R01`, `SYN-R07`: the edit an Owner has, which is the name and nothing else.

    The approved Connections screen draws a Rename control
    (`docs/mocks/phase-03-simplefin/connections.html`), and `SYN-R01` grants an Owner "create, edit
    or delete" rather than only the two ends of that list; this is the edit. The name is judged by
    `SYN-R07`'s own rule and stored trimmed, and nothing else about the connection moves: no request
    is made, no state changes, and the two times the record carries are still the ones the calls
    behind them left. No audit record is written either — `IDN-R51` lists the acts the trail keeps
    and renaming is not among them, which is the rule `sync.application.mapping` states: an area
    adds a record where its own spec asks for one, not wherever an act seems important.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, connection_id: str, name: str) -> Connection:
        """The connection as it now stands, or the refusal of a viewer, a connection or a name."""
        require_an_owner(viewer)
        checked = check_name(name)
        async with self._database.repositories() as repositories:
            connection = await readable_connection(
                repositories, viewer=viewer, connection_id=connection_id
            )
            await repositories.connections.rename(connection.id, name=checked)
        return replace(connection, name=checked)


class ReadConnections:
    """`SYN-R07`: the household's connections, as the Connections screen lists them. An Owner's read
    (`SYN-R01`), like every other act here: `SYN-S01` refuses a Member and a Viewer the connection
    resource entirely, and the read is no exception until slice 3.9 draws what a household that may
    not manage connections is shown.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> list[Connection]:
        """The household's connections, oldest first, removed ones among them (`SYN-R13`)."""
        require_an_owner(viewer)
        async with self._database.repositories() as repositories:
            return await repositories.connections.all_in(viewer.household_id)
