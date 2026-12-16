"""The refusals of the connection area, each with a code a client can branch on. Every one is a
`SpendleError` from `shared/domain`, so the API layer translates them in one place and a rule never
becomes an accidental 500 (`SPD-R27`). Slice 3.1 adds the five the client of the bank raises. Two of
them are the address rule (`SYN-R03`): an address that is loopback, link-local, private or otherwise
not public, and a name that resolves to nothing at all — both refusals of what was pasted rather
than failures of the call, and both raised before a packet is sent. Three are what can happen on the
wire: a bank that does not answer (`SYN-R42`), a bank that answers a status this client does not
accept, and an answer whose body is not the Account Set it should be (`SYN-R43`). All three are
`ExternalFailure`s, so the API layer answers them as a `502` rather than as this household's own
mistake. Slice 3.2 adds the three the claim flow raises: a pasted token that cannot be read at all
(`SYN-R02`), a token that decodes to something that is not an `https` claim address (`SYN-R02`), and
a claim the Bridge answered `403` to (`SYN-R04`). Slice 3.3 changes the second of those: the address
it quotes is the redacted one, because a token's address may carry credentials and the Bridge's
one-time token in its path (`SYN-R11`). Slice 3.5 adds the five the mapping raises (`SYN-R15` to
`SYN-R20`): a reported account that is not on the connection asked about, one that is already mapped
(`SYN-R18`), one whose currency is not the household's (`SYN-R17`), a source account another
connection already maps (`SYN-R19`), and an unmap with nothing to remove (`SYN-R20`). Each is a
conflict or a validation failure rather than a failure of the call, because in every one of them the
bank answered and the household's own state is what refuses the act. Slice 3.6 adds the two the sync
itself meets: a transaction the source reported that cannot be stored as it stands (`SYN-R36`,
`SYN-R37`), which a run counts among its rejections and carries on past, and a connection whose
state waits for the Owner (`SYN-R26`), which no run calls the bank for at all.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime

from spendle.shared.domain.errors import Conflict, ExternalFailure, NotFound, ValidationFailed
from spendle.shared.domain.timezone import as_moment
from spendle.sync.domain.services import Service, the_file_act_of, words_for
from spendle.sync.domain.states import (
    NOT_AUTHORIZED_STATUS,
    PAYPAL_REFUSES_TRANSACTION_SEARCH,
    AttemptOutcome,
    ConnectionState,
    the_meaning_of,
)


class AddressNotPublic(ValidationFailed):
    """`SYN-R03`: an address that is not one Spendle will call, refused before any request. The
    sentence names the host, the address it resolved to and the kind of address that is, because the
    thing to fix is in the household's network or on the token, not on the form the token was pasted
    into.
    """

    code = "address_not_public"
    field = "setup_token"

    def __init__(self, *, host: str, address: str, problem: str) -> None:
        if host == address:
            sentence = (
                f"Spendle calls only public addresses, and {address} is {problem}, so no request"
                " was made."
            )
        else:
            sentence = (
                f"Spendle calls only public addresses, and {host!r} resolves to {address}, which is"
                f" {problem}, so no request was made."
            )
        super().__init__(sentence)
        self.host = host
        self.address = address
        self.problem = problem


class AddressNotResolvable(ValidationFailed):
    """`SYN-R03`: a claim address whose host resolves to nothing. A refusal rather than a failure,
    for the same reason the rule above is one: a host that does not exist is something the member
    pasted, and the form can say so.
    """

    code = "address_not_resolvable"
    field = "setup_token"

    def __init__(self, host: str) -> None:
        super().__init__(f"There is no address {host!r} resolves to, so no request was made.")
        self.host = host


class SetupTokenUnreadable(ValidationFailed):
    """`SYN-R02`: a pasted setup token that is not Base64, is not text, or names nothing at all. One
    refusal for a paste that cannot be read, because the member's next move is the same in every
    case: copy the token from the Bridge again. The sentence says which of the three it was, and the
    field is the box the paste went into.
    """

    code = "setup_token_unreadable"
    field = "setup_token"

    def __init__(self, sentence: str) -> None:
        super().__init__(sentence)


class InvalidClaimAddress(ValidationFailed):
    """`SYN-R02`: a token that decodes to something that is not an `https` address. A scheme
    that is not `https`, no scheme at all, no host and a port that is not a number are one refusal,
    because they are one thing to the member: the token does not name an address Spendle will call.
    It is raised before anything is sent, so a crafted token reaches nowhere at all. The address it
    carries is the redacted one (`SYN-R11`), which is what the caller hands it: a token that decodes
    to an address with credentials in it, or with the Bridge's one-time token in its path, is still
    a token, and a refusal may not be the place that credential is written down.

    The sentence reads `A setup token names an address, and <host> <problem>.`, which is section 6's
    own example of the fragment `it is not Base64` becoming a sentence, applied to the address.
    """

    code = "invalid_claim_address"
    field = "setup_token"

    def __init__(self, address: str, problem: str) -> None:
        shown = f"{address!r} " if address else "this one "
        super().__init__(f"A setup token names an address, and {shown}{problem}.")
        self.address = address
        self.problem = problem


class SetupTokenRefused(ValidationFailed):
    """`SYN-R04`: the Bridge answered `403` to this token's claim. The words are the spec's own, and
    the second half of them is the part that matters: a token refused this way may have been claimed
    by somebody else, and whoever holds it can read the accounts it covers. It is a validation
    failure rather than a conflict about the household's state, because the remedy is a fresh token
    in the same box, and it is never retried — the same token would be refused again.
    """

    code = "setup_token_refused"
    field = "setup_token"

    def __init__(self) -> None:
        super().__init__(
            "This token has already been used or is not valid. If you did not claim it, it may have"
            " leaked: anyone who holds it can read the accounts it covers. Get a fresh token from"
            " the Bridge, and disconnect anything you did not create."
        )


class ProviderUnreachable(ExternalFailure):
    """`SYN-R42`: the bank did not answer — a transport failure, or a `5xx`. One refusal for both,
    because `SYN-R42` treats them as one thing: the retry of a run is the same three tries with the
    same increasing waits, and after the last of them the connection is `NEEDS_ATTENTION` with this
    sentence recorded.

    **The sentence names the bank and no service**, and that is deliberate rather than an oversight:
    a refusal's sentence begins with its subject, so a sentence whose subject varied by service
    would begin with an interpolation — which is a sentence no guard can read and no member can be
    promised the shape of. `PPL-R19` asks for a *state's* sentence in PayPal's words, and it is
    `states.PAYPAL_MEANING` that gives them; a PayPal run's record keeps these words, as every run's
    record keeps the source's own sentence (`SYN-R47`).
    """

    code = "provider_unreachable"

    def __init__(self, problem: str) -> None:
        super().__init__(f"The bank did not answer: {problem}.")
        self.problem = problem


class ProviderRefused(ExternalFailure):
    """A status this client does not accept, reported rather than guessed at. The claim's `403` has
    its own refusal above, raised by the use case that knows what a token is. What is here is the
    answer to every other status, so a `400` or a `404` from a claim address is a refusal a member
    can read instead of a body read as an Access URL. The states of `SYN-R32` and `SYN-R33` — `402`
    and the `403` of a sync — get theirs in slice 3.5, which is where the sentences a screen shows
    them with are written.

    A refusal whose *meaning* Spendle knows may bring its own sentence (`sentence`), and that is the
    one place a sentence of a service's own words is written here rather than in the class: the
    `403 NOT_AUTHORIZED` of `PPL-R19` is a permission the Owner can turn on, and the sentence saying
    so is `states.PAYPAL_REFUSES_TRANSACTION_SEARCH` — the same string the connection's state is
    shown with, so the two cannot drift apart. The status still crosses with it, because a caller
    branches on that.
    """

    code = "provider_refused"

    def __init__(self, status: int, *, sentence: str | None = None) -> None:
        super().__init__(
            sentence
            if sentence is not None
            else f"The bank answered {status}, which is not an answer Spendle accepts."
        )
        self.status = status


class ProviderAnswerUnreadable(ExternalFailure):
    """`SYN-R43`: a body that cannot be parsed, or one that is not an Account Set. Not a retry:
    `SYN-R42` retries a transport failure and a `5xx`, and an answer that arrived and cannot be read
    is the source's own problem, recorded as a failure of the run.
    """

    code = "provider_answer_unreadable"

    def __init__(self, problem: str) -> None:
        super().__init__(f"The bank's answer could not be read: {problem}.")
        self.problem = problem


class PayPalRefusesTransactionSearch(ProviderRefused):
    """`PPL-R18`, `PPL-R19`: the `403 NOT_AUTHORIZED` an app without Transaction search is answered.

    It is a `ProviderRefused` — a status this client does not accept, with the status kept for a
    caller that branches on it — and it is a class of its own because `PPL-R19` gives this one
    refusal words of its own, and because those words are *actionable* in a way a status is not:
    what the Owner has to do is turn Transaction search on for the app in the PayPal developer
    dashboard, and nothing about the credential or the connection is wrong. The sentence is
    `states.PAYPAL_REFUSES_TRANSACTION_SEARCH`, the same string the connection's state is shown
    with, so the run's record and the state's sentence cannot drift apart.

    That it is a `ProviderRefused` is load-bearing: `PPL-R02`'s check reads every refused status as
    a refused credential, so a `403` on a token request still lands on the form's own refusal rather
    than on a `502`.
    """

    code = "paypal_refuses_transaction_search"

    def __init__(self) -> None:
        super().__init__(NOT_AUTHORIZED_STATUS, sentence=PAYPAL_REFUSES_TRANSACTION_SEARCH)


class TooManyConnections(Conflict):
    """`SYN-R06`: the household already holds this service's number of connections, so nothing is
    stored. A conflict rather than a validation failure, because there is nothing wrong with the
    token: that service is full, and the way to make room is to disconnect a connection of it that
    is no longer used. The sentence names the service and its number, which is what the restated
    rule asks for now that the number belongs to a service rather than to the household.
    """

    code = "too_many_connections"

    def __init__(self, service: Service, limit: int) -> None:
        super().__init__(
            f"A household holds at most {limit} {words_for(service)} connections, so nothing was"
            " stored. Disconnect one that is no longer used to make room."
        )
        self.service = service
        self.limit = limit


class ConnectionNotFound(NotFound):
    """`SYN-R12`: the connection asked for is not this household's, or is not there at all. Scoped
    by the household like every other read (`IDN-R49`), so another household's connection is refused
    as absent rather than found and refused — `accounts.domain.errors.AccountNotFound` is the same
    refusal for the same reason.
    """

    code = "connection_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such connection.")


class ConnectionIsGone(Conflict):
    """`SYN-R12`, `SYN-R13`: the connection has already been disconnected. Nothing is written,
    because the credential is already deleted and the state already says so: the act the member is
    asking for is one that has happened, and doing it twice would write a second audit record for
    one act.
    """

    code = "connection_is_gone"

    def __init__(self) -> None:
        super().__init__("This connection has already been disconnected.")


class ReportedAccountNotFound(NotFound):
    """`SYN-R15`: the reported account asked about is not this connection's, or is not there at all.
    Scoped by the connection the route named, the way `ConnectionNotFound` is scoped by the
    household: a reported account belongs to one connection (`SYN-R18`), so an id reached through
    another one is refused as absent rather than found and refused.
    """

    code = "reported_account_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such reported account on this connection.")


class ReportedAccountAlreadyMapped(Conflict):
    """`SYN-R18`: one reported account maps to exactly one Spendle account, and this one already
    does. A conflict rather than a validation failure, because there is nothing wrong with the
    mapping that was sent: the reported account is spoken for, and the way to change that is to
    remove the mapping that is there (`SYN-R20`).
    """

    code = "reported_account_already_mapped"

    def __init__(self, source_account_id: str) -> None:
        super().__init__(
            f"The reported account {source_account_id} is already mapped to a Spendle account, and"
            " one reported account maps to exactly one. Unmap it first to map it again."
        )
        self.source_account_id = source_account_id


class ReportedAccountCurrencyIsNotTheHouseholds(ValidationFailed):
    """`SYN-R17` with `SPD-R07`: an account the source reports in another currency, refused
    unmapped. Nothing is converted: an amount in one currency compared with amounts in another would
    be a figure that is wrong rather than one that is missing, which is why the refusal is the whole
    act. The sentence names both currencies, because a member with a foreign account needs to know
    which of the two was unexpected.
    """

    code = "reported_account_currency_is_not_the_households"
    field = "currency"

    def __init__(self, *, currency: str, household_currency: str) -> None:
        super().__init__(
            f"This account is in {currency}, and this household keeps its money in"
            f" {household_currency}, so nothing was mapped."
        )
        self.currency = currency
        self.household_currency = household_currency


class ReportedAccountTypeIsNotTheServices(ValidationFailed):
    """`VNM-R02`, `PPL-R04`, `SYN-R15`: a mapping that names a type the service's own account does
    not have, refused with nothing created.

    A payment service reports one account — the household's balance kept at it — and that balance
    is a `WALLET` by `ACC-R02`'s definition, so the type is a fact about the service rather than
    the member's answer (`the_type_the_account_of`). The sentence is the one the two approved Edit
    pages draw for these connections (`docs/mocks/phase-24-venmo/edit-venmo.html` and
    `docs/mocks/phase-23-paypal/edit-paypal.html`), and it says why rather than only what: a member
    told *a wallet* and no reason would look for the field that offers another. A validation
    failure on the field `type` rather than a conflict, because nothing is wrong with the request
    except one field — the shape `SYN-R17`'s currency refusal follows — so a form draws the
    sentence under its own Type field.

    **The type is the one type this service's account can have and not a choice beside it**, which
    is why the refusal takes the service rather than two words: it names the balance the member
    keeps where they keep it, in that service's own word (`words_for`).
    """

    code = "reported_account_type_is_not_the_services"
    field = "type"

    def __init__(self, *, service: Service) -> None:
        super().__init__(
            f"This is the balance you keep at {words_for(service)}, and a balance at a payment"
            " service is always a wallet. Spendle adds it as a wallet account."
        )
        self.service = service


class DuplicateReportedAccount(Conflict):
    """`SYN-R19`: another connection already maps this source account, and only the first one syncs.
    Two connections of one household can report the same account at the source — two banks may use
    the same name for different accounts, which is why the source's own id is kept — so the second
    mapping is refused rather than made and left unsynced. The connection that holds the mapping is
    carried beside the sentence, because the read that reported the duplicate is what names it.
    """

    code = "duplicate_reported_account"

    def __init__(self, *, source_account_id: str, mapped_by_connection_id: str) -> None:
        super().__init__(
            f"The account {source_account_id} is already mapped from another connection of this"
            " household, and only the first mapping is synced. Unmap it there to map it here."
        )
        self.source_account_id = source_account_id
        self.mapped_by_connection_id = mapped_by_connection_id


class ReportedAccountIsNotMapped(Conflict):
    """`SYN-R20`: there is no mapping to remove, so the act has nothing to do. Nothing is written,
    and the state the member is asking for is the state the reported account is already in:
    unmapping an account nothing feeds is not a change, and answering as though it were would record
    an act that did not happen.
    """

    code = "reported_account_is_not_mapped"

    def __init__(self) -> None:
        super().__init__("This reported account is not mapped, so there is no mapping to remove.")


class UnstorableTransaction(ValidationFailed):
    """`SYN-R36`, `ACC-R26`, `SYN-R37`: a transaction the source reported that cannot be stored.

    Not a refusal of a request: nobody asked for this row. The sync counts it among the run's
    rejected rows and carries on (`SYN-R38`, `SYN-S38`), so it is caught where the count is kept and
    never reaches the API layer — but it is a `ValidationFailed` all the same, because that is what
    it is: a value that cannot mean anything, with the sentence a run's record is read against.
    """

    code = "unstorable_transaction"


class ConnectionWaitsForTheOwner(Conflict):
    """`SYN-R26`: the connection is in a state only the Owner can end, so no run calls the bank.

    The sentence is the state's own meaning (`SYN-R30`), because what the Owner needs to read is
    what the state means and what to do about it, and the state itself travels beside it so a client
    can branch on a word rather than on a sentence. A `PAYMENT_DUE` connection is a billing problem
    and a `NEEDS_REATTACH` one needs a fresh setup token: calling the bank would be a request the
    spec forbids rather than one that merely fails.

    The *service* and the last attempt's *outcome* come with it, because the sentence is the
    service's own (`PPL-R19`) and PayPal's `NEEDS_REATTACH` says what to do with a client ID and
    secret where SimpleFIN's says a setup token — a refusal that named the wrong act would send the
    Owner to a form their connection does not have.
    """

    code = "connection_waits_for_the_owner"

    def __init__(
        self,
        state: ConnectionState,
        *,
        service: Service = Service.SIMPLEFIN,
        outcome: AttemptOutcome | None = None,
    ) -> None:
        super().__init__(the_meaning_of(service=service, state=state, outcome=outcome))
        self.state = state


class SyncAlreadyRunning(Conflict):
    """`SYN-R27`: a sync of this connection is in progress, so a second one is refused, not queued.

    The refusal is read where the run's own row is written: a run begins when it starts and is
    finished when it ends (`SYN-R47`), so the unfinished row *is* the sync that is happening, and a
    second attempt to begin one is what the schema refuses. Nothing is queued, nothing waits for the
    first to finish, and the connection is the subject of the sentence rather than the caller: what
    the Owner reads is that Spendle is already syncing this connection.
    """

    code = "sync_already_running"

    def __init__(self) -> None:
        super().__init__("This connection is already syncing.")


class SyncTooSoon(Conflict):
    """`SYN-R22`, `SYN-R46`: the connection was synced less than an hour ago, so this is refused.

    The sentence names both moments as the household's own clock shows them, because what the Owner
    reads has to be a time they can act on, and `next_allowed_at` travels beside it as an instant so
    a screen can render it itself (`SPD-R05`) rather than reading a time out of the prose. The limit
    is the protocol's — `docs/research/discovery.md` records it as "at least an hour between
    requests" — and it is between *requests* rather than between successes: a run that failed made
    its request, and clicking again straight away would hammer a bank that is having a bad day,
    which is the thing the rule exists to prevent. It is a conflict rather than a validation
    failure, because nothing about the request is wrong: the connection's own history refuses it.
    """

    code = "sync_too_soon"

    def __init__(self, *, last_run_at: datetime, next_allowed_at: datetime, zone: str) -> None:
        super().__init__(
            f"A sync runs once an hour. You can sync again at {as_moment(next_allowed_at, zone)}."
        )
        self.last_run_at = last_run_at
        self.next_allowed_at = next_allowed_at

    def details(self) -> dict[str, object]:
        """`SYN-S21`: the moment the next sync is allowed, as an instant a client renders itself."""
        return {"next_allowed_at": self.next_allowed_at.isoformat()}


class PayPalBaseNotAllowed(ValidationFailed):
    """`PPL-R03`: a `PAYPAL_API_BASE` that is neither of PayPal's two addresses.

    Unlike `SYN-R03`'s refusals, this is not about an address a member pasted — nothing a member
    enters chooses the host — but about a deployment's own setting. A value that is not one of the
    two is refused, naming the setting and the value, before any request is made, so a household
    that meant the sandbox and typed it wrong is told which setting to fix rather than left with
    calls to a host that does not answer. It is a validation failure rather than a conflict, because
    the remedy is a different value in the same setting.
    """

    code = "paypal_base_not_allowed"
    field = "paypal_api_base"

    def __init__(self, *, setting: str, allowed: tuple[str, ...]) -> None:
        names = " or ".join(allowed)
        super().__init__(
            f"PAYPAL_API_BASE must be {names}, and it is {setting!r}, so no request was made."
        )
        self.setting = setting
        self.allowed = allowed


class PieceTooLarge(ExternalFailure):
    """`PPL-R11`, `SYN-R51`: a piece of a single day that PayPal still refuses as too large.

    The floor of the halving is a piece of one day (`PPL-R11`), so a refusal there is not another
    halving but the run's own failure — and the sentence names the day, because the one thing an
    Owner can act on is *which* day PayPal will not list. It is an `ExternalFailure`, like the two
    wire failures above, because it is PayPal's answer and not this household's own mistake.
    """

    code = "paypal_piece_too_large"

    def __init__(self, day: date) -> None:
        super().__init__(
            f"PayPal will not list every transaction of {day.isoformat()}, even for that one day."
        )
        self.day = day


class PayPalRefusedTheCredential(ValidationFailed):
    """`PPL-R02`, `PPL-R07`: PayPal did not accept the client ID and secret, and nothing is stored.

    The words are the approved page's own (`docs/mocks/phase-23-paypal/add-paypal.html`), and the
    field is the one the refusal is drawn under. It is a validation failure rather than a conflict
    about the household's state: the remedy is to copy the two values from the app again, which is
    the same box. Both values are the reason, so the sentence names neither — a refusal is one of
    the five places `SYN-R11` forbids a secret to appear.
    """

    code = "paypal_credential_refused"
    field = "secret"

    def __init__(self) -> None:
        super().__init__(
            "PayPal did not accept this client ID and secret. Copy both again from the live app."
        )


class FileConnectionCannotSync(Conflict):
    """`SYN-R54`, `SYN-R58`: a connection that reads files is refused a sync.

    `SYN-R54` puts the refusal on the server rather than on the button, so a client that asks anyway
    is answered in the same words the screen would have used: this connection reads files, and the
    way to get rows into it is its **own service's file act** — which is why the sentence names the
    service the connection was made with and takes it as its argument. PayPal's activity download is
    a file and Venmo's monthly account statement is a statement, so a Venmo connection told to *use
    Import file* would be told about a button that is not on its row. It is a conflict rather than a
    validation failure, because nothing about the request is wrong — the connection simply does not
    read that way, and no change to the request would make it.
    """

    code = "file_connection_cannot_sync"

    def __init__(self, service: Service) -> None:
        super().__init__(
            "This connection reads files, so Spendle cannot sync it."
            f" Use {the_file_act_of(service)} instead."
        )


class FileConnectionHoldsNoCredential(Conflict):
    """`PPL-R07`, `SYN-R58`: a connection that reads files has no client ID and secret to replace.

    The other half of `SYN-R58`'s \"a connection by `FILE` SHALL hold no credential\", stated as the
    act that would write one: Edit offers a connection by file neither field (`SYN-R57`), and a
    request that carries one anyway is refused rather than stored.
    """

    code = "file_connection_holds_no_credential"

    def __init__(self) -> None:
        super().__init__(
            "This connection reads files, so it holds no client ID and secret to replace."
        )


class NoAccountChosenForTheImport(Conflict):
    """`PPL-R20`, `VNM-R12`: a connection with no mapped account has nowhere to put a file's rows.

    The account is the Owner's decision on Edit (`SYN-R15`), and until it is made a file's rows have
    no account to go to — so the file is refused before a row of it is read, in the words the
    approved page draws over the whole panel (`docs/mocks/phase-23-paypal/import-file.html`). It is
    a conflict rather than a validation failure, because nothing about the request is wrong: the
    connection simply does not feed an account yet, and no change to the file would make it.

    **The service is named because each page names its own things** (`VNM-R12`): a Venmo member is
    told to add *the Venmo balance* and that they can then *import a statement*, which is what the
    approved statement page draws (`docs/mocks/phase-24-venmo/import-statement.html`) — the same
    reading `FileConnectionCannotSync` takes of `SYN-R54`'s word, and for the same reason: a member
    told about a button and an account that are not on their page has been told the wrong thing.
    """

    code = "no_account_chosen_for_the_import"

    def __init__(self, service: Service) -> None:
        super().__init__(THE_NO_ACCOUNT_CHOSEN[service])


#: `PPL-R20`, `VNM-R12`: the sentence a connection with no mapped account refuses a file with, in
#: the words of the service whose file it is. Both name the connection's own balance and the act
#: that would follow — *import a file* for PayPal and *import a statement* for Venmo.
THE_NO_ACCOUNT_CHOSEN: dict[Service, str] = {
    Service.PAYPAL: (
        "Choose the account of this connection first."
        " Open Edit, and add the PayPal balance as an account."
        " Then you can import a file."
    ),
    Service.VENMO: (
        "Select the account of this connection first."
        " Open Edit. Add the Venmo balance as an account."
        " Then you can import a statement."
    ),
}


class ActivityFileIsTooLarge(ValidationFailed):
    """`PPL-R20`, `ACC-R44`: a file over the size an import reads, refused whole with the limit.

    The accounts area's own rule, in this area's words and under this area's code: a domain module
    may not reach into another area (`PLAN.md` §3), and the two areas' refusals are their own. The
    limits themselves are one number, and `tests/unit/sync/test_activity_file.py` is what holds the
    two areas' readings of them together.
    """

    code = "activity_file_too_large"
    field = "file"

    def __init__(self, *, limit_in_bytes: int, size_in_bytes: int) -> None:
        super().__init__(
            f"A file is at most {limit_in_bytes} bytes, and this one is {size_in_bytes} bytes."
        )
        self.limit_in_bytes = limit_in_bytes
        self.size_in_bytes = size_in_bytes


class TooManyActivityRows(ValidationFailed):
    """`PPL-R20`, `ACC-R44`: a file over the rows an import takes, refused whole with the limit."""

    code = "too_many_activity_rows"
    field = "file"

    def __init__(self, *, limit: int, rows: int) -> None:
        super().__init__(f"A file is at most {limit} rows, and this one holds {rows}.")
        self.limit = limit
        self.rows = rows


class ActivityFileIsNotText(ValidationFailed):
    """`PPL-R20`, `ACC-R45`: a file that is not text at all, so there is no row in it to read.

    PayPal's download is a ZIP of several files once a year holds more rows than one file may
    (`docs/research/paypal.md` section 3), so a member really can hand Spendle bytes that are not a
    CSV — refused whole, in words that say what to download instead.
    """

    code = "activity_file_is_not_text"
    field = "file"

    def __init__(self) -> None:
        super().__init__(
            "This file is not text. Download the file again from PayPal in the CSV format."
        )


class ActivityFileCannotBeRead(ValidationFailed):
    """`PPL-R20`, `ACC-R45`: a file that cannot be read to its end, refused whole at its own line.

    An unclosed quoted field is the way this happens: the reader stops where the quoting does, and
    nothing from the file is stored rather than everything up to the line that broke.
    """

    code = "activity_file_cannot_be_read"
    field = "file"

    def __init__(self, line: int, problem: str) -> None:
        super().__init__(
            f"This file cannot be read to its end at line {line}: {problem}."
            " Spendle stored nothing."
        )


class ActivityFileHasNoColumns(ValidationFailed):
    """`PPL-R21`, `PPL-S23`: a file without a column the reader needs, refused whole.

    Every missing column is named, because a member fixes this by downloading the file again with
    the fields it needs rather than by guessing which one is wrong. The names travel beside the
    sentence as `missing_columns`, so a client can mark them without reading the prose.
    """

    code = "activity_file_has_no_columns"
    field = "file"

    def __init__(self, missing: Sequence[str]) -> None:
        self.missing = tuple(missing)
        super().__init__(
            f"This file has no {_the_columns_named(self.missing)}."
            " Download the file again from PayPal in the CSV format. Spendle stored nothing."
        )

    def details(self) -> dict[str, object]:
        """`PPL-R21`: the columns that were not there, so a client needs no sentence parsed."""
        return {"missing_columns": list(self.missing)}


def _the_columns_named(missing: Sequence[str]) -> str:
    """The missing columns as one English list: *Gross column and no Transaction ID column*."""
    named = [f"{column} column" for column in missing]
    if len(named) == 1:
        return named[0]
    return f"{', no '.join(named[:-1])} and no {named[-1]}"


class AnActivityRowCannotBeStored(ValidationFailed):
    """`PPL-R22`, `PPL-R23`: a row of an activity file that cannot be stored, and why.

    Not a refusal of a request: nobody asked for this row. A file's report names the row's line and
    this sentence, and the rest of the file imports (`ACC-R43`, `ACC-R47`), so it is caught where
    the report is written and never reaches the API layer — a `ValidationFailed` all the same,
    because that is what it is: a value that cannot mean anything.
    """

    code = "activity_row_cannot_be_stored"


class StatementFileIsNotText(ValidationFailed):
    """`VNM-R05`, `ACC-R45`: a file that is not text at all, so there is no record in it to read.

    A member can hand Spendle a statement in another shape than the CSV Venmo's *Download CSV*
    button writes — a PDF, a photograph of a screen — and those bytes are refused whole rather than
    decoded as though they were text, in words that say what to download instead.
    """

    code = "statement_file_is_not_text"
    field = "file"

    def __init__(self) -> None:
        super().__init__(
            "This file is not text. Download the statement again from Venmo with Download CSV."
        )


class StatementFileCannotBeRead(ValidationFailed):
    """`VNM-R05`, `ACC-R45`: a statement that cannot be read to its end, refused whole at its line.

    An unclosed quoted field is the way this happens: a member's own note may wrap onto several
    lines, and one the file never closes swallows every record after it. The reading stops where the
    quoting does, and nothing of the file is stored rather than everything up to the record that
    broke.
    """

    code = "statement_file_cannot_be_read"
    field = "file"

    def __init__(self, line: int, problem: str) -> None:
        super().__init__(
            f"This statement cannot be read to its end at line {line}: {problem}."
            " Spendle stored nothing."
        )
        self.line = line


class StatementFileHasNoColumns(ValidationFailed):
    """`VNM-R05`, `VNM-S06`: a statement without a column the reader needs, refused whole.

    Every missing column is named, because a member fixes this by downloading the statement again
    with the columns it needs rather than by guessing which one is wrong — and a file whose header
    was never found names every required column, because a header that was not found holds nothing.
    The names travel beside the sentence as `missing_columns`, so a client can mark them without
    reading the prose.
    """

    code = "statement_file_has_no_columns"
    field = "file"

    def __init__(self, missing: Sequence[str]) -> None:
        self.missing = tuple(missing)
        super().__init__(
            f"This file has no {_the_columns_named(self.missing)}."
            " Download the statement again from Venmo with Download CSV. Spendle stored nothing."
        )

    def details(self) -> dict[str, object]:
        """`VNM-R05`: the columns that were not there, so a client needs no sentence parsed."""
        return {"missing_columns": list(self.missing)}


class StatementIsNotInTheHouseholdsCurrency(ValidationFailed):
    """`VNM-R09` with `SPD-R07`: a household whose money is not in US dollars cannot read one.

    A statement carries no currency column at all, because Venmo writes one in US dollars and
    nothing else, so there is nothing in the file to compare with the household's money: a household
    in another currency is refused the import with its own currency named rather than having every
    amount of the statement read as dollars it is not. The sentence is the approved page's own
    (`docs/mocks/phase-24-venmo/states.html`).
    """

    code = "statement_currency_is_not_the_households"
    field = "currency"

    def __init__(self, *, household_currency: str) -> None:
        super().__init__(
            "A Venmo statement is in US dollars."
            f" This household uses {household_currency}."
            " Spendle uses one currency. Spendle cannot import this file, and stored nothing."
        )
        self.household_currency = household_currency


class AStatementRowCannotBeStored(ValidationFailed):
    """`VNM-R06`, `VNM-R07`: a record of a statement that cannot be stored, and why.

    Not a refusal of a request: nobody asked for this record. A report names the record's line and
    this sentence, and the rest of the statement imports (`ACC-R43`, `ACC-R47`), so it is caught
    where the report is written and never reaches the API layer — a `ValidationFailed` all the same,
    because that is what it is: a value that cannot mean anything.
    """

    code = "statement_row_cannot_be_stored"


class PlaidEnvNotAllowed(ValidationFailed):
    """`PLD-R03`: a `PLAID_ENV` that is neither of Plaid's two environments.

    Like `PayPalBaseNotAllowed`, this is about a deployment's own setting rather than anything a
    member entered, so it names the setting and the value before any request is made. It is a
    validation failure, because the remedy is a different value in the same setting.
    """

    code = "plaid_env_not_allowed"
    field = "plaid_env"

    def __init__(self, *, setting: str, allowed: tuple[str, ...]) -> None:
        names = " or ".join(allowed)
        super().__init__(
            f"PLAID_ENV must be {names}, and it is {setting!r}, so no request was made."
        )
        self.setting = setting
        self.allowed = allowed


class PlaidRefused(ProviderRefused):
    """`PLD-R18`: Plaid answered an error, and its `error_code` is what says what follows.

    Plaid's own advice is that `error_message` "may change over time and is not safe for
    programmatic use" while `error_code` is, so the code crosses unchanged and the sync reads
    it. The sentence names the code and nothing else Plaid sent: a refusal is one of the five
    places `SYN-R11` forbids a secret, and a message Plaid wrote is not Spendle's to repeat.
    """

    code = "plaid_refused"

    def __init__(self, status: int, *, error_code: str) -> None:
        super().__init__(status, sentence=f"Plaid refused the request: {error_code}.")
        self.error_code = error_code


class PlaidDataKeptChanging(ExternalFailure):
    """`PLD-R10`, `PLD-S13`: the fourth answer in one run that the bank's data moved during a read.

    The run fails and stores nothing, and the words say what happened rather than what Plaid's
    error code was, because the Owner can do nothing with the code.
    """

    code = "plaid_data_kept_changing"

    def __init__(self) -> None:
        super().__init__(
            "The bank's data kept changing while Spendle read it. Spendle stored nothing."
            " Try again later."
        )


class ReportedAccountIsNotMappable(ValidationFailed):
    """`PLD-R12`: a reported account Spendle does not read, refused with nothing created.

    The sentence is the one the approved Edit page draws beside the account
    (`docs/mocks/phase-27-plaid/edit-plaid.html`), so the form and the refusal cannot disagree.
    """

    code = "reported_account_is_not_mappable"
    field = "type"

    def __init__(self, sentence: str) -> None:
        super().__init__(sentence)


class PlaidKeysRefused(ValidationFailed):
    """`PLD-R01`, `PLD-S01`: Plaid did not accept the client ID and secret, and nothing is stored.

    The words are the approved page's own (`docs/mocks/phase-27-plaid/add-plaid.html`): *Plaid did
    not accept this client ID and secret*, and the field is the one the refusal is drawn under.
    A validation failure, because the remedy is to copy both values again into the same box. Both
    values are the reason, so the sentence names neither (`PLD-R02`, `SYN-R11`).
    """

    code = "plaid_keys_refused"
    field = "secret"

    def __init__(self) -> None:
        super().__init__(
            "Plaid did not accept this client ID and secret. Spendle saved nothing."
            " Check both values in your Plaid dashboard, then try again."
        )


class PlaidKeysMissing(Conflict):
    """`PLD-R04`, `PLD-S05`: no connection is made while the household holds no keys.

    A conflict rather than a validation failure: nothing is wrong with what the Owner sent, the
    household is in a state that does not allow the act yet, and the way out is the page's own
    first step. The words are the approved page's own (`add-plaid-no-keys.html`).
    """

    code = "plaid_keys_missing"

    def __init__(self) -> None:
        super().__init__("Enter the household keys first. Then you can connect a bank.")


class AccountAlreadyHasAFeed(Conflict):
    """`SYN-R59`: a Spendle account is fed by at most one reported account of one live connection.

    The connection that feeds it is named in the sentence and carried beside it, so a form can
    link to it. The database holds the same rule with a unique index, and this is the refusal an
    Owner reads before the index is ever reached.
    """

    code = "account_already_has_a_feed"

    def __init__(self, *, connection_id: str, connection_name: str) -> None:
        super().__init__(
            f"This account is already fed by the connection {connection_name}, and an account has"
            " one feed. Move its feed to change it."
        )
        self.connection_id = connection_id

    def details(self) -> dict[str, object]:
        """`SYN-S59`: the connection that holds the feed, which a client names and links."""
        return {"connection_id": self.connection_id}


class ExistingAccountCannotBeFed(ValidationFailed):
    """`SYN-R60`: an existing account the service may not feed, refused with nothing changed.

    An account that is not active, and an account whose type the service does not feed. One
    refusal for both, because the remedy is the same: choose another account.
    """

    code = "existing_account_cannot_be_fed"
    field = "existing_account_id"

    def __init__(self, sentence: str) -> None:
        super().__init__(sentence)


class ExistingAccountNotFound(NotFound):
    """`SYN-R60`: the account asked for is not the household's, or the member may not read it.

    One answer for both (`ACC-R11`), as the accounts area gives one.
    """

    code = "account_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such account.")


class FeedCannotMoveToItsOwnConnection(ValidationFailed):
    """`SYN-R61`: a feed moves to a reported account of *another* live connection."""

    code = "feed_cannot_move_to_its_own_connection"
    field = "to_connection_id"

    def __init__(self) -> None:
        super().__init__("A feed moves to another connection. Choose one that is not this one.")


class AMappingNeedsAnAccountOrAName(ValidationFailed):
    """`SYN-R15`, `SYN-R60`: a mapping names an existing account, or gives a new one a name."""

    code = "a_mapping_needs_an_account_or_a_name"
    field = "name"

    def __init__(self) -> None:
        super().__init__("Choose an existing account, or give the new account a name and a type.")
