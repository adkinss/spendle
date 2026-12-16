"""The five states of a connection, and what an answer from the bank does to one.

`SYN-R29` names the five states, `SYN-R30` gives each of them the plain-language meaning a screen
shows (`SYN-R31`), and `SYN-R32` and `SYN-R33` are the two transitions that are about an *answer*
rather than about an act: a `402` is the SimpleFIN Bridge's subscription having lapsed and a `403`
is the credential having been refused, and neither is retried. `SYN-R42` is the third transition and
the one that is retried; `SYN-R41` is a partial failure — an answer that named this connection as
one it could not serve — and `SYN-R43`'s unreadable body is a failure that is not.

The states are read here and nowhere else, so the words a screen shows for a state (`SYN-R30`), the
decision a run makes about whether to call the bank at all (`SYN-R26`) and the state a claim stores
(`SYN-R06`) are one vocabulary rather than three.

**An answer is read as an outcome, not as a status.** `outcome_for_status` is the one place a `402`
becomes `PAYMENT_REQUIRED` and a `403` becomes `CREDENTIAL_REFUSED`, which is what keeps the rule
"a `402` sets `PAYMENT_DUE`" a rule about a status and not a magic number scattered through the use
cases.

**Each service reads the same statuses its own way, and says a state in its own words.** The
restated `SYN-R30` asks for a state's meaning "in the words of the connection's service", and
`PPL-R18` is the second reading of a status: PayPal has no subscription at all, so a `402` is no
billing state of its, a `401` is the credential refused, and a `403 NOT_AUTHORIZED` is the app being
allowed to read nothing (`outcome_for_paypal_status`). `the_meaning_of` is the one lookup a screen
goes through, so a PayPal connection is shown PayPal's sentence and a SimpleFIN one is shown the
sentence it has always been shown.
"""

from __future__ import annotations

from enum import StrEnum

from spendle.sync.domain.services import Service


class ConnectionState(StrEnum):
    """`SYN-R29`: the five states a connection may be in, and no sixth."""

    ACTIVE = "ACTIVE"
    NEEDS_ATTENTION = "NEEDS_ATTENTION"
    PAYMENT_DUE = "PAYMENT_DUE"
    NEEDS_REATTACH = "NEEDS_REATTACH"
    DISCONNECTED = "DISCONNECTED"


#: `SYN-R30`, `SYN-R31`: what each state means, in the words a screen names it with. The screen is
#: slice 3.9's; the sentence is the spec's, kept here so no screen invents a second one.
MEANING: dict[ConnectionState, str] = {
    ConnectionState.ACTIVE: "Everything is working. Spendle checks the bank once a day.",
    ConnectionState.NEEDS_ATTENTION: (
        "The bank didn't answer. Nothing was lost, and Spendle tries again at the next daily sync."
    ),
    ConnectionState.PAYMENT_DUE: (
        "SimpleFIN Bridge says its subscription has lapsed. That's a billing problem at SimpleFIN,"
        " not a fault in Spendle."
    ),
    ConnectionState.NEEDS_REATTACH: (
        "The bank refuses the sign-in Spendle holds. Only a new setup token fixes it."
    ),
    ConnectionState.DISCONNECTED: "The member removed this connection.",
}

#: `SYN-R26`: the two states a run does not call the bank for, because only the Owner can end them.
WAITING_FOR_THE_OWNER = frozenset({ConnectionState.PAYMENT_DUE, ConnectionState.NEEDS_REATTACH})


