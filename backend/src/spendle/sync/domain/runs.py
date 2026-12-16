"""The record of one sync: `SYN-R47`, with `SYN-R27`, `SYN-R44`, `SYN-R48` and `SYN-R49`.

Each run leaves one row: its connection, the two times it ran between, its outcome — `SUCCEEDED` or
`FAILED` — and the five counts a screen explains it with: transactions added, updated and skipped as
duplicates, rows rejected, and balance snapshots written. That row is written **twice**: begun when
the run starts, with no end and no outcome, and finished when it ends (`SYN-R27`). The half-written
row is what a second sync of the same connection meets — the schema makes a second one unstoreable,
and the run's own act is where the refusal is read — so "a sync in progress" is a fact of the
database rather than something only the first caller knows.

`updated` is zero in this version, and deliberately so: a sync adds what is new and skips what it
already has (`SYN-R38`), which is also how a member's own fields survive a sync (`SYN-R40`). It is
in the record because `SYN-R47` names it and because the approved run history draws the column
(`docs/mocks/phase-03-simplefin/run-history.html`).

A failure stores nothing (`SYN-R44`), so `failed` counts nothing: the five counts belong to a run
that did something, and a failure's own fact is its sentence. That sentence is not a failure's alone
— a success that passed a row over for its currency (`PPL-R16`) or imported a file (`PPL-R23`) says
so in the same column, and `succeeded` is where that is decided. `RECENT_RUNS` is `SYN-R48`'s bound:
the history an Owner reads is the last thirty runs of one connection, which is a rule rather than
a page size somebody chose (`000` section 7).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from spendle.shared.domain.errors import Conflict

#: `SYN-R48`: how many runs of one connection an Owner reads, which is the whole of the history.
RECENT_RUNS = 30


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
    #: `PLD-R16`: the rows a sync named that Spendle holds and did not change (`SYN-R40`), and the
    #: rows the bank withdrew that Spendle kept (`SYN-R44`). Both are Plaid's alone and zero for
    #: every other service.
    changed_at_bank: int = 0
    withdrawn_at_bank: int = 0
    #: `SYN-R62`: the rows a feed left out because they are dated on or before its switch-over
    #: date. Zero for every feed that has none.
    before_the_switch: int = 0


@dataclass(frozen=True)
class RunInProgress:
    """`SYN-R27`, `SYN-R47`: a run that has begun and has not ended — the row written first.

    It is the run's identity and its start and nothing else, because nothing else is known yet: the
    outcome and the counts belong to the run that ended. What this row is *for* is the rule — a
    second sync of the same connection meets it, and the partial unique index makes a second one
    unstoreable (`SYN-R27`) — so it is a record of its own rather than a half-filled `SyncRun` that
    every reader would have to check for an end.
    """

    id: str
    connection_id: str
    started_at: datetime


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
    #: `SYN-R47`, `SYN-R49`, `PPL-R16`: the run's own sentence — the source's about a failure, and
    #: what a success did not store. It is the record's one place for words, which is why a run that
    #: succeeded may carry one (`succeeded` below).
    error_text: str | None = None

    def __post_init__(self) -> None:
        """`SYN-R47`: a run's end is after its start, in both directions of the rule."""
        if self.ended_at < self.started_at:
            raise Conflict("A run cannot end before it starts.")

    @classmethod
    def succeeded(
        cls,
        *,
        id: str,
        connection_id: str,
        started_at: datetime,
        ended_at: datetime,
        counts: RunCounts,
        error_text: str | None = None,
    ) -> SyncRun:
        """`SYN-R47`, `PPL-R16`, `PPL-R23`: a run that finished, with what it did.

        A success usually carries no sentence, and the outcome says which of the two shapes a run
        has so nothing has to be inferred from an empty string. It carries one when it has something
        to say that its counts cannot: the rows it passed over and why (`PPL-R16`) and the file it
        imported and who imported it (`PPL-R23`) are both facts about a run that *succeeded*.

        The sentence lives in the column `SYN-R47` names as the error text, which is the record's
        one place for words — `SYN-R49` reads it as what explains "what happened", and the approved
        drawing's column is headed exactly that. A success sentence is a widening of `SYN-R47`'s
        words ("the error text when it failed"), decided by the user on 2026-12-13 rather than
        assumed here.
        """
        return cls(
            id=id,
            connection_id=connection_id,
            started_at=started_at,
            ended_at=ended_at,
            outcome=RunOutcome.SUCCEEDED,
            counts=counts,
            error_text=error_text,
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
            raise Conflict("A failed run has to say what failed.")
        return cls(
            id=id,
            connection_id=connection_id,
            started_at=started_at,
            ended_at=ended_at,
            outcome=RunOutcome.FAILED,
            error_text=error_text,
        )
