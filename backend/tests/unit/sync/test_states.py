"""The five states and what an answer does to one: `SYN-R26`, `R29`, `R30`, `R32`, `R33`, `R41`,
`R42`.

These are the rules with no route, no socket and no database in the way: which states exist, what
each one means, and the transition an answer from the bank leaves behind. `SYN-S29` and `SYN-S30`
are here because the transition is the rule's — the sync that produces the answer is slice 3.6's —
and the retry budget and the partial failure are slice 3.7's: what a run does with an outcome is
`tests/integration/sync/test_failures.py`, and `tests/integration/sync/test_connections.py` is the
same two states as a member reaches them, through the validation call of `SYN-R08`.
"""

from __future__ import annotations

import pytest

from spendle.sync.domain.states import (
    MEANING,
    AttemptOutcome,
    ConnectionState,
    may_be_retried,
    may_run,
    outcome_for_status,
    state_after,
)

STATES = (
    ConnectionState.ACTIVE,
    ConnectionState.NEEDS_ATTENTION,
    ConnectionState.PAYMENT_DUE,
    ConnectionState.NEEDS_REATTACH,
    ConnectionState.DISCONNECTED,
)
OUTCOMES = (
    AttemptOutcome.SUCCEEDED,
    AttemptOutcome.PAYMENT_REQUIRED,
    AttemptOutcome.CREDENTIAL_REFUSED,
    AttemptOutcome.REFUSED,
    AttemptOutcome.UNAVAILABLE,
    AttemptOutcome.UNREADABLE,
    AttemptOutcome.REPORTED_AN_ERROR,
    # Slice 23.5's own, and added here rather than left out: this list is what
    # `test_SYN_R42_only_a_bank_that_did_not_answer_is_tried_again` reads, so a word the database
    # holds and this tuple does not would be an outcome no test says anything about.
    AttemptOutcome.NOT_AUTHORIZED,
)


def test_SYN_R29_a_connection_is_in_one_of_five_states_and_no_sixth() -> None:
    """`SYN-R29`: the five words the spec names, exactly."""
    assert {state.value for state in ConnectionState} == {
        "ACTIVE",
        "NEEDS_ATTENTION",
        "PAYMENT_DUE",
        "NEEDS_REATTACH",
        "DISCONNECTED",
    }


def test_SYN_R30_every_state_has_a_sentence_and_the_two_that_explain_themselves_do() -> None:
    """`SYN-R30`, `SYN-R31`: a plain-language meaning for each state, in words rather than a colour.

    The two sentences `SYN-S29` and `SYN-S30` read are held to what the spec says they say: a
    `PAYMENT_DUE` connection is a *billing* problem, and a `NEEDS_REATTACH` one needs a *new setup
    token*.
    """
    assert set(MEANING) == set(STATES)
    assert all(sentence.strip() for sentence in MEANING.values())
    assert len(set(MEANING.values())) == len(STATES), "two states share one sentence"
    assert "billing" in MEANING[ConnectionState.PAYMENT_DUE].lower()
    assert "setup token" in MEANING[ConnectionState.NEEDS_REATTACH].lower()


def test_SYN_S29_a_402_leaves_the_connection_payment_due_and_is_never_retried() -> None:
    """`SYN-S29`, `SYN-R32`: the `402` is its own status, its own state, and not a retry."""
    outcome = outcome_for_status(402)
    assert outcome is AttemptOutcome.PAYMENT_REQUIRED
    assert state_after(outcome) is ConnectionState.PAYMENT_DUE
    assert may_be_retried(outcome) is False
    # And "a later success returns the connection to ACTIVE" is the same rule's other half.
    assert state_after(AttemptOutcome.SUCCEEDED) is ConnectionState.ACTIVE


def test_SYN_S30_a_403_leaves_the_connection_needs_reattach_and_is_never_retried() -> None:
    """`SYN-S30`, `SYN-R33`: the `403` is its own status and its own state, and never retried."""
    outcome = outcome_for_status(403)
    assert outcome is AttemptOutcome.CREDENTIAL_REFUSED
    assert state_after(outcome) is ConnectionState.NEEDS_REATTACH
    assert may_be_retried(outcome) is False
    # `SYN-R33`: only a new setup token, claimed successfully, returns it to `ACTIVE`.
    assert state_after(AttemptOutcome.SUCCEEDED) is ConnectionState.ACTIVE


def test_SYN_R42_only_a_bank_that_did_not_answer_is_tried_again() -> None:
    """`SYN-R42`, `SYN-R32`, `SYN-R33`, `SYN-R41`: one outcome is retried, the rest are answers."""
    assert may_be_retried(AttemptOutcome.UNAVAILABLE) is True
    for outcome in (o for o in OUTCOMES if o is not AttemptOutcome.UNAVAILABLE):
        assert may_be_retried(outcome) is False, f"{outcome.value} would be called again"


def test_SYN_R41_an_error_the_answer_reported_leaves_the_connection_needing_attention() -> None:
    """`SYN-R41`: a partial failure is that connection's state, and it is not called again.

    The call worked — the source answered `200` and named one of its connections as broken — so
    there is nothing to retry: the entry is an answer, and what it asks for is a state a screen can
    read rather than a second request. It is the one outcome the spec adds to the six, and it is
    here rather than folded into `REFUSED` because the two are different failures: a status Spendle
    cannot use, and an answer that named its own failure.
    """
    assert state_after(AttemptOutcome.REPORTED_AN_ERROR) is ConnectionState.NEEDS_ATTENTION
    assert may_be_retried(AttemptOutcome.REPORTED_AN_ERROR) is False
    assert AttemptOutcome.REPORTED_AN_ERROR.value == "REPORTED_AN_ERROR"


def test_SYN_R26_a_run_does_not_call_the_bank_for_a_connection_waiting_for_its_owner() -> None:
    """`SYN-R26`: only the Owner ends a lapsed subscription or a refused credential."""
    assert may_run(ConnectionState.ACTIVE) is True
    assert may_run(ConnectionState.NEEDS_ATTENTION) is True
    for waiting in (
        ConnectionState.PAYMENT_DUE,
        ConnectionState.NEEDS_REATTACH,
        ConnectionState.DISCONNECTED,
    ):
        assert may_run(waiting) is False


@pytest.mark.parametrize(
    ("status", "outcome"),
    [
        (402, AttemptOutcome.PAYMENT_REQUIRED),
        (403, AttemptOutcome.CREDENTIAL_REFUSED),
        (400, AttemptOutcome.REFUSED),
        (404, AttemptOutcome.REFUSED),
        (409, AttemptOutcome.REFUSED),
    ],
)
def test_a_status_this_client_does_not_accept_is_read_as_what_it_means(
    status: int, outcome: AttemptOutcome
) -> None:
    """`SYN-R32`, `SYN-R33`: the two the spec names, and every other refusal as one outcome."""
    assert outcome_for_status(status) is outcome


def test_a_failure_that_is_not_an_answer_leaves_the_connection_needing_attention() -> None:
    """`SYN-R30`, `SYN-R42`, `SYN-R43`: a dropped connection and a body that cannot be read.

    Neither is a state of its own: `SYN-R30` has one word for "the last attempt failed", and it is
    the same word whether the bank hung up or answered something Spendle cannot read.
    """
    for outcome in (AttemptOutcome.UNAVAILABLE, AttemptOutcome.UNREADABLE, AttemptOutcome.REFUSED):
        assert state_after(outcome) is ConnectionState.NEEDS_ATTENTION