class AttemptOutcome(StrEnum):
    """What one attempt at the bank came to, which is the whole of what moves a state."""

    SUCCEEDED = "SUCCEEDED"
    PAYMENT_REQUIRED = "PAYMENT_REQUIRED"
    CREDENTIAL_REFUSED = "CREDENTIAL_REFUSED"
    REFUSED = "REFUSED"
    UNAVAILABLE = "UNAVAILABLE"
    UNREADABLE = "UNREADABLE"
    #: `SYN-R41`: the call worked and the answer named this connection as one it could not serve.
    REPORTED_AN_ERROR = "REPORTED_AN_ERROR"
    #: `PPL-R18`: PayPal answered `403 NOT_AUTHORIZED`, which is the app behind the credential not
    #: being allowed to search transactions. It is its own outcome rather than `REFUSED` because
    #: `PPL-R19` gives this one refusal a sentence of its own, and because a `403` Spendle cannot
    #: name is a different thing from a permission the Owner can turn on.
    NOT_AUTHORIZED = "NOT_AUTHORIZED"
    #: `PLD-R18`, `PLD-R19`: Plaid refused the household's keys. It is its own outcome, and not
    #: `REFUSED`, because the sentence of the state names the Plaid page, and because the keys are
    #: the household's: one refusal stops every Plaid connection it holds.
    PLAID_KEYS_REFUSED = "PLAID_KEYS_REFUSED"
    #: `PLD-R18`, `PLD-R19`: `TRANSACTIONS_SYNC_ITEM_LIMIT_EXCEEDED`, a bank with more history
    #: than Plaid will send. Nothing the Owner does changes it, so the sentence says Spendle cannot
    #: read it.
    PLAID_HISTORY_TOO_LARGE = "PLAID_HISTORY_TOO_LARGE"


#: `SYN-R32`, `SYN-R33`, `SYN-R30`, `SYN-R41`, `SYN-R42`, `SYN-R43`, `PPL-R18`: the state each
#: outcome leaves.
_STATE_BY_OUTCOME: dict[AttemptOutcome, ConnectionState] = {
    AttemptOutcome.SUCCEEDED: ConnectionState.ACTIVE,
    AttemptOutcome.PAYMENT_REQUIRED: ConnectionState.PAYMENT_DUE,
    AttemptOutcome.CREDENTIAL_REFUSED: ConnectionState.NEEDS_REATTACH,
    AttemptOutcome.REFUSED: ConnectionState.NEEDS_ATTENTION,
    AttemptOutcome.UNAVAILABLE: ConnectionState.NEEDS_ATTENTION,
    AttemptOutcome.UNREADABLE: ConnectionState.NEEDS_ATTENTION,
    AttemptOutcome.REPORTED_AN_ERROR: ConnectionState.NEEDS_ATTENTION,
    # `PPL-R18`: a refused permission is a failed attempt, and not a credential to replace.
    AttemptOutcome.NOT_AUTHORIZED: ConnectionState.NEEDS_ATTENTION,
    # `PLD-R18`: both are failures the Owner can read about, and neither is retried.
    AttemptOutcome.PLAID_KEYS_REFUSED: ConnectionState.NEEDS_ATTENTION,
    AttemptOutcome.PLAID_HISTORY_TOO_LARGE: ConnectionState.NEEDS_ATTENTION,
}

#: `SYN-R42`, `SYN-R32`, `SYN-R33`, `SYN-R41`, `PPL-R18`: the one outcome a run tries again, and
#: the rest. `PPL-R18` puts PayPal's `429` in this set rather than in the refusals: a source asking
#: Spendle to slow down has not answered anything Spendle can use, which is the same thing a `5xx`
#: and a transport failure are.
RETRIED = frozenset({AttemptOutcome.UNAVAILABLE})

#: `SYN-R32`, `SYN-R33`: the two statuses the spec names, each with its own sentence.
PAYMENT_REQUIRED_STATUS = 402
CREDENTIAL_REFUSED_STATUS = 403
#: `PPL-R18`: the two statuses PayPal's own reading turns on — the credential refused, which is the
#: one outcome both services agree on, and the refused permission that is PayPal's alone.
UNAUTHORIZED_STATUS = 401
NOT_AUTHORIZED_STATUS = 403


def state_after(outcome: AttemptOutcome) -> ConnectionState:
    """`SYN-R32`, `SYN-R33`: the state an answer leaves the connection in.

    A success returns a connection to `ACTIVE` whatever it held, which is the second clause of both
    `SYN-R32` and `SYN-R33`: lapsed billing and a revoked credential are ended by the Owner's own
    act, and the success that follows is the proof that the act worked.
    """
    return _STATE_BY_OUTCOME[outcome]


def outcome_for_status(status: int) -> AttemptOutcome:
    """`SYN-R32`, `SYN-R33`: a status this client does not accept, read as what it means.

    The two statuses the spec names get their own outcome, because each has its own state and its
    own sentence. Everything else the bank can refuse with is one outcome: a status Spendle cannot
    use is a failed attempt, and `SYN-R42` does not retry it.
    """
    if status == PAYMENT_REQUIRED_STATUS:
        return AttemptOutcome.PAYMENT_REQUIRED
    if status == CREDENTIAL_REFUSED_STATUS:
        return AttemptOutcome.CREDENTIAL_REFUSED
    return AttemptOutcome.REFUSED


