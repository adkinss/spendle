"""Which connection an answer's error is about, and what that error says: `SYN-R41` (slice 3.7).

No route, no socket and no database: what a test holds is the rule that reads an answer's `errlist`
as a fact about *one* connection. `SYN-S32` is the same rule through the route, in
`tests/integration/sync/test_failures.py`, and the rest of what a successful call reported —
`SYN-R14`, `SYN-R24` — is the adapter's reading of the protocol, which
`tests/unit/sync/test_provider.py` holds.

The rule is here rather than in the adapter because it is not about the protocol's JSON: the answer
that named another connection is a perfectly good answer, and what to do with an entry that is not
ours is a decision about two Spendle connections, which is domain business (`PLAN.md` §3).
"""

from __future__ import annotations

from spendle.sync.domain.reported import ReportedError, ReportedSet

#: The connection every fixture account is reported through (`tests/support/sync.py`).
OURS = "CON-NORTHFIELD"
#: A connection this answer is not about, which is the case `SYN-R41`'s second half is about.
THEIRS = "CON-ELSEWHERE"

AN_ERROR = ReportedError(conn_id=OURS, code="RPT-1", message="the institution is unavailable")
ANOTHER_CONNECTIONS = ReportedError(conn_id=THEIRS, code="RPT-2", message="and this one is theirs")
WITHOUT_A_NAME = ReportedError(conn_id="", code="RPT-3", message="the bridge could not say which")


def an_answer(*errors: ReportedError) -> ReportedSet:
    """An answer whose `errlist` holds these entries, which is all this rule reads."""
    return ReportedSet(errors=errors)


def test_SYN_R41_an_error_that_names_this_connection_is_this_connections() -> None:
    """`SYN-R41`: the entry names a `conn_id` this connection's own reported rows carry."""
    assert an_answer(AN_ERROR).error_about(conn_ids={OURS}) == AN_ERROR


def test_SYN_R41_an_error_that_names_another_connection_is_not_ours_to_fail_on() -> None:
    """`SYN-R41`: an entry for another connection does not stop this one's sync.

    The whole sentence is that an entry "SHALL NOT stop the sync of the other connections", which
    read from this side is: an answer whose `errlist` names somewhere else is an answer with nothing
    wrong with it.
    """
    answer = an_answer(ANOTHER_CONNECTIONS)
    assert answer.error_about(conn_ids={OURS}) is None


def test_SYN_R41_an_error_that_names_no_connection_is_this_connections() -> None:
    """`SYN-R41`: the answer came from this connection's own call, so an unnamed error is about it.

    A connection is identified by the `conn_id` its reported accounts carry, and a fresh one has
    none yet — so an entry the source did not attribute is read as being about the call it answered
    rather than as being about nobody.
    """
    assert an_answer(WITHOUT_A_NAME).error_about(conn_ids=set()) == WITHOUT_A_NAME


def test_SYN_R41_the_entry_that_names_this_connection_is_the_one_read() -> None:
    """`SYN-R41`: an answer naming several connections yields the one that is this one's."""
    both = an_answer(ANOTHER_CONNECTIONS, AN_ERROR, WITHOUT_A_NAME)
    assert both.error_about(conn_ids={OURS}) == AN_ERROR


def test_SYN_R41_an_answers_error_is_read_as_its_code_and_its_text() -> None:
    """`SYN-R41`: "with that error's code and text recorded" is one sentence, in that order.

    A source that named no code gives its text alone, because a record that said ": the institution
    is unavailable" would be a run explaining itself with half a sentence and a colon.
    """
    assert AN_ERROR.sentence == "RPT-1: the institution is unavailable"
    assert ReportedError(conn_id=OURS, code="", message="no code came with it").sentence == (
        "no code came with it"
    )
