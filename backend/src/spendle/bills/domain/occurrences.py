"""The dates a bill falls due on, and the two acts that move them: `BIL-R16` to `BIL-R21`.

`spendle.bills.domain.bills` is the bill a member confirmed; this is what follows from it — the
dates it falls due on, each with the amount it expects, the room a payment has either side of it,
and which of them a member has already settled.

**Twelve months, half-open.** `BIL-R16` works the occurrences out "from its first due date forward
for 12 months". The window is taken here as the twelve months *beginning* on the first due date,
so the date twelve months on is the first one not written: a monthly bill holds twelve dates
rather than thirteen, a quarterly four and an annual one — which is the reading that makes "12
months" mean twelve of a monthly bill's own dates. A one-off is the exception `BIL-R13` names: it
carries no cadence, so its whole schedule is the single date it falls due on.

**Nothing trims the dates behind.** `BIL-R16`'s "mark the ones already past" is the date itself
(`is_in_the_past`), not a column and not a deletion: `FCT-R11` counts an overdue occurrence until
it is paid or skipped, `BIL-R29` derives `OVERDUE` from the same date, and a member entering a
bill they have had for months must see those months.

**The day a bill keeps is carried separately from the date it keeps it on.** A month that cannot
hold the day takes its last one (`BIL-R17`), so a 31st bill's April date is the 30th — and if the
schedule read the day back off that date, every later month would be the 30th.
`the_day_to_count_from` takes the day from the group a bill came from (`BIL-R03`'s "largest day
its rows show", which confirmation already counts the next due date by) or, for a bill a member
made by hand, from the date they stated.

**A skip is settled, like a payment.** `BIL-R20` keeps "the occurrences that are already paid" and
recomputes the rest. A skipped occurrence is the other state of `BIL-R29` a member has dealt with
— it is a fact they gave, stored on the row (`BIL-R30`) — so `the_settled_ones` is both of them
and `the_open_ones` is what a recomputation writes again. That is this module's reading of a rule
that names only the paid half, and it is written here because it is decided here.

**The window is read per cadence and kept nowhere.** `BIL-R18` sets it by cadence, a bill's
cadence is the bill's own fact, and the table has no column for it — so `the_window_of` answers
with the dates rather than the schema storing them twice. A one-off has no cadence, and the room
taken for it is the wider of the two: a single payment is not the fast rhythm the narrow window is
for, and no window at all would leave it unmatchable. That reading is what makes a one-off
matchable at all, and slice 5.4's matching rule reads it through this function rather than
deciding a window of its own.

**The three writes a member's acts make are here** — `paid_by` (`BIL-R22`), `opened_again`
(`BIL-R26`) and `skipped_by` (`BIL-R30`) — because each is one fact about one row, and the row is
this module's record. Slice 5.3 wrote the schedule and the two moves of a bill's state; slice 5.4
adds the first two, and `BIL-R28` is what says the paying transaction is the only fact either of
them may touch; slice 5.5 adds the skip, which is the fact `the_settled_ones` has been reading
since 5.3.
"""

from __future__ import annotations

import calendar
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

from spendle.bills.domain.bills import Bill, the_next_expected_date
from spendle.bills.domain.detection import Cadence

#: `BIL-R16`: how far ahead of its first due date a confirmed bill works its occurrences out.
MONTHS_A_BILL_LOOKS_AHEAD = 12
#: `BIL-R18`: how many days either side of its date a payment may fall.
DAYS_A_PAYMENT_HAS_AROUND_A_DATE = 7
#: `BIL-R18`: the same room for the two cadences that repeat fastest.
DAYS_A_SHORT_CADENCE_HAS_AROUND_A_DATE = 2
#: `BIL-R18` by cadence, and by nothing at all for a one-off — the reading the docstring gives.
ROOM_IN_DAYS: dict[Cadence | None, int] = {
    Cadence.WEEKLY: DAYS_A_SHORT_CADENCE_HAS_AROUND_A_DATE,
    Cadence.FORTNIGHTLY: DAYS_A_SHORT_CADENCE_HAS_AROUND_A_DATE,
    Cadence.MONTHLY: DAYS_A_PAYMENT_HAS_AROUND_A_DATE,
    Cadence.QUARTERLY: DAYS_A_PAYMENT_HAS_AROUND_A_DATE,
    Cadence.ANNUAL: DAYS_A_PAYMENT_HAS_AROUND_A_DATE,
    None: DAYS_A_PAYMENT_HAS_AROUND_A_DATE,
}


@dataclass(frozen=True)
class Occurrence:
    """`BIL-R16`: one date a bill falls due on, as `bill_occurrences` holds one.

    The amount is the one the row was written with rather than a reading of the bill's current
    expected amount, which is what makes `BIL-R35`'s accepted price a change to the open rows
    while the settled ones keep what was actually expected of them. The paying transaction and the
    member's skip are the two facts a member's own acts write (`BIL-R22`, `BIL-R30`); every state
    `BIL-R29` names is derived from these and the date.
    """

    id: str
    bill_id: str
    due_date: date
    expected_amount_minor: int
    paid_transaction_id: str | None
    skipped_at: datetime | None
    skipped_by_member_id: str | None
    created_at: datetime

    @property
    def is_paid(self) -> bool:
        """`BIL-R29`: paid is a transaction paying this date, which is what the row records."""
        return self.paid_transaction_id is not None

    @property
    def is_skipped(self) -> bool:
        """`BIL-R30`: a member has said this one is not to be counted or expected."""
        return self.skipped_at is not None

    @property
    def is_settled(self) -> bool:
        """`BIL-R20`: whether a member has dealt with this date, by paying it or skipping it."""
        return self.is_paid or self.is_skipped


