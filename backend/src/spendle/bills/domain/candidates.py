"""A candidate as the schema keeps it: the group detection found, and the two instants of a run.

`spendle.bills.domain.detection` is the computation, and it answers with candidates that have no
id: nothing has stored them yet. This is what a run leaves behind — the same three keys grouped
by, the cadence and the day the group's own dates matched, the amount a confirmed bill is
prefilled with (`BIL-R14`), how many rows the group held, the last date it was posted on, and the
first and last time a run saw it.

**Why the last posted date is here.** `BIL-R16` counts a confirmed bill's occurrences from the
date it falls due on next, and that date is the cadence's own step after the group's most recent
row — so the row's date has to travel with the candidate, and `last_seen_at` (an instant of the
run) cannot stand in for it: a run that repeats a week later must not move a date nobody touched.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from spendle.bills.domain.detection import Cadence, Candidate


@dataclass(frozen=True)
class StoredCandidate:
    """`BIL-R07`: one candidate as a run wrote it, and `BIL-R14`'s four prefills among its facts."""

    id: str
    household_id: str
    #: `BIL-R01`: the normalized merchant and the account, which are the first two keys of a
    #: group.
    merchant: str
    account_id: str
    cadence: Cadence
    #: `BIL-R03`: the day a monthly family keeps, and nothing for a weekly or fortnightly one.
    day: int | None
    #: `BIL-R14`: the group's most recent amount, which a confirmed bill is prefilled with.
    expected_amount_minor: int
    #: `BIL-R04`: how many occurrences the group held when the run found it.
    occurrences: int
    #: `BIL-R16`: the group's most recent row, which its cadence steps forward from.
    last_posted_date: date
    first_seen_at: datetime
    last_seen_at: datetime


def stored_candidate(
    found: Candidate, *, id: str, household_id: str, at: datetime
) -> StoredCandidate:
    """`BIL-R07`, `BIL-R14`: the row a run writes, from the candidate detection answered with.

    A candidate found for the first time is seen once, so both instants are the run's own; a run
    that finds the same group again keeps the first of them and moves the second, which is what
    the store's own write does rather than something a run decides.
    """
    return StoredCandidate(
        id=id,
        household_id=household_id,
        merchant=found.merchant,
        account_id=found.account_id,
        cadence=found.cadence,
        day=found.day,
        expected_amount_minor=found.expected_amount_minor,
        occurrences=found.count,
        last_posted_date=found.transactions[-1].posted_date,
        first_seen_at=at,
        last_seen_at=at,
    )
