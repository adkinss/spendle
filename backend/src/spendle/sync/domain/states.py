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
"""

from __future__ import annotations

from enum import StrEnum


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
    ConnectionState.ACTIVE: (
        "Syncing normally: the last run finished on time and nothing needs doing."
    ),
    ConnectionState.NEEDS_ATTENTION: (
        "The last attempt failed. Nothing was lost and nothing was changed, and Spendle will try"
        " again at the next daily run."
    ),
    ConnectionState.PAYMENT_DUE: (
        "The SimpleFIN Bridge subscription has lapsed. This is a billing problem rather than a"
        " bug, and nothing is retried until it is settled."
    ),
    ConnectionState.NEEDS_REATTACH: (
        "The credential was refused or revoked, so a new setup token is needed before Spendle"
        " calls this bank again."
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


#: `SYN-R32`, `SYN-R33`, `SYN-R30`, `SYN-R41`, `SYN-R42`, `SYN-R43`: the state each outcome leaves.
_STATE_BY_OUTCOME: dict[AttemptOutcome, ConnectionState] = {
    AttemptOutcome.SUCCEEDED: ConnectionState.ACTIVE,
    AttemptOutcome.PAYMENT_REQUIRED: ConnectionState.PAYMENT_DUE,
    AttemptOutcome.CREDENTIAL_REFUSED: ConnectionState.NEEDS_REATTACH,
    AttemptOutcome.REFUSED: ConnectionState.NEEDS_ATTENTION,
    AttemptOutcome.UNAVAILABLE: ConnectionState.NEEDS_ATTENTION,
    AttemptOutcome.UNREADABLE: ConnectionState.NEEDS_ATTENTION,
    AttemptOutcome.REPORTED_AN_ERROR: ConnectionState.NEEDS_ATTENTION,
}

#: `SYN-R42`, `SYN-R32`, `SYN-R33`, `SYN-R41`: the one outcome a run tries again, and the rest.
RETRIED = frozenset({AttemptOutcome.UNAVAILABLE})

#: `SYN-R32`, `SYN-R33`: the two statuses the spec names, each with its own sentence.
PAYMENT_REQUIRED_STATUS = 402
CREDENTIAL_REFUSED_STATUS = 403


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