@dataclass(frozen=True)
class Window:
    """`BIL-R18`: the days either side of an occurrence's date that a payment may fall in."""

    starts_on: date
    ends_on: date

    def holds(self, when: date) -> bool:
        """Whether a date is inside the window, at either end included."""
        return self.starts_on <= when <= self.ends_on


def the_day_to_count_from(bill: Bill, *, from_the_candidate: int | None) -> int:
    """`BIL-R03`, `BIL-R17`: the day this bill keeps, counted from the group when it has one.

    A bill confirmed from a candidate keeps the day the group's own rows matched — the largest day
    they show — and a bill a member made by hand keeps the day of the date they stated. Only a
    monthly, quarterly or annual bill uses it: a weekly or fortnightly one steps by days, and its
    candidate holds no day at all.
    """
    return bill.next_due_date.day if from_the_candidate is None else from_the_candidate


def the_dates_of(bill: Bill, *, day: int) -> list[date]:
    """`BIL-R16`, `BIL-R17`, `BIL-R13`: every date this bill falls due on, in order.

    The dates start at the bill's next due date and run to the day twelve months on, which is not
    written: a monthly bill therefore holds twelve. A one-off holds the one date it falls due on.
    """
    if bill.cadence is None:
        return [bill.next_due_date]
    end_of_the_schedule = _twelve_months_after(bill.next_due_date)
    dates: list[date] = []
    when = bill.next_due_date
    while when < end_of_the_schedule:
        dates.append(when)
        when = the_next_expected_date(after=when, cadence=bill.cadence, day=day)
    return dates


def _twelve_months_after(first_due_date: date) -> date:
    """`BIL-R16`: the date the schedule stops before, a month that cannot hold the day clamped."""
    counted = first_due_date.month - 1 + MONTHS_A_BILL_LOOKS_AHEAD
    year = first_due_date.year + counted // 12
    month = counted % 12 + 1
    day = min(first_due_date.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def an_occurrence_of(bill: Bill, *, id: str, due_date: date, on: datetime) -> Occurrence:
    """`BIL-R16`: one row of a bill's schedule, expecting the bill's own amount.

    A row written now has been paid by nothing and skipped by nobody: both are acts a member makes
    later (`BIL-R22`, `BIL-R30`), and `on` is the instant the schedule was worked out.
    """
    return Occurrence(
        id=id,
        bill_id=bill.id,
        due_date=due_date,
        expected_amount_minor=bill.expected_amount_minor,
        paid_transaction_id=None,
        skipped_at=None,
        skipped_by_member_id=None,
        created_at=on,
    )


def the_window_of(occurrence: Occurrence, *, cadence: Cadence | None) -> Window:
    """`BIL-R18`: the days either side of this date a payment may fall in, by the bill's cadence."""
    room = ROOM_IN_DAYS[cadence]
    return Window(
        starts_on=occurrence.due_date - timedelta(days=room),
        ends_on=occurrence.due_date + timedelta(days=room),
    )


def is_in_the_past(occurrence: Occurrence, *, on: date) -> bool:
    """`BIL-R16`: whether this date has already gone by at the day it is asked about.

    The day itself is not past: an occurrence falling due today is one a payment may still pay
    (`BIL-R22`) and one `BIL-R29` calls due-soon rather than overdue.
    """
    return occurrence.due_date < on


def paid_by(occurrence: Occurrence, *, transaction_id: str) -> Occurrence:
    """`BIL-R22`: this date, with the transaction that pays it on it.

    One fact moves and nothing else does — the date, the amount it was written with and a member's
    skip all stay where they are (`BIL-R28` is about what a match may not touch) — and this is the
    write `BIL-R22` makes when a payment is found.
    """
    return replace(occurrence, paid_transaction_id=transaction_id)


def opened_again(occurrence: Occurrence) -> Occurrence:
    """`BIL-R26`: this date with its paying transaction taken off it, and nothing else changed.

    `BIL-R26` says an unlink leaves both the transaction and the occurrence unchanged in every
    other way, so the amount the row expects, the instant it was written and a member's skip are
    all the facts they were; the transaction itself is not touched at all (`BIL-S24`).
    """
    return replace(occurrence, paid_transaction_id=None)


def skipped_by(occurrence: Occurrence, *, member_id: str, now: datetime) -> Occurrence:
    """`BIL-R30`: this date, marked by a member as one not to expect or count.

    A skip is the other answer a member gives about a date, and where it is kept is on the row
    itself — the instant and who made it — because that is the fact a read derives the state from
    (`BIL-R29`) and the fact `BIL-R20` leaves out of a recomputation. Nothing else about the row
    moves: the date, the amount it expects and any payment on it are what they were.
    """
    return replace(occurrence, skipped_at=now, skipped_by_member_id=member_id)


def the_open_ones(held: Iterable[Occurrence]) -> list[Occurrence]:
    """`BIL-R20`, `BIL-R29`: the ones nobody has dealt with, which a recomputation rewrites."""
    return [one for one in held if not one.is_settled]


def the_settled_ones(held: Iterable[Occurrence]) -> list[Occurrence]:
    """`BIL-R20`: the occurrences a member has already answered, by paying or skipping them."""
    return [one for one in held if one.is_settled]
