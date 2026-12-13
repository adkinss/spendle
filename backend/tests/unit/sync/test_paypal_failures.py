"""The failures a PayPal answer can be, and the words a state is said in: `PPL-R18`, `PPL-R19`.

Two subjects, and neither needs a socket or a database: the reading of a status as the outcome that
moves a connection's state, and the sentence a PayPal connection's state is shown with. The client
that *produces* those failures is `tests/unit/sync/test_paypal_provider.py`'s, and a whole run
through a route — the state it leaves, the rows it did not touch, the run it recorded — is
`tests/integration/sync/test_paypal_failures.py`'s.

**Why a PayPal reading of a status exists at all.** The two services answer the same statuses and
mean different things by them: SimpleFIN's `402` is its lapsed subscription and its `403` is a
refused credential, while PayPal has no subscription and refuses Transaction search with a
`403 NOT_AUTHORIZED` (`docs/research/paypal.md` section 2). So `outcome_for_paypal_status` is a
second reading rather than `SYN-R32`'s applied twice, and a PayPal connection can never be left
`PAYMENT_DUE`.

**`PPL-R19`'s sentences live here and nowhere else.** `the_meaning_of` is what the API answers with
as `state_text`, so a screen prints these words rather than a second copy of them — exactly as
`SYN-R30`'s are printed for SimpleFIN — and the words themselves are the ones the approved pages
draw (`docs/mocks/phase-23-paypal/states.html`, `view-paypal.html`).
"""

from __future__ import annotations

import pytest

from spendle.sync.domain.errors import PayPalRefusesTransactionSearch
from spendle.sync.domain.services import Service
from spendle.sync.domain.states import (
    MEANING,
    NOT_AUTHORIZED_STATUS,
    AttemptOutcome,
    ConnectionState,
    may_be_retried,
    outcome_for_paypal_status,
    state_after,
    the_meaning_of,
)

#: `PPL-R19`: the sentences a PayPal answer can leave a connection shown with, as the rule writes
#: them and the approved pages draw them. They are written out here rather than read from the
#: module under test, so a sentence that drifts fails rather than agrees with itself.
THE_CREDENTIAL_REFUSED = (
    "PayPal refuses the client ID and secret that Spendle holds."
    " Paste a new client ID and secret on Edit."
)
THE_TRANSACTION_SEARCH_REFUSED = (
    "PayPal refuses Transaction search for this app."
    " Turn on Transaction search for the app in the PayPal developer dashboard."
)
THE_SOURCE_DID_NOT_ANSWER = (
    "PayPal didn't answer. Nothing was lost, and Spendle tries again at the next daily sync."
)
THE_ACTIVE = "Everything is working. Spendle checks PayPal once a day."


def test_PPL_R18_a_401_leaves_a_paypal_connection_needing_reattach_and_is_never_retried() -> None:
    """`PPL-R18`, `SYN-R33`: PayPal refuses the credential, and only new values end that state.

    The same transition the rule gives a `401` on the token request and on a read, because both are
    the credential being refused rather than a period that could not be fetched. What returns the
    connection to `ACTIVE` is a new client ID and secret, checked, which is `PPL-R07`'s own act and
    `PPL-S08`'s test.
    """
    outcome = outcome_for_paypal_status(401)
    assert outcome is AttemptOutcome.CREDENTIAL_REFUSED
    assert state_after(outcome) is ConnectionState.NEEDS_REATTACH
    assert may_be_retried(outcome) is False


def test_PPL_R18_a_403_named_not_authorized_leaves_needs_attention_and_is_never_retried() -> None:
    """`PPL-R18`: the app may not search transactions, so no request is repeated.

    `NEEDS_ATTENTION` rather than `NEEDS_REATTACH`, because the two values Spendle holds are not
    what PayPal refused: the app behind them is missing a permission, and the Owner's next move is
    in the PayPal developer dashboard rather than on the connection's Edit page.
    """
    assert state_after(AttemptOutcome.NOT_AUTHORIZED) is ConnectionState.NEEDS_ATTENTION
    assert may_be_retried(AttemptOutcome.NOT_AUTHORIZED) is False


@pytest.mark.parametrize("status", [400, 401, 402, 403, 404])
def test_PPL_R18_no_paypal_answer_leaves_a_connection_payment_due(status: int) -> None:
    """`PPL-R18`: `PAYMENT_DUE` is SimpleFIN's billing state, and no PayPal answer reaches it.

    A `402` is the status SimpleFIN reads as a lapsed subscription, so it is the one that would
    reach `PAYMENT_DUE` by accident: PayPal's own reading sends it to `NEEDS_ATTENTION` with every
    other status Spendle cannot use, which is what keeps a state no PayPal connection can be in
    from being drawn for one.
    """
    assert state_after(outcome_for_paypal_status(status)) is not ConnectionState.PAYMENT_DUE