def outcome_for_paypal_status(status: int) -> AttemptOutcome:
    """`PPL-R18`: a status PayPal answered with, read as what it means to *PayPal*.

    A second reading rather than a second vocabulary, and it exists because the two services mean
    different things by the same numbers: SimpleFIN's `402` is its lapsed subscription and its `403`
    is a refused credential, while PayPal has no subscription and refuses Transaction search with a
    `403` whose body names `NOT_AUTHORIZED`. So a `401` is the credential refused — the one outcome
    the two services agree on — and every other status is one refusal Spendle cannot use, `402`
    among them: no PayPal answer may leave a connection `PAYMENT_DUE`.

    The `403` that *does* name `NOT_AUTHORIZED` never reaches here: the client raises the refusal
    that carries `PPL-R19`'s sentence for it, and the caller reads that as
    `AttemptOutcome.NOT_AUTHORIZED`.
    """
    if status == UNAUTHORIZED_STATUS:
        return AttemptOutcome.CREDENTIAL_REFUSED
    return AttemptOutcome.REFUSED


def may_be_retried(outcome: AttemptOutcome) -> bool:
    """`SYN-R32`, `SYN-R33`, `SYN-R42`: whether a run tries this outcome again.

    Only a bank that did not answer is retried. A `402` and a `403` are answers: the first is a
    billing state the Owner settles, the second is a credential only a new setup token replaces, and
    repeating either would send the same request to the same refusal.
    """
    return outcome in RETRIED


def may_run(state: ConnectionState) -> bool:
    """`SYN-R26`: whether a sync calls the bank for a connection in this state.

    Two states wait for the Owner and one is gone, and in all three a call would be a request the
    spec forbids rather than one that merely fails.
    """
    return state not in WAITING_FOR_THE_OWNER and state is not ConnectionState.DISCONNECTED


#: `PPL-R19`: the two sentences PayPal's own rule writes out, and the reason `the_meaning_of` is a
#: function rather than a mapping. Both are read twice — as a state's sentence and as the refusal's
#: own words — so they are written once and named.
PAYPAL_REFUSES_THE_CREDENTIAL = (
    "PayPal refuses the client ID and secret that Spendle holds."
    " Paste a new client ID and secret on Edit."
)
PAYPAL_REFUSES_TRANSACTION_SEARCH = (
    "PayPal refuses Transaction search for this app."
    " Turn on Transaction search for the app in the PayPal developer dashboard."
)

#: `SYN-R30` restated, `PPL-R19`: a PayPal connection's state sentences. The rule gives the two
#: states a PayPal answer can leave words of its own — a refused credential, and a failure that was
#: not a `403` — and the other two keep `SYN-R30`'s own with *PayPal* where they say *the bank*.
#: `PAYMENT_DUE` is deliberately absent: no PayPal answer leaves it (`PPL-R18`), so there is no
#: sentence of PayPal's to write for it, and inventing one would be words no rule asks for.
PAYPAL_MEANING: dict[ConnectionState, str] = {
    ConnectionState.ACTIVE: MEANING[ConnectionState.ACTIVE].replace("the bank", "PayPal"),
    ConnectionState.NEEDS_ATTENTION: MEANING[ConnectionState.NEEDS_ATTENTION].replace(
        "The bank", "PayPal"
    ),
    ConnectionState.NEEDS_REATTACH: PAYPAL_REFUSES_THE_CREDENTIAL,
    ConnectionState.DISCONNECTED: MEANING[ConnectionState.DISCONNECTED],
}

#: `VNM-R14`: a Venmo connection's own sentences, and the reason no sentence of one may say that
#: Spendle checks anything. Nothing is scheduled and nothing is called for a connection by file
#: (`VNM-R03`), so `ACTIVE` says what the member does instead and `DISCONNECTED` keeps `SYN-R30`'s
#: words, which is all the rule writes. The three states a Venmo connection never reaches are
#: deliberately absent, as PayPal's `PAYMENT_DUE` is: nothing is ever called, so there is no failed
#: attempt and no refused credential for this service to have words about, and inventing sentences
#: for them would be words no rule asks for.
VENMO_MEANING: dict[ConnectionState, str] = {
    ConnectionState.ACTIVE: (
        "This connection has no problems. Import a statement from Venmo each month."
    ),
    ConnectionState.DISCONNECTED: MEANING[ConnectionState.DISCONNECTED],
}


