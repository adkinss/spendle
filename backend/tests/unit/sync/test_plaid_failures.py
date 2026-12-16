"""What a Plaid answer moves: `PLD-R18` and `PLD-R19`, read as functions (slice 27.6).

`PLD-R18` says Plaid's answers move a connection's state by their `error_code` alone, and `PLD-R19`
gives the three states a Plaid answer can leave the words of the approved drawing
(`docs/mocks/phase-27-plaid/states.html`). Both are pure rules, so they are held here with no
database and no socket; `tests/integration/sync/test_plaid_failures.py` holds the same rules over
the real routes and the fake.

**The sentences are written out here rather than read from the module under test**, so a sentence
that drifts fails rather than agreeing with itself.
"""

from __future__ import annotations

import pytest

from spendle.sync.domain.plaid import PRODUCT_NOT_READY, outcome_for_plaid_code
from spendle.sync.domain.services import Service
from spendle.sync.domain.states import (
    AttemptOutcome,
    ConnectionState,
    may_be_retried,
    state_after,
    the_meaning_of,
)

THE_SIGN_IN = "Your bank needs you to sign in again. Press Reconnect with Plaid on Edit."
THE_KEYS = (
    "Plaid refuses the client ID and secret that Spendle holds."
    " Enter the keys again on the Plaid page."
)
THE_HISTORY = (
    "This bank has too much history for Plaid to send. Spendle cannot read this connection."
)
THE_WORKING = "Everything is working. Spendle checks Plaid once a day."
THE_SILENCE = (
    "Plaid didn't answer. Nothing was lost, and Spendle tries again at the next daily sync."
)


@pytest.mark.parametrize(
    "code",
    ["ITEM_LOGIN_REQUIRED", "ACCESS_NOT_GRANTED", "ITEM_NOT_FOUND", "INVALID_ACCESS_TOKEN"],
)
def test_PLD_R18_a_login_that_needs_the_member_sets_needs_reattach_and_is_not_retried(
    code: str,
) -> None:
    """`PLD-R18`: the four codes only the member's own sign-in can mend."""
    outcome = outcome_for_plaid_code(code)
    assert outcome is AttemptOutcome.CREDENTIAL_REFUSED
    assert state_after(outcome) is ConnectionState.NEEDS_REATTACH
    assert may_be_retried(outcome) is False


@pytest.mark.parametrize("code", ["INVALID_API_KEYS", "INVALID_CLIENT_ID"])
def test_PLD_R18_refused_keys_set_needs_attention_with_their_own_outcome_and_are_not_retried(
    code: str,
) -> None:
    """`PLD-R18`: the keys are the household's, so the outcome says so and no retry is made."""
    outcome = outcome_for_plaid_code(code)
    assert outcome is AttemptOutcome.PLAID_KEYS_REFUSED
    assert state_after(outcome) is ConnectionState.NEEDS_ATTENTION
    assert may_be_retried(outcome) is False


def test_PLD_R18_too_much_history_sets_needs_attention_and_is_not_retried() -> None:
    """`PLD-R18`: `TRANSACTIONS_SYNC_ITEM_LIMIT_EXCEEDED` is Plaid's limit, not a moment."""
    outcome = outcome_for_plaid_code("TRANSACTIONS_SYNC_ITEM_LIMIT_EXCEEDED")
    assert outcome is AttemptOutcome.PLAID_HISTORY_TOO_LARGE
    assert state_after(outcome) is ConnectionState.NEEDS_ATTENTION
    assert may_be_retried(outcome) is False


@pytest.mark.parametrize(
    "code", ["RATE_LIMIT_EXCEEDED", "INSTITUTION_DOWN", "INSTITUTION_NOT_RESPONDING"]
)
def test_PLD_R18_a_source_that_is_not_answering_is_retried_as_syn_r42_retries_one(
    code: str,
) -> None:
    """`PLD-R18`, `SYN-R42`: the three codes that are a bank or Plaid having a moment."""
    outcome = outcome_for_plaid_code(code)
    assert outcome is AttemptOutcome.UNAVAILABLE
    assert may_be_retried(outcome) is True


