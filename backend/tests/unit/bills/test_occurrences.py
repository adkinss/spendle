"""The dates a confirmed bill falls due on, without a database: slice 5.3 of `PLAN.md`.

These are `BIL-R16` to `BIL-R21` as arithmetic: how many months a bill looks ahead and where that
ends, the clamp a month that cannot hold the day takes (`BIL-R17`), the one date a one-off carries
(`BIL-R13`), the room a payment has either side of a date (`BIL-R18`), which of a bill's occurrences
are already past, whether a row is settled, and the day a bill keeps when a February cannot hold it.

Nothing here reads a database or a clock: the dates are worked out from the bill and the day, and
the day an occurrence is read against is passed in, which is what makes every edge testable.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from spendle.bills.domain.bills import (
    Bill,
    BillChanges,
    BillState,
    bill_added_by_hand,
    changed,
    paused,
    resumed,
)
from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.errors import BillAlreadyPaused, BillNotPaused
from spendle.bills.domain.occurrences import (
    DAYS_A_PAYMENT_HAS_AROUND_A_DATE,
    DAYS_A_SHORT_CADENCE_HAS_AROUND_A_DATE,
    MONTHS_A_BILL_LOOKS_AHEAD,
    Occurrence,
    an_occurrence_of,
    is_in_the_past,
    the_dates_of,
    the_day_to_count_from,
    the_open_ones,
    the_settled_ones,
    the_window_of,
)

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
HOUSEHOLD = "household-smiths"
MEMBER = "member-alex"
CHECKING = "account-checking"


def a_bill(
    *,
    cadence: Cadence | None = Cadence.MONTHLY,
    next_due_date: date = date(2027, 1, 31),
    expected_amount_minor: int = -1599,
    candidate_id: str | None = None,
) -> Bill:
    """A bill made by hand, the way `BIL-R13`'s act makes one, from a candidate when named."""
    made = bill_added_by_hand(
        id="bill-1",
        household_id=HOUSEHOLD,
        member_id=MEMBER,
        now=NOW,
        description="GYM",
        expected_amount_minor=expected_amount_minor,
        cadence=cadence,
        next_due_date=next_due_date,
        account_id=CHECKING,
    )
    return made if candidate_id is None else replace(made, candidate_id=candidate_id)


def an_occurrence(due_date: date, *, paid: str | None = None, skipped: bool = False) -> Occurrence:
    """One row of a schedule, as the table holds it."""
    return Occurrence(
        id=f"occurrence-{due_date.isoformat()}",
        bill_id="bill-1",
        due_date=due_date,
        expected_amount_minor=-1599,
        paid_transaction_id=paid,
        skipped_at=NOW if skipped else None,
        skipped_by_member_id=MEMBER if skipped else None,
        created_at=NOW,
    )


def test_BIL_R16_a_bill_looks_twelve_months_ahead_from_its_first_due_date() -> None:
    """`BIL-R16`: the occurrences run from the first due date forward for twelve months.

    Twelve months is the window, so a monthly bill holds the twelve dates beginning on its first one
    and the date twelve months on is the first one not written — which is what keeps a monthly bill
    at twelve rather than thirteen, a quarterly bill at four and an annual bill at one.
    """
    monthly = the_dates_of(a_bill(next_due_date=date(2027, 1, 5)), day=5)
    quarterly = the_dates_of(
        a_bill(cadence=Cadence.QUARTERLY, next_due_date=date(2027, 1, 5)), day=5
    )
    annual = the_dates_of(a_bill(cadence=Cadence.ANNUAL, next_due_date=date(2027, 1, 5)), day=5)
    weekly = the_dates_of(a_bill(cadence=Cadence.WEEKLY, next_due_date=date(2027, 1, 5)), day=5)
    fortnightly = the_dates_of(
        a_bill(cadence=Cadence.FORTNIGHTLY, next_due_date=date(2027, 1, 5)), day=5
    )

    assert monthly[:3] == [date(2027, 1, 5), date(2027, 2, 5), date(2027, 3, 5)]
    assert monthly[-1] == date(2027, 12, 5)
    assert (len(monthly), len(quarterly), len(annual)) == (12, 4, 1)
    assert quarterly == [date(2027, 1, 5), date(2027, 4, 5), date(2027, 7, 5), date(2027, 10, 5)]
    assert (len(weekly), len(fortnightly)) == (53, 27)
    assert (monthly, quarterly, annual, weekly, fortnightly) == (
        the_dates_of(a_bill(next_due_date=date(2027, 1, 5)), day=5),
        the_dates_of(a_bill(cadence=Cadence.QUARTERLY, next_due_date=date(2027, 1, 5)), day=5),
        the_dates_of(a_bill(cadence=Cadence.ANNUAL, next_due_date=date(2027, 1, 5)), day=5),
        the_dates_of(a_bill(cadence=Cadence.WEEKLY, next_due_date=date(2027, 1, 5)), day=5),
        the_dates_of(a_bill(cadence=Cadence.FORTNIGHTLY, next_due_date=date(2027, 1, 5)), day=5),
    ), "the arithmetic is the same every time it is read"
    assert MONTHS_A_BILL_LOOKS_AHEAD == 12