#: `PLD-R19`: the two sentences Plaid's own rule writes out for `NEEDS_ATTENTION`, and the one for
#: `NEEDS_REATTACH`. The sentences name Plaid and what the Owner can do; they are written once and
#: named, as PayPal's two are, because a state's sentence and a screen's both read them.
PLAID_SIGN_IN_AGAIN = "Your bank needs you to sign in again. Press Reconnect with Plaid on Edit."
PLAID_REFUSES_THE_KEYS = (
    "Plaid refuses the client ID and secret that Spendle holds."
    " Enter the keys again on the Plaid page."
)
PLAID_HISTORY_TOO_LARGE_SENTENCE = (
    "This bank has too much history for Plaid to send. Spendle cannot read this connection."
)

#: `SYN-R30` restated, `PLD-R19`: a Plaid connection's state sentences. The three states a Plaid
#: answer leaves with words of their own are `NEEDS_REATTACH` and the two `NEEDS_ATTENTION`
#: outcomes of `the_meaning_of`; the others keep `SYN-R30`'s with *Plaid* where they say *the bank*.
#: `PAYMENT_DUE` is absent as PayPal's is: no Plaid answer leaves it (`PLD-R18`).
PLAID_MEANING: dict[ConnectionState, str] = {
    ConnectionState.ACTIVE: MEANING[ConnectionState.ACTIVE].replace("the bank", "Plaid"),
    ConnectionState.NEEDS_ATTENTION: MEANING[ConnectionState.NEEDS_ATTENTION].replace(
        "The bank", "Plaid"
    ),
    ConnectionState.NEEDS_REATTACH: PLAID_SIGN_IN_AGAIN,
    ConnectionState.DISCONNECTED: MEANING[ConnectionState.DISCONNECTED],
}


def the_meaning_of(
    *,
    service: Service,
    state: ConnectionState,
    outcome: AttemptOutcome | None = None,
) -> str:
    """`SYN-R30` restated, `PPL-R19`, `VNM-R14`: the sentence a connection in this state is shown
    with.

    The one lookup a screen goes through, so the words live in one place and a state is never named
    twice. The *service* decides the words (`PPL-R19` for PayPal and `VNM-R14` for Venmo) and the
    *outcome* decides which of PayPal's two `NEEDS_ATTENTION` sentences is the one: a `403
    NOT_AUTHORIZED` is a permission the Owner can turn on, and every other failure is a source that
    did not answer. `outcome` is nothing for a state no attempt has been made against, and for
    SimpleFIN and Venmo it is never read at all — `SYN-R30` has one sentence for "the last attempt
    failed", and a Venmo connection makes no attempt to fail.

    A state a service's own words do not cover falls back to `SYN-R30`'s. For PayPal that is
    `PAYMENT_DUE`, a subscription PayPal does not sell; for Venmo it is every state a connection by
    file cannot be in. Each is the honest answer rather than a sentence about something that cannot
    happen, and a test proves no answer of either service reaches one.
    """
    if service is Service.VENMO:
        return VENMO_MEANING.get(state, MEANING[state])
    if service is Service.PLAID:
        if state is ConnectionState.NEEDS_ATTENTION:
            if outcome is AttemptOutcome.PLAID_KEYS_REFUSED:
                return PLAID_REFUSES_THE_KEYS
            if outcome is AttemptOutcome.PLAID_HISTORY_TOO_LARGE:
                return PLAID_HISTORY_TOO_LARGE_SENTENCE
        return PLAID_MEANING.get(state, MEANING[state])
    if service is not Service.PAYPAL:
        return MEANING[state]
    if state is ConnectionState.NEEDS_ATTENTION and outcome is AttemptOutcome.NOT_AUTHORIZED:
        return PAYPAL_REFUSES_TRANSACTION_SEARCH
    return PAYPAL_MEANING.get(state, MEANING[state])