@pytest.mark.parametrize("code", ["", "SOMETHING_NEW", "INTERNAL_SERVER_ERROR", "NO_ACCOUNTS"])
def test_PLD_R18_a_code_the_table_does_not_name_is_a_refusal_that_is_not_retried(
    code: str,
) -> None:
    """`PLD-R18`, `SYN-R32`: an answer Spendle cannot use is one failed attempt, and no `402`."""
    outcome = outcome_for_plaid_code(code)
    assert outcome is AttemptOutcome.REFUSED
    assert state_after(outcome) is ConnectionState.NEEDS_ATTENTION
    assert may_be_retried(outcome) is False


def test_PLD_R18_no_code_leaves_a_connection_payment_due() -> None:
    """`PLD-R18`: `PAYMENT_DUE` is SimpleFIN's alone, whatever code a Plaid answer carries."""
    codes = [
        "ITEM_LOGIN_REQUIRED",
        "ACCESS_NOT_GRANTED",
        "ITEM_NOT_FOUND",
        "INVALID_ACCESS_TOKEN",
        "INVALID_API_KEYS",
        "TRANSACTIONS_SYNC_ITEM_LIMIT_EXCEEDED",
        "RATE_LIMIT_EXCEEDED",
        "INSTITUTION_DOWN",
        "INSTITUTION_NOT_RESPONDING",
        "PAYMENT_REQUIRED",
        "SOMETHING_NEW",
        "",
    ]
    states = {state_after(outcome_for_plaid_code(code)) for code in codes}
    assert ConnectionState.PAYMENT_DUE not in states


def test_PLD_R18_product_not_ready_is_named_and_is_not_among_the_failures() -> None:
    """`PLD-R18`: the code is the one the application reads before the table, so it is named."""
    assert PRODUCT_NOT_READY == "PRODUCT_NOT_READY"
    assert outcome_for_plaid_code(PRODUCT_NOT_READY) is AttemptOutcome.REFUSED


def test_PLD_R19_the_three_states_a_plaid_answer_can_leave_have_the_words_of_the_drawing() -> None:
    """`PLD-R19`, `PLD-S23`: each sentence names Plaid and what the Owner can do."""
    plaid = Service.PLAID
    assert (
        the_meaning_of(
            service=plaid,
            state=ConnectionState.NEEDS_REATTACH,
            outcome=AttemptOutcome.CREDENTIAL_REFUSED,
        )
        == THE_SIGN_IN
    )
    assert (
        the_meaning_of(
            service=plaid,
            state=ConnectionState.NEEDS_ATTENTION,
            outcome=AttemptOutcome.PLAID_KEYS_REFUSED,
        )
        == THE_KEYS
    )
    assert (
        the_meaning_of(
            service=plaid,
            state=ConnectionState.NEEDS_ATTENTION,
            outcome=AttemptOutcome.PLAID_HISTORY_TOO_LARGE,
        )
        == THE_HISTORY
    )


def test_PLD_R19_the_other_states_keep_syn_r30s_words_with_plaid_where_they_say_the_bank() -> None:
    """`PLD-R19`, `SYN-R30`: a working connection and a silent one."""
    plaid = Service.PLAID
    assert (
        the_meaning_of(
            service=plaid, state=ConnectionState.ACTIVE, outcome=AttemptOutcome.SUCCEEDED
        )
        == THE_WORKING
    )
    for outcome in (AttemptOutcome.UNAVAILABLE, AttemptOutcome.REFUSED, AttemptOutcome.UNREADABLE):
        assert (
            the_meaning_of(service=plaid, state=ConnectionState.NEEDS_ATTENTION, outcome=outcome)
            == THE_SILENCE
        )
    assert (
        the_meaning_of(service=plaid, state=ConnectionState.DISCONNECTED, outcome=None)
        == "The member removed this connection."
    )


def test_PLD_R19_another_service_is_not_given_plaids_words() -> None:
    """`PLD-R19`: the words belong to the service, so a SimpleFIN state keeps `SYN-R30`'s."""
    kept = the_meaning_of(
        service=Service.SIMPLEFIN,
        state=ConnectionState.NEEDS_ATTENTION,
        outcome=AttemptOutcome.PLAID_KEYS_REFUSED,
    )
    assert "Plaid" not in kept
