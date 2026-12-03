"""The pair a member unmatched, and what it holds for: `BIL-R26`, `BIL-R27`.

`BIL-R26` lets a member unlink a transaction from a date by hand, and `BIL-R27` says what that
means afterwards: the transaction is not matched to *that bill* again. The refusal is therefore a
fact about a pair — one bill and one transaction — rather than about either of them alone: the
same transaction may still pay another bill's date, and this bill's date may still be paid by
another transaction. That is why the pair is the key and why `spendle.bills.domain.matching` is
handed the refused pairs rather than one of the two ids.

**One row per pair, and the row moves.** The unlink writes it, and a member who unlinks a pair,
links it again by hand (`BIL-R26`'s other half, slice 5.6) and unlinks it once more records the
same pair again — so "is this pair refused?" is one row's answer rather than a list's, the shape
`BIL-R12` gives a dismissed group and `ACC-R30` a dismissed pair of transactions.

**The record is of the act.** Who unmatched it and when are the two facts a screen would read
(`BIL-R38`), and they are the instant the trail keeps as well: the trail is where the act is read
(`IDN-R51`), and this row is what the matching rule is refused by.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Unmatch:
    """`BIL-R27`: one bill's refusal of one transaction, and the member who made it."""

    id: str
    household_id: str
    bill_id: str
    transaction_id: str
    unmatched_by_member_id: str
    unmatched_at: datetime

    @property
    def key(self) -> tuple[str, str]:
        """The pair the refusal is about, which is what a candidate match is looked up by."""
        return (self.bill_id, self.transaction_id)


def an_unmatch_of(
    bill_id: str,
    transaction_id: str,
    *,
    id: str,
    household_id: str,
    member_id: str,
    now: datetime,
) -> Unmatch:
    """`BIL-R26`, `BIL-R27`: a Member's own act of taking a payment off a date."""
    return Unmatch(
        id=id,
        household_id=household_id,
        bill_id=bill_id,
        transaction_id=transaction_id,
        unmatched_by_member_id=member_id,
        unmatched_at=now,
    )


def refused_pairs(unmatches: Iterable[Unmatch]) -> frozenset[tuple[str, str]]:
    """`BIL-R27`: every pair a member has refused, as one set for a match to be looked up in."""
    return frozenset(unmatch.key for unmatch in unmatches)
