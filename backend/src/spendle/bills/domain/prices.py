"""The price a bill moved to: `BIL-R34` and `BIL-R35`.

`spendle.bills.domain.matching` is what a payment pays a date by, and the room `BIL-R23` gives an
amount is read there; this is what happens when a member ties a payment that room refused to a
date anyway. `BIL-R34` calls that a price change and records it — the old amount, the new one, the
day and the transaction — and `BIL-R35` lets the member make it the bill's expectation.

**The entry is written only when the amount is outside the tolerance.** `R34`'s "only when an amount
outside the bill's tolerance is tied to that bill" makes an entry a fact about a *price*, and a
payment the rule could have found for itself is not one: what the tie is judged by is
`is_within_the_tolerance` of `spendle.bills.domain.matching`, which is the same function the rule
reads, so the two cannot disagree about what is outside.

**The old amount is the bill's expected amount, and the room the payment missed is the date's.**
`BIL-R23` gives a tolerance "of the occurrence's expected amount" and `R35` makes an accepted entry
the bill's new *expected* amount, so the comparison is the occurrence's and the record is the
bill's. The two agree for every date a link can reach — a recomputation writes the open rows with
the bill's own amount (`BIL-R19`) — and a settled row keeps an older amount it is not a link's to
touch.

**Accepting a price moves an amount and no date.** `R35`'s "SHALL change the expected amount of
occurrences that are not yet paid" is the open ones, which is `the_open_ones` of
`spendle.bills.domain.occurrences` and `BIL-S34`'s own word for them: a paid date keeps what it was
written expecting, and a skipped one is settled the same way (slice 5.5's reading of `BIL-R20`). No
date moves, so no schedule is recomputed and `BIL-R25`'s match is not run — a price is money, not a
day, and a row that arrived and was refused is not re-read by an acceptance.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime

from spendle.bills.domain.bills import Bill
from spendle.bills.domain.errors import PriceAlreadyAccepted
from spendle.bills.domain.occurrences import Occurrence


@dataclass(frozen=True)
class PriceChange:
    """`BIL-R34`: one price a bill moved to, as `bill_price_history` holds one.

    The four facts the requirement names — the old amount, the new one, the day and the
    transaction — are the record of what happened, and the two an acceptance fills in are the record
    of what a member did about it (`BIL-R35`). A row is `is_accepted` when it has both of them,
    which the schema's own check keeps them to (`spendle.bills.adapters.tables`).
    """

    id: str
    household_id: str
    bill_id: str
    #: `BIL-R34`'s old amount: what the bill expected when the member tied the payment to a date.
    previous_amount_minor: int
    #: `BIL-R34`'s new amount: what the payment was, which `BIL-R35` may make the bill's.
    new_amount_minor: int
    #: `BIL-R34`'s date: the day the new price was paid on, which is the transaction's own.
    changed_on: date
    transaction_id: str
    recorded_at: datetime
    accepted_at: datetime | None
    accepted_by_member_id: str | None

    @property
    def is_accepted(self) -> bool:
        """`BIL-R35`: whether a member has made this the bill's expectation."""
        return self.accepted_at is not None


def a_price_change_of(
    bill: Bill,
    *,
    id: str,
    transaction_id: str,
    new_amount_minor: int,
    changed_on: date,
    now: datetime,
) -> PriceChange:
    """`BIL-R34`: the entry a member's own tie of a payment to a date records.

    What the bill expected is read here rather than passed in, because it is the bill's own fact and
    the entry exists to say what it *was*: a caller that handed an amount in could hand one from
    somewhere else, and the record would then be about a price the bill never had.
    """
    return PriceChange(
        id=id,
        household_id=bill.household_id,
        bill_id=bill.id,
        previous_amount_minor=bill.expected_amount_minor,
        new_amount_minor=new_amount_minor,
        changed_on=changed_on,
        transaction_id=transaction_id,
        recorded_at=now,
        accepted_at=None,
        accepted_by_member_id=None,
    )


def an_accepted_price(change: PriceChange, *, member_id: str, now: datetime) -> PriceChange:
    """`BIL-R35`: this entry with the member who accepted it and the moment they did.

    Nothing else about the entry moves: the amounts, the day and the transaction are what happened,
    and a second acceptance of one entry is refused rather than recorded again (`BIL-R38` would hold
    two acts a member made once).
    """
    if change.is_accepted:
        raise PriceAlreadyAccepted()
    return replace(change, accepted_at=now, accepted_by_member_id=member_id)


def the_bill_priced_at(bill: Bill, change: PriceChange) -> Bill:
    """`BIL-R35`: the bill expecting the accepted amount, and every other fact of it as it was.

    `BIL-R34`'s "Spendle SHALL NOT change the expected amount on its own" is this act's other side:
    the amount moves when a member accepts an entry and not before, so the act that writes this bill
    writes one a member asked for.
    """
    return replace(bill, expected_amount_minor=change.new_amount_minor)


def priced_at(occurrence: Occurrence, *, amount_minor: int) -> Occurrence:
    """`BIL-R35`: this date expecting the new amount, and nothing else about the row moved.

    The row's date, the instant it was written and the marks a member put on it are the row's own
    facts; what a price changes is what the bill expects of it, which is the one column
    `BIL-R28`'s "matching SHALL NEVER change ... amount" keeps the rule away from.
    """
    return replace(occurrence, expected_amount_minor=amount_minor)
