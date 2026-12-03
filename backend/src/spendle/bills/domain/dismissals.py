"""A dismissal, and the six months it holds for: `BIL-R11`, `BIL-R12`.

A member looks at a proposal and says no. `BIL-R11` records that against the merchant, the account
and the cadence — the three facts that are exactly a candidate's identity (`BIL-R01`, `BIL-R07`) —
and `BIL-R12` says what it means: the same group is not proposed again for six months, and a
member may undo the record by hand at any time.

**The record is of the act, and one row per key.** Who dismissed it and when are the facts the six
months are counted from; a restore adds who ended it and when, and both halves of that travel
together. Dismissing the same key again after a restore moves that one row rather than adding a
second, so "is this merchant away?" is one row's answer rather than a list's — the same shape
`ACC-R30` gives a dismissed transfer suggestion, which is one row per pair.

**Restoring is not the same as the six months running out.** `in_force` is false either way, so
detection proposes the group again, and the row stays where it is with its instants on it: a
member who restored it and a window that closed are different facts about the same record, and the
trail says which one happened (`BIL-R38`).
"""

from __future__ import annotations

import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from spendle.bills.domain.candidates import StoredCandidate
from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.errors import DismissalAlreadyRestored

#: `BIL-R12`: how long a dismissal keeps a group away, in calendar months.
HALF_A_YEAR_IN_MONTHS = 6
#: The key a dismissal and a candidate share: the merchant, the account and the cadence.
type CandidateKey = tuple[str, str, Cadence]


@dataclass(frozen=True)
class Dismissal:
    """`BIL-R11`, `BIL-R12`: one member's no, and the member who took it back."""

    id: str
    household_id: str
    merchant: str
    account_id: str
    cadence: Cadence
    dismissed_by_member_id: str
    dismissed_at: datetime
    #: `BIL-R12`: "restore it by hand at any time", which is both halves or neither.
    restored_by_member_id: str | None = None
    restored_at: datetime | None = None

    @property
    def key(self) -> CandidateKey:
        """`BIL-R11`: the merchant, the account and the cadence — what the dismissal is against."""
        return (self.merchant, self.account_id, self.cadence)


def half_a_year_after(instant: datetime) -> datetime:
    """`BIL-R12`: six calendar months on, with a day no month can hold clamped to its last.

    Calendar months rather than days, because "6 months" is what the requirement says and a month
    is not a fixed number of days. The clamp is `BIL-R17`'s arithmetic, for the same reason: the
    31st of August plus six months is the last day of February, not a day that does not exist.
    """
    counted = instant.month - 1 + HALF_A_YEAR_IN_MONTHS
    year = instant.year + counted // 12
    month = counted % 12 + 1
    day = min(instant.day, calendar.monthrange(year, month)[1])
    return instant.replace(year=year, month=month, day=day)


def in_force(dismissal: Dismissal, *, now: datetime) -> bool:
    """`BIL-R12`: whether this dismissal still keeps its group away at this instant.

    A restored one never does, and one whose six months are up does not either — six months
    *exactly* being the instant the window closes, so the run at that instant proposes the group
    again.
    """
    if dismissal.restored_at is not None:
        return False
    return now < half_a_year_after(dismissal.dismissed_at)


@dataclass(frozen=True)
class ShownDismissal:
    """`BIL-R12`: one dismissal, with the window a member reads it by.

    The two facts are derived from the row and travel with it, because a screen that had to work the
    six months out for itself would be a second reading of the requirement — and the instant the
    window closes is what a member actually decides about ("restore it by hand at any time", so the
    question is when it would come back on its own).
    """

    dismissal: Dismissal
    in_force: bool
    keeps_it_away_until: datetime


def as_shown(dismissal: Dismissal, *, now: datetime) -> ShownDismissal:
    """`BIL-R12`: this dismissal as a member reads it — away until when, and whether it still is."""
    return ShownDismissal(
        dismissal=dismissal,
        in_force=in_force(dismissal, now=now),
        keeps_it_away_until=half_a_year_after(dismissal.dismissed_at),
    )


def keys_in_force(dismissals: Iterable[Dismissal], *, now: datetime) -> frozenset[CandidateKey]:
    """`BIL-R12`: the keys a run must leave alone, as one set to look a candidate up in."""
    return frozenset(dismissal.key for dismissal in dismissals if in_force(dismissal, now=now))


def dismissal_of(
    candidate: StoredCandidate, *, id: str, member_id: str, now: datetime
) -> Dismissal:
    """`BIL-R11`: a Member's refusal of one candidate, recorded against its three facts."""
    return Dismissal(
        id=id,
        household_id=candidate.household_id,
        merchant=candidate.merchant,
        account_id=candidate.account_id,
        cadence=candidate.cadence,
        dismissed_by_member_id=member_id,
        dismissed_at=now,
    )


def restored(dismissal: Dismissal, *, member_id: str, now: datetime) -> Dismissal:
    """`BIL-R12`: the same record, with the member's restore on it.

    A second restore of one dismissal is refused rather than recorded: it would either report an
    act that changed nothing or move an instant a member already chose
    (`DismissalAlreadyRestored`).
    """
    if dismissal.restored_at is not None:
        raise DismissalAlreadyRestored()
    return Dismissal(
        id=dismissal.id,
        household_id=dismissal.household_id,
        merchant=dismissal.merchant,
        account_id=dismissal.account_id,
        cadence=dismissal.cadence,
        dismissed_by_member_id=dismissal.dismissed_by_member_id,
        dismissed_at=dismissal.dismissed_at,
        restored_by_member_id=member_id,
        restored_at=now,
    )