def test_PPL_R19_a_paypal_connections_sentences_name_paypal_and_what_to_do() -> None:
    """`PPL-R19`: the three sentences of the states a PayPal answer can leave, in the rule's words.

    Each names PayPal and the act that ends the state: paste a new client ID and secret, turn on
    Transaction search for the app, or wait for the next daily sync. The third is `SYN-R30`'s own
    sentence for `NEEDS_ATTENTION` with *PayPal* where it says *the bank*, which is the rule's
    second half.
    """
    assert (
        the_meaning_of(
            service=Service.PAYPAL,
            state=ConnectionState.NEEDS_REATTACH,
            outcome=AttemptOutcome.CREDENTIAL_REFUSED,
        )
        == THE_CREDENTIAL_REFUSED
    )
    assert (
        the_meaning_of(
            service=Service.PAYPAL,
            state=ConnectionState.NEEDS_ATTENTION,
            outcome=AttemptOutcome.NOT_AUTHORIZED,
        )
        == THE_TRANSACTION_SEARCH_REFUSED
    )
    assert (
        the_meaning_of(
            service=Service.PAYPAL,
            state=ConnectionState.NEEDS_ATTENTION,
            outcome=AttemptOutcome.UNAVAILABLE,
        )
        == THE_SOURCE_DID_NOT_ANSWER
    )


def test_PPL_R19_a_failure_that_is_not_a_403_keeps_the_words_of_syn_r30() -> None:
    """`PPL-R19`: the rule's second half, read as the substitution it is.

    Every state `SYN-R30` gives words to that `PPL-R19` does not restate keeps them, with *PayPal*
    where they say *the bank* — so the two vocabularies cannot drift apart, and a state the rule
    does not restate is not quietly given a sentence of this slice's own invention. Three outcomes
    reach `NEEDS_ATTENTION` and all three are said the same way: a source that hung up, a `5xx` and
    a body that cannot be read are one thing to `SYN-R30`.
    """
    assert (
        the_meaning_of(service=Service.PAYPAL, state=ConnectionState.ACTIVE, outcome=None)
        == THE_ACTIVE
    )
    assert the_meaning_of(
        service=Service.PAYPAL, state=ConnectionState.ACTIVE, outcome=None
    ) == MEANING[ConnectionState.ACTIVE].replace("the bank", "PayPal")
    for outcome in (
        AttemptOutcome.UNAVAILABLE,
        AttemptOutcome.UNREADABLE,
        AttemptOutcome.REFUSED,
    ):
        assert (
            the_meaning_of(
                service=Service.PAYPAL, state=ConnectionState.NEEDS_ATTENTION, outcome=outcome
            )
            == THE_SOURCE_DID_NOT_ANSWER
        )
    assert the_meaning_of(
        service=Service.PAYPAL, state=ConnectionState.NEEDS_ATTENTION, outcome=None
    ) == MEANING[ConnectionState.NEEDS_ATTENTION].replace("The bank", "PayPal")
    assert (
        the_meaning_of(service=Service.PAYPAL, state=ConnectionState.DISCONNECTED, outcome=None)
        == MEANING[ConnectionState.DISCONNECTED]
    )


def test_PPL_R19_a_simplefin_connections_sentence_is_syn_r30s_own() -> None:
    """`PPL-R19`: the service's own words are PayPal's addition, and SimpleFIN keeps its five.

    The restated `SYN-R30` asks for a state's meaning *in the words of the connection's service*,
    which is a rule about every service rather than about PayPal: a SimpleFIN connection is shown
    the sentence it was shown before this phase, whatever its last attempt came to.
    """
    for state in ConnectionState:
        for outcome in (None, *AttemptOutcome):
            assert (
                the_meaning_of(service=Service.SIMPLEFIN, state=state, outcome=outcome)
                == MEANING[state]
            )


def test_PPL_R19_the_sentence_of_a_403_is_the_one_the_refusal_carries() -> None:
    """`PPL-R19`, `SYN-R47`: one failure, one sentence, wherever a member reads it.

    The state a `403 NOT_AUTHORIZED` leaves and the run's own record say the same words, because
    they are one string: what the Owner has to do about it is in the PayPal developer dashboard,
    and a second sentence would be a second place for it to drift. The refusal keeps its status,
    because `PPL-R02`'s check reads every refused status as a refused credential.
    """
    refused = PayPalRefusesTransactionSearch()
    assert refused.status == NOT_AUTHORIZED_STATUS
    assert str(refused) == THE_TRANSACTION_SEARCH_REFUSED
    assert the_meaning_of(
        service=Service.PAYPAL,
        state=ConnectionState.NEEDS_ATTENTION,
        outcome=AttemptOutcome.NOT_AUTHORIZED,
    ) == str(refused)
