"""The record of each run, as a rule: `SYN-R47` with `SYN-R44` (slice 3.6).

No route, no socket and no database: what a test holds is the record one run leaves behind — its
connection, its two times, its outcome and the five counts — and the two shapes the rule refuses, a
run that ends before it starts and a failure with nothing to say. `SYN-S43` and `SYN-S44` are this
record as a run makes it, and they live in `tests/integration/sync/test_syncing.py`: a run has to be
made to exist.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from spendle.shared.domain.errors import Conflict
from spendle.sync.domain.runs import RunCounts, RunOutcome, SyncRun

STARTED = datetime(2026, 11, 28, 11, 14, tzinfo=UTC)
ENDED = STARTED + timedelta(minutes=1)
COUNTS = RunCounts(added=3, updated=0, duplicate=2, rejected=1, snapshots=1)


def test_SYN_R47_a_run_carries_its_connection_its_two_times_its_outcome_and_its_counts() -> None:
    """`SYN-R47`: every fact the rule lists, and nothing else — no credential and no description."""
    run = SyncRun.succeeded(
        id="run-1", connection_id="connection-1", started_at=STARTED, ended_at=ENDED, counts=COUNTS
    )

    assert (run.id, run.connection_id) == ("run-1", "connection-1")
    assert (run.started_at, run.ended_at) == (STARTED, ENDED)
    assert run.outcome is RunOutcome.SUCCEEDED
    assert run.counts == COUNTS
    assert run.error_text is None
    assert (run.counts.added, run.counts.duplicate, run.counts.rejected) == (3, 2, 1)
    assert run.counts.snapshots == 1


def test_SYN_R47_a_failed_run_names_the_sources_own_sentence_and_stored_nothing() -> None:
    """`SYN-R47` with `SYN-R44`: a run that failed counts nothing, because nothing was stored.

    The counts are not the caller's to pass on a failure: `SYN-R44` says a failure never changes a
    stored row, so a failed run's record is zeroes and the source's own sentence, which is what a
    screen reads (`SYN-R49`).
    """
    run = SyncRun.failed(
        id="run-2",
        connection_id="connection-1",
        started_at=STARTED,
        ended_at=ENDED,
        error_text="The bank did not answer: connection reset by peer.",
    )

    assert run.outcome is RunOutcome.FAILED
    assert run.error_text == "The bank did not answer: connection reset by peer."
    assert run.counts == RunCounts()


def test_SYN_R47_a_run_that_ends_before_it_starts_is_refused() -> None:
    """`SYN-R47`: the two times are the run's own, and an end before a start is not a run.

    The schema holds the same rule (`a_run_ends_after_it_starts`), so this is the refusal a caller
    reads rather than a failure at the commit.
    """
    with pytest.raises(Conflict):
        SyncRun.succeeded(
            id="run-1",
            connection_id="connection-1",
            started_at=ENDED,
            ended_at=STARTED,
            counts=RunCounts(),
        )


@pytest.mark.parametrize("problem", ["", "   "])
def test_SYN_R47_a_failure_with_nothing_to_say_is_refused(problem: str) -> None:
    """`SYN-R47`, `SYN-R49`: the error text is the source's sentence, so a blank one is no sentence.

    A run that failed with nothing recorded would leave a screen saying a run failed and nothing
    about why, which is the one thing the column exists for.
    """
    with pytest.raises(Conflict):
        SyncRun.failed(
            id="run-2",
            connection_id="connection-1",
            started_at=STARTED,
            ended_at=ENDED,
            error_text=problem,
        )
