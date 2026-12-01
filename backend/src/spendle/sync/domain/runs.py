"""The record of one sync: `SYN-R47`, with `SYN-R44` and `SYN-R49`.

Each run leaves one row: its connection, the two times it ran between, its outcome — `SUCCEEDED` or
`FAILED` — and the five counts a screen explains it with: transactions added, updated and skipped as
duplicates, rows rejected, and balance snapshots written. `SYN-R49` is why there is no sixth column
and no description here: a run record is not a second copy of the data, and the source's own
sentence about a failure is what is kept instead.

`updated` is zero in this version, and deliberately so: a sync adds what is new and skips what it
already has (`SYN-R38`), which is also how a member's own fields survive a sync (`SYN-R40`). It is
in the record because `SYN-R47` names it and because the approved run history draws the column
(`docs/mocks/phase-03-simplefin/run-history.html`).

A failure stores nothing (`SYN-R44`), so `failed` counts nothing: the five counts belong to a run
that did something, and a failure's own fact is its sentence.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from spendle.shared.domain.errors import Conflict


class RunOutcome(StrEnum):
    """`SYN-R47`: the two words a finished run's outcome may be, and no third."""

    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


@dataclass(frozen=True)
class RunCounts:
    """`SYN-R47`: the five counts one run leaves behind."""

    added: int = 0
    updated: int = 0
    duplicate: int = 0
    rejected: int = 0
    snapshots: int = 0


@dataclass(frozen=True)
class SyncRun:
    """`SYN-R47`: one run as the database holds it.

    The two classmethods below are the two ways a run ends, and each refuses the other's shape: a
    failure without a sentence and a run whose end is before its start are both refused here rather
    than at the commit, exactly as the schema's own checks refuse them
    (`a_run_ends_after_it_starts`, `an_error_text_is_not_blank`).
    """

    id: str
    connection_id: str
    started_at: datetime
    ended_at: datetime
    outcome: RunOutcome
    counts: RunCounts = RunCounts()
    error_text: str | None = None

    def __post_init__(self) -> None:
        """`SYN-R47`: a run's end is after its start, in both directions of the rule."""
        if self.ended_at < self.started_at:
            raise Conflict("a run cannot end before it starts")

    @classmethod
    def succeeded(
        cls,
        *,
        id: str,
        connection_id: str,
        started_at: datetime,
        ended_at: datetime,
        counts: RunCounts,
    ) -> SyncRun:
        """`SYN-R47`: a run that finished, with what it did and no sentence about a failure.

        A success carries no error text, which is what the row's own check means by
        `(outcome IS NULL) = (ended_at IS NULL)` read the other way: the outcome says which of the
        two it was, so nothing has to be inferred from an empty string.
        """
        return cls(
            id=id,
            connection_id=connection_id,
            started_at=started_at,
            ended_at=ended_at,
            outcome=RunOutcome.SUCCEEDED,
            counts=counts,
        )

    @classmethod
    def failed(
        cls,
        *,
        id: str,
        connection_id: str,
        started_at: datetime,
        ended_at: datetime,
        error_text: str,
    ) -> SyncRun:
        """`SYN-R47`, `SYN-R44`: a run that failed, with the source's own sentence and no counts.

        The counts are not a caller's to pass: `SYN-R44` says a failure never deletes or changes a
        stored row, so there is nothing for a failed run to have counted. The sentence is required,
        because a screen saying a run failed and nothing about why is the one thing the column
        exists to prevent.
        """
        if not error_text.strip():
            raise Conflict("a failed run says what failed, and this one has nothing to say")
        return cls(
            id=id,
            connection_id=connection_id,
            started_at=started_at,
            ended_at=ended_at,
            outcome=RunOutcome.FAILED,
            error_text=error_text,
        )