def test_BIL_R13_a_one_off_bill_has_exactly_one_date() -> None:
    """`BIL-R13`: "a one-off, which carries no cadence and exactly one due date"."""
    one_off = a_bill(cadence=None, next_due_date=date(2027, 2, 1))

    assert the_dates_of(one_off, day=1) == [date(2027, 2, 1)]


def test_BIL_R17_a_month_that_cannot_hold_the_day_takes_its_last_one() -> None:
    """`BIL-R17`: "a bill dated the 31st SHALL therefore fall on 30 April and 28 February".

    The day is kept across the clamp: February takes the 28th, and March is the 31st again rather
    than the 28th drifting forward for the rest of the bill's life. A leap year's February takes
    the 29th.
    """
    ordinary = the_dates_of(a_bill(next_due_date=date(2027, 1, 31)), day=31)
    leap = the_dates_of(a_bill(next_due_date=date(2028, 1, 31)), day=31)

    assert ordinary[:4] == [
        date(2027, 1, 31),
        date(2027, 2, 28),
        date(2027, 3, 31),
        date(2027, 4, 30),
    ]
    assert leap[:4] == [
        date(2028, 1, 31),
        date(2028, 2, 29),
        date(2028, 3, 31),
        date(2028, 4, 30),
    ]
    assert all(one.day in (30, 31) or one.month == 2 for one in ordinary + leap)


def test_BIL_R18_the_window_is_seven_days_or_two() -> None:
    """`BIL-R18`: seven days either side for monthly, quarterly and annual; two for the short two.

    A one-off has no cadence of its own, and the reading taken here — written where it is decided —
    is the wider of the two windows: a one-off is a single payment rather than the fast rhythm the
    narrow window is for, and no window at all would leave it unmatchable.
    """
    windows = {
        cadence: the_window_of(an_occurrence(date(2027, 1, 5)), cadence=cadence)
        for cadence in (Cadence.WEEKLY, Cadence.FORTNIGHTLY, Cadence.MONTHLY, Cadence.QUARTERLY)
    }
    annual = the_window_of(an_occurrence(date(2027, 1, 5)), cadence=Cadence.ANNUAL)
    one_off = the_window_of(an_occurrence(date(2027, 1, 5)), cadence=None)

    assert windows[Cadence.MONTHLY].starts_on == date(2026, 12, 29)
    assert windows[Cadence.MONTHLY].ends_on == date(2027, 1, 12)
    assert windows[Cadence.WEEKLY].starts_on == date(2027, 1, 3)
    assert windows[Cadence.WEEKLY].ends_on == date(2027, 1, 7)
    assert windows[Cadence.FORTNIGHTLY] == windows[Cadence.WEEKLY]
    assert windows[Cadence.QUARTERLY] == windows[Cadence.MONTHLY]
    assert annual == windows[Cadence.MONTHLY]
    assert one_off == windows[Cadence.MONTHLY]
    assert (DAYS_A_PAYMENT_HAS_AROUND_A_DATE, DAYS_A_SHORT_CADENCE_HAS_AROUND_A_DATE) == (7, 2)


def test_BIL_R18_a_payment_six_days_early_is_inside_one_window_and_not_the_other() -> None:
    """`BIL-R18` read on its own: the date six days before an occurrence, per cadence.

    This is `BIL-S16`'s contrast with the paying act left out: which transaction `BIL-R22` may pay
    with is slice 5.4's, and which dates it may fall on is this one.
    """
    early = date(2027, 1, 4)

    assert the_window_of(an_occurrence(date(2027, 1, 10)), cadence=Cadence.MONTHLY).holds(early)
    assert not the_window_of(an_occurrence(date(2027, 1, 10)), cadence=Cadence.WEEKLY).holds(early)


