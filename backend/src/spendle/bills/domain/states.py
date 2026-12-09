"""The state of a date, and the list a member reads next: `BIL-R29` to `BIL-R33`.

`spendle.bills.domain.occurrences` is the date itself and the window a payment has around it; this
is what a member is shown about one — which of the states `BIL-R29` names it is in, the words
`BIL-R31` asks every state to be readable as, and the next thirty days `BIL-R33` lists.

**The states are derived and nothing about them is stored.** Five are read off the date and the
bill it belongs to: a payment (`BIL-R22`), a skip (`BIL-R30`), the window's closing (`BIL-R18`), the
day it is asked about, and the bill's own pause. The sixth is `BIL-R32`'s — a date whose bill is
paused is *shown* as paused — and it is a state rather than a mark drawn beside one, because "SHALL
NOT be `OVERDUE`" says the state is a different thing and not the same one with a note.

**The reading `BIL-R29` leaves open is the days just behind a date.** `R29` calls a date overdue
once "it is past, its window has closed", and due soon when it is "within 7 days ahead" — so a date
two days behind, whose window a payment may still fall in (`BIL-R18`), is neither one by the letter
of the rule. It is due soon here until the window closes: calling it upcoming would say the
opposite of the truth about a bill that has gone by, and calling it overdue would nag about one a
payment may still pay. What decides it is the cadence's own room, which is why a weekly bill's date
three days behind is overdue on the day a monthly bill's is due soon.

**A pause overrides the reading of a date and not a member's own fact.** `R32` is about how a bill
that contributes nothing to the forecast displays (`FCT-R09`), so a date a member has paid or
skipped keeps the state it has — a payment and a skip are facts they gave (`BIL-R29`'s "when a
transaction pays it", `R30`'s mark) — and a date nobody has answered is shown as paused.

**The text is this layer's, and the number in it is the date's.** `R31` asks for text rather than
colour alone, and for the due-soon text to name the days remaining, so `the_state_text` answers with
the words a screen shows and no screen invents them (`SPD-R21`). For a date whose window is still
open behind it, the same number is named with the other sign: the days it has slipped by are the
days a member still has to act on.

**The upcoming list is a list of what nobody has dealt with.** `R33` covers "the next 30 days
ordered by date", and a date a member has paid or skipped is not next: it needs nothing from them,
and naming it as coming would be the one thing that list is not for. A paused bill's dates stay in
it, shown as paused (`R32`). Two bills that fall due on one day are ordered by their descriptions
and then their ids, so the same data gives the same list twice.

**Two readings here are a forecast's, and they differ by one condition.** `counted_as_committed` is
`FCT-R08`'s — the money a period still owes — and `expected_by_the_bill` is `FCT-R15`'s, the same
date read for what the month cost rather than for what is still owed. Both are written here, beside
the states they are read from, so the bills screen and the forecast cannot come to two answers about
one date.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from spendle.bills.domain.bills import Bill, BillState
from spendle.bills.domain.occurrences import Occurrence, is_in_the_past, the_window_of

#: `BIL-R29`: how many days ahead of the day it is asked about a date counts as due soon.
DAYS_A_BILL_IS_DUE_SOON_WITHIN = 7
#: `BIL-R33`: how many days the upcoming list covers, the thirtieth day among them.
DAYS_THE_UPCOMING_LIST_COVERS = 30


class State(StrEnum):
    """`BIL-R29`, `BIL-R32`: what a date is shown as, derived from that date and its bill.

    The first five are `BIL-R29`'s own, in the order that rule reads them: a payment, a skip, a
    window already closed, a date within seven days, and everything still further off. The sixth is
    `BIL-R32`'s: a date whose bill is paused is shown as paused rather than as one of the five.
    """

    UPCOMING = "UPCOMING"
    DUE_SOON = "DUE_SOON"
    PAID = "PAID"
    OVERDUE = "OVERDUE"
    SKIPPED = "SKIPPED"
    PAUSED = "PAUSED"


@dataclass(frozen=True)
class ShownOccurrence:
    """`BIL-R29`, `BIL-R31`: one date with the state it is in and the text a screen shows for it."""

    occurrence: Occurrence
    state: State
    text: str

    @property
    def due_date(self) -> date:
        """The date itself, which the state was read against and a screen names."""
        return self.occurrence.due_date


@dataclass(frozen=True)
class UpcomingEntry:
    """`BIL-R33`: one date of the upcoming list, with the bill it belongs to.

    The five facts `R33` asks an entry to name are all here: the bill, the amount the date expects,
    the date, the state and the account. The amount is the occurrence's own rather than the bill's
    current expectation, which is what `BIL-R35`'s accepted price will move.
    """

    bill: Bill
    shown: ShownOccurrence

    @property
    def due_date(self) -> date:
        """`BIL-R33`: the day this entry falls due on."""
        return self.shown.due_date

    @property
    def state(self) -> State:
        """`BIL-R33`: the state the date is in, derived as every other read derives it."""
        return self.shown.state

    @property
    def text(self) -> str:
        """`BIL-R31`: the state as words, with the days a due-soon one names."""
        return self.shown.text

    @property
    def amount_minor(self) -> int:
        """`BIL-R33`: the amount the date expects, in signed minor units (`SPD-R01`)."""
        return self.shown.occurrence.expected_amount_minor

    @property
    def account_id(self) -> str | None:
        """`BIL-R33`: the account the bill sits on, or nothing for a bill without one."""
        return self.bill.account_id


#: `BIL-R31`: the five states whose text is the state's own name. The due-soon one is built from
#: the days instead, which is the number that requirement asks it to name.
THE_TEXT_OF: dict[State, str] = {
    State.UPCOMING: "Upcoming",
    State.PAID: "Paid",
    State.OVERDUE: "Overdue",
    State.SKIPPED: "Skipped",
    State.PAUSED: "Paused",
}


def the_days_until_due(occurrence: Occurrence, *, on: date) -> int:
    """`BIL-R29`, `BIL-R31`: how many days until this date, and negative once it has gone by.

    The day itself is nought rather than one, which is what a date falling due today reads as, and
    a date behind reads as a negative number of the same size.
    """
    return (occurrence.due_date - on).days


def the_state_of(occurrence: Occurrence, *, bill: Bill, on: date) -> State:
    """`BIL-R29`, `BIL-R32`: which state this date is in on the day it is asked about.

    In the order `R29` reads them: a transaction that pays it, a member's skip, the bill's own
    pause, a window already closed, a date within seven days or one whose window is still open
    behind it, and everything else.
    """
    if occurrence.is_paid:
        return State.PAID
    if occurrence.is_skipped:
        return State.SKIPPED
    if bill.state is BillState.PAUSED:
        return State.PAUSED
    window = the_window_of(occurrence, cadence=bill.cadence)
    if is_in_the_past(occurrence, on=on) and not window.holds(on):
        return State.OVERDUE
    near = the_days_until_due(occurrence, on=on) <= DAYS_A_BILL_IS_DUE_SOON_WITHIN
    if near and window.holds(on):
        return State.DUE_SOON
    return State.UPCOMING


def the_state_text(state: State, *, days_until_due: int) -> str:
    """`BIL-R31`: the words this state is read as, the due-soon one naming the days.

    `R31`'s "SHALL name the days remaining" is the number `days_until_due` carries, and it counts
    single days as "1 day": a date falling due today says so rather than counting zero, and a date
    whose window is still open behind it names the days it has slipped by — the same number with the
    other sign, worded "3 days late" rather than "3 days past"
    (`docs/amendments/000-vision-plain-words-second-pass.md` section 6).
    """
    if state is not State.DUE_SOON:
        return THE_TEXT_OF[state]
    if days_until_due == 0:
        return "Due today"
    days = abs(days_until_due)
    plural = "" if days == 1 else "s"
    if days_until_due > 0:
        return f"Due in {days} day{plural}"
    return f"{days} day{plural} late"


def as_shown(occurrence: Occurrence, *, bill: Bill, on: date) -> ShownOccurrence:
    """`BIL-R29`, `BIL-R31`: this date, the state it is in and the words a screen shows for it."""
    state = the_state_of(occurrence, bill=bill, on=on)
    return ShownOccurrence(
        occurrence=occurrence,
        state=state,
        text=the_state_text(state, days_until_due=the_days_until_due(occurrence, on=on)),
    )


@dataclass(frozen=True)
class BillWithItsNextDate:
    """`BIL-R29`: one bill of a list, with the state of the date it falls due on next.

    The list a member reads answers bills, and the figure that makes one of them urgent is the state
    of its next date — which is why the two travel together rather than as two reads a screen has to
    join by hand. A bill whose every date has been answered has no next date, and `next` is nothing:
    it is a bill with nothing to do rather than a bill in a sixth state (`BIL-R29` names five, and
    `BIL-R32`'s sixth is a bill's own pause).
    """

    bill: Bill
    next: ShownOccurrence | None

    @property
    def due_date(self) -> date | None:
        """The next date itself, or nothing when a member has answered every one of them."""
        return None if self.next is None else self.next.due_date

    @property
    def state(self) -> State | None:
        """`BIL-R29`: the state the next date is in, or nothing when there is no next date."""
        return None if self.next is None else self.next.state

    @property
    def text(self) -> str | None:
        """`BIL-R31`: the state as words, or nothing."""
        return None if self.next is None else self.next.text


def the_next_date_of(
    bill: Bill, *, occurrences: Sequence[Occurrence], on: date
) -> ShownOccurrence | None:
    """`BIL-R29`: the earliest date of this bill a member still has to answer, as it is shown.

    Paid and skipped are both answers (`BIL-R29`, `BIL-R30`), so the next date is the earliest one
    nobody has given either. It may be *behind* the day it is read on: an overdue date is still owed
    (`FCT-R11`), nothing trims it away (`BIL-R16`), and the approved `bills.html` draws one in the
    list. Two dates of one bill cannot share a day (`BIL-R16` writes one row per date), and the id
    breaks even that tie.
    """

    unanswered = [one for one in occurrences if one.bill_id == bill.id and not one.is_settled]
    if not unanswered:
        return None
    soonest = min(unanswered, key=lambda one: (one.due_date, one.id))
    return as_shown(soonest, bill=bill, on=on)


def the_bills_and_their_next_dates(
    *, bills: Sequence[Bill], occurrences: Sequence[Occurrence], on: date
) -> list[BillWithItsNextDate]:
    """`BIL-R29`, `BIL-R33`: every bill with the state of its next date, the soonest due first.

    The order the approved `bills.html` reads in: the bill that falls due soonest is the one a
    member acts on first, ties are separated by description and then id (`the_upcoming_list`'s own
    tie-break, so two lists of one day's bills read the same way), and a bill whose every date is
    answered comes after every bill that has something coming — it has no date to be sorted by, and
    nothing to sort by is not the same as being due soon.
    """

    listed = [
        BillWithItsNextDate(bill=bill, next=the_next_date_of(bill, occurrences=occurrences, on=on))
        for bill in bills
    ]
    return sorted(listed, key=_the_order_a_bill_is_read_in)


def _the_order_a_bill_is_read_in(one: BillWithItsNextDate) -> tuple[int, date, str, str]:
    """The sort key above, written once so the two cases cannot drift apart."""
    if one.next is None:
        return (1, date.max, one.bill.description, one.bill.id)
    return (0, one.next.due_date, one.bill.description, one.bill.id)


def counted_as_committed(occurrence: Occurrence, *, bill: Bill) -> bool:
    """`BIL-R30`, `FCT-R08`: whether the forecast counts this date's amount as committed money.

    `FCT-R08` sums the expected amounts of "the unpaid, non-skipped occurrences ... of every bill
    whose state is `CONFIRMED`", so a settled date contributes nothing, no date of a paused bill
    does (`FCT-R09`), and an overdue one still does — which is `FCT-R11`, and `SPD-R25` behind it.
    """
    return bill.counts_as_committed and not occurrence.is_settled


def expected_by_the_bill(occurrence: Occurrence, *, bill: Bill) -> bool:
    """`FCT-R15`: whether this date counts towards what its month cost the household.

    A projection is the average of a category's monthly spending less the average monthly committed
    amount of the same months, "so a bill already counted as committed is never counted twice" — and
    the money a bill cost in a month is what the bill expected of it, whatever became of the date.
    So a payment counts, because it is the money that left and the spending the average is made of;
    a date nobody has paid yet counts, because it is what that month owed either way; no date of a
    paused bill does (`FCT-R09`); and a date a member skipped does not, because a skip says this one
    is not to be expected or counted (`FCT-R10`).
    """
    return bill.counts_as_committed and not occurrence.is_skipped


def the_upcoming_list(
    *, bills: Sequence[Bill], occurrences: Sequence[Occurrence], on: date
) -> list[UpcomingEntry]:
    """`BIL-R33`: the next thirty days, by date, each entry carrying the bill it belongs to.

    A date is in the list when nobody has settled it and the day it is asked about reaches it: the
    list starts at the day itself rather than behind it, because a date that has gone by is not
    coming. The order is the date's, and two bills falling due on one day are separated by their
    descriptions and then their ids, so a screen sorting by hand cannot disagree with this one.
    """
    by_id = {bill.id: bill for bill in bills}
    last_day = on + timedelta(days=DAYS_THE_UPCOMING_LIST_COVERS)
    coming = [
        UpcomingEntry(bill=by_id[one.bill_id], shown=as_shown(one, bill=by_id[one.bill_id], on=on))
        for one in occurrences
        if one.bill_id in by_id and not one.is_settled and on <= one.due_date <= last_day
    ]
    return sorted(coming, key=lambda entry: (entry.due_date, entry.bill.description, entry.bill.id))