def test_BIL_R16_the_occurrences_already_past_are_told_from_the_rest() -> None:
    """`BIL-R16`: "SHALL mark the ones already past", read against the day it is asked about.

    The mark is the date rather than a column, because `BIL-R29` derives every state and `FCT-R11`
    counts an overdue occurrence until it is paid or skipped — so a past date is kept in the
    schedule and nothing trims it away.
    """
    past = an_occurrence(date(2026, 11, 5))
    today = an_occurrence(date(2026, 12, 1))
    ahead = an_occurrence(date(2026, 12, 2))

    assert is_in_the_past(past, on=date(2026, 12, 1))
    assert not is_in_the_past(today, on=date(2026, 12, 1)), "today is not past yet"
    assert not is_in_the_past(ahead, on=date(2026, 12, 1))


def test_BIL_R16_an_occurrence_expects_the_bill_s_own_amount() -> None:
    """`BIL-R16` with `SPD-R01`: the amount is the signed one the bill expects, from its first row.

    An occurrence keeps the amount it was written with, which is what makes `BIL-R35`'s accepted
    price a change to the open ones rather than a rewrite of the whole history.
    """
    bill = a_bill(expected_amount_minor=-1750)
    one = an_occurrence_of(bill, id="occurrence-1", due_date=date(2027, 1, 31), on=NOW)

    assert one.expected_amount_minor == -1750
    assert (one.bill_id, one.due_date, one.created_at) == ("bill-1", date(2027, 1, 31), NOW)
    assert (one.paid_transaction_id, one.skipped_at) == (None, None)
    assert not one.is_paid
    assert not one.is_skipped
    assert not one.is_settled


def test_BIL_R03_the_day_a_bill_keeps_comes_from_its_group_when_it_came_from_one() -> None:
    """`BIL-R03` with `BIL-R17`: the largest day the family's own rows show, and the date when there
    is no family.

    A bill confirmed from a 31st group whose next due date a February clamped to the 28th keeps the
    31st for every later month; a bill a member made by hand keeps the day of the date they stated,
    and a change that names a date is that date's own day (`BIL-R19`).
    """
    offered = a_bill(next_due_date=date(2027, 2, 28), candidate_id="candidate-1")
    by_hand = a_bill(next_due_date=date(2027, 2, 28))

    assert the_day_to_count_from(offered, from_the_candidate=31) == 31
    assert the_day_to_count_from(offered, from_the_candidate=None) == 28
    assert the_day_to_count_from(by_hand, from_the_candidate=None) == 28
    assert the_day_to_count_from(by_hand, from_the_candidate=5) == 5


def test_BIL_R20_the_settled_occurrences_are_told_from_the_open_ones() -> None:
    """`BIL-R20` with `BIL-R30`: what a recomputation leaves alone, and what it works out again.

    Two of the five states are a member's own settled facts about a date — a paid occurrence and one
    they skipped — so both are kept; the rest are the bill's projection and are recomputed.
    """
    held = [
        an_occurrence(date(2027, 1, 5), paid="transaction-1"),
        an_occurrence(date(2027, 2, 5), skipped=True),
        an_occurrence(date(2027, 3, 5)),
        an_occurrence(date(2027, 4, 5)),
    ]

    assert [one.due_date for one in the_settled_ones(held)] == [
        date(2027, 1, 5),
        date(2027, 2, 5),
    ]
    assert [one.due_date for one in the_open_ones(held)] == [date(2027, 3, 5), date(2027, 4, 5)]
    assert the_settled_ones(held)[0].is_paid
    assert the_settled_ones(held)[1].is_skipped
    assert the_open_ones([]) == []
    assert the_settled_ones([]) == []


def test_BIL_R21_pausing_and_resuming_are_one_act_each() -> None:
    """`BIL-R21`: "SHALL be pausable ... and SHALL be resumable", each named once.

    A paused bill stops being counted as committed (`FCT-R08`, `FCT-R09`) and keeps every fact it
    had, including the id, the dates and the moment it was made. Pausing a paused bill and resuming
    one that is not paused are refused by this slice rather than recorded as acts that did nothing.
    """
    bill = a_bill()

    assert bill.counts_as_committed
    stopped = paused(bill)
    assert stopped.state is BillState.PAUSED
    assert not stopped.counts_as_committed
    assert (stopped.id, stopped.next_due_date, stopped.created_at) == (
        bill.id,
        bill.next_due_date,
        bill.created_at,
    )
    assert resumed(stopped) == bill

    with pytest.raises(BillAlreadyPaused) as twice:
        paused(stopped)
    with pytest.raises(BillNotPaused) as early:
        resumed(bill)

    assert twice.value.code == "bill_already_paused"
    assert early.value.code == "bill_not_paused"
    assert paused(changed(bill, BillChanges())).state is BillState.PAUSED
