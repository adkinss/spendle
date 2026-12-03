"""The state of a date, and the list a member reads next: slice 5.5 of `PLAN.md`.

These are `BIL-R29` to `BIL-R33` as arithmetic over records: the five states a date's own facts are
derived into, the state `BIL-R32` shows a paused bill's dates in, the text `BIL-R31` asks every
state to be readable as, and the thirty days `BIL-R33`'s list covers. Nothing here reads a
database, a clock or a setting: the bill, the dates and the day are passed in.

**The reading `BIL-R29` leaves to this slice has a test of its own.** `R29` puts `OVERDUE` at the
closing of a date's window and asks for `DUE_SOON` "within 7 days ahead", so a date a few days
behind, whose window a payment may still fall in (`BIL-R18`), is neither one by the letter of the
rule. `test_BIL_R29_a_date_a_payment_may_still_pay_is_due_soon_and_not_upcoming` holds the answer
taken here — it is due soon until the window closes — and the same test holds the weekly bill that
*is* overdue on the same day, so what decides the state is the cadence's own room rather than a
number this file chose.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

from spendle.bills.domain.bills import (
    DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    Bill,
    bill_added_by_hand,
    paused,
    resumed,
)
from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.occurrences import Occurrence
from spendle.bills.domain.states import (
    DAYS_A_BILL_IS_DUE_SOON_WITHIN,
    DAYS_THE_UPCOMING_LIST_COVERS,
    BillWithItsNextDate,
    State,
    counted_as_committed,
    the_bills_and_their_next_dates,
    the_days_until_due,
    the_next_date_of,
    the_state_of,
    the_state_text,
    the_upcoming_list,
)

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
TODAY = date(2026, 12, 1)
HOUSEHOLD = "household-smiths"
MEMBER = "member-alex"
CHECKING = "account-checking"


def a_bill(
    *,
    id: str = "bill-1",
    description: str = "GYM",
    account_id: str | None = CHECKING,
    cadence: Cadence | None = Cadence.MONTHLY,
    expected_amount_minor: int = -1599,
) -> Bill:
    """A bill made by hand, the way `BIL-R13`'s act makes one."""
    return bill_added_by_hand(
        id=id,
        household_id=HOUSEHOLD,
        member_id=MEMBER,
        now=NOW,
        description=description,
        expected_amount_minor=expected_amount_minor,
        cadence=cadence,
        next_due_date=TODAY,
        account_id=account_id,
        amount_tolerance_percent=DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    )


def an_occurrence(
    due_date: date,
    *,
    bill_id: str = "bill-1",
    amount_minor: int = -1599,
    paid: str | None = None,
    skipped: bool = False,
) -> Occurrence:
    """One date of a bill, as the table holds it."""
    return Occurrence(
        id=f"occurrence-{bill_id}-{due_date.isoformat()}",
        bill_id=bill_id,
        due_date=due_date,
        expected_amount_minor=amount_minor,
        paid_transaction_id=paid,
        skipped_at=NOW if skipped else None,
        skipped_by_member_id=MEMBER if skipped else None,
        created_at=NOW,
    )


def the_days_of(due_dates: list[date], *, bill_id: str = "bill-1") -> list[Occurrence]:
    """One row per date, in the order they were written."""
    return [an_occurrence(when, bill_id=bill_id) for when in due_dates]


def test_BIL_R29_the_five_states_a_date_is_derived_into() -> None:
    """`BIL-R29`: upcoming, due soon, paid, overdue and skipped, each from the date's own facts.

    One monthly bill, and the date moved condition by condition: twenty days ahead is upcoming,
    three days ahead is due soon, ten days past is overdue — seven days either side plus a day, so
    the window `BIL-R18` gives is closed — a date a transaction pays is paid, and one a member has
    skipped is skipped. All five come from the same call, so a rule that answered with a state
    another requirement names fails here rather than in whichever scenario noticed.
    """
    bill = a_bill()
    assert the_state_of(an_occurrence(date(2026, 12, 21)), bill=bill, on=TODAY) is State.UPCOMING
    assert the_state_of(an_occurrence(date(2026, 12, 4)), bill=bill, on=TODAY) is State.DUE_SOON
    assert the_state_of(an_occurrence(date(2026, 11, 21)), bill=bill, on=TODAY) is State.OVERDUE
    assert (
        the_state_of(an_occurrence(date(2026, 11, 21), paid="transaction-1"), bill=bill, on=TODAY)
        is State.PAID
    )
    assert (
        the_state_of(an_occurrence(date(2026, 11, 21), skipped=True), bill=bill, on=TODAY)
        is State.SKIPPED
    )


def test_BIL_R29_a_date_a_payment_may_still_pay_is_due_soon_and_not_upcoming() -> None:
    """`BIL-R29`: the reading this slice takes about the days just behind a date.

    `R29` calls a date overdue once "it is past, its window has closed", and due soon when it is
    "within 7 days ahead", so a date three days behind a monthly bill — whose window is seven days
    either side (`BIL-R18`) — is neither one by the letter of the rule: calling it upcoming would
    say the opposite of the truth about a bill that has gone by, and calling it overdue would nag
    about one a payment may still pay. It is due soon until the window closes, which is the answer
    the member needs: there is still time. The same day is overdue for a weekly bill, whose window
    is two days either side, so what decides the state is the cadence rather than a number this
    test chose.
    """
    monthly = a_bill()
    weekly = a_bill(cadence=Cadence.WEEKLY)
    slipped = an_occurrence(date(2026, 11, 28))
    assert the_days_until_due(slipped, on=TODAY) == -3
    assert the_state_of(slipped, bill=monthly, on=TODAY) is State.DUE_SOON
    assert the_state_of(slipped, bill=weekly, on=TODAY) is State.OVERDUE


def test_BIL_R29_the_seventh_day_ahead_is_due_soon_and_the_eighth_is_upcoming() -> None:
    """`BIL-R29`: "within 7 days", at both ends of the room, and the day itself is due soon.

    The day a date falls due is neither past nor far: a payment may still pay it (`BIL-R22`), and
    the text says so rather than counting it as nothing at all.
    """
    bill = a_bill()
    within = date(2026, 12, 1) + timedelta(days=DAYS_A_BILL_IS_DUE_SOON_WITHIN)
    beyond = within + timedelta(days=1)
    assert the_state_of(an_occurrence(TODAY), bill=bill, on=TODAY) is State.DUE_SOON
    assert the_state_of(an_occurrence(within), bill=bill, on=TODAY) is State.DUE_SOON
    assert the_state_of(an_occurrence(beyond), bill=bill, on=TODAY) is State.UPCOMING


def test_BIL_R32_a_paused_bills_date_is_shown_as_paused_and_never_overdue() -> None:
    """`BIL-R32`: the pause is the state a screen shows, ahead of a date and long after it.

    "SHALL NOT be `OVERDUE`" is what makes the pause a state of its own rather than a mark beside
    one: a date ten days behind a paused bill is `PAUSED` where the same date of a confirmed bill
    is `OVERDUE`, and a date twenty days ahead is `PAUSED` where its confirmed twin is `UPCOMING`.
    Resuming the bill puts both back, so nothing about the pause was written into the rows.
    """
    stopped = paused(a_bill())
    counting_again = resumed(stopped)
    behind = an_occurrence(date(2026, 11, 21))
    ahead = an_occurrence(date(2026, 12, 21))
    assert the_state_of(behind, bill=stopped, on=TODAY) is State.PAUSED
    assert the_state_of(ahead, bill=stopped, on=TODAY) is State.PAUSED
    assert the_state_of(behind, bill=counting_again, on=TODAY) is State.OVERDUE
    assert the_state_of(ahead, bill=counting_again, on=TODAY) is State.UPCOMING


def test_BIL_R32_a_paused_bills_paid_or_skipped_date_keeps_the_fact_the_member_made() -> None:
    """`BIL-R32`, read: a pause changes what is shown about a date nobody has answered.

    A payment and a skip are facts a member has already given (`BIL-R30`), and `R32` is about how a
    bill that contributes nothing to the forecast displays: drawing a paid date as paused would
    hide a payment that happened. So the pause overrides the two states that are read off a date
    and leaves the two a member made, which is the reading taken here and written beside the rule
    in `spendle.bills.domain.states`.
    """
    stopped = paused(a_bill())
    assert (
        the_state_of(an_occurrence(TODAY, paid="transaction-1"), bill=stopped, on=TODAY)
        is State.PAID
    )
    assert the_state_of(an_occurrence(TODAY, skipped=True), bill=stopped, on=TODAY) is State.SKIPPED


def test_BIL_R30_a_skipped_date_is_not_counted_as_committed() -> None:
    """`BIL-R30`, `FCT-R08`: the skip's whole point, with the three controls beside it.

    The dates of one confirmed bill: an open one is counted, the one a member has skipped is not,
    and neither is one a transaction has paid. The date of a paused bill is not counted either —
    `FCT-R09` leaves the whole bill out — and an overdue date is, because `FCT-R11` keeps a bill
    that has gone by in the picture rather than letting it vanish (`SPD-R25`).
    """
    bill = a_bill()
    stopped = paused(a_bill(id="bill-2"))
    skipped = an_occurrence(date(2026, 12, 21), skipped=True)
    paid = an_occurrence(date(2026, 12, 21), paid="transaction-1")
    of_a_paused_bill = an_occurrence(date(2026, 12, 21), bill_id="bill-2")
    assert counted_as_committed(an_occurrence(date(2026, 12, 21)), bill=bill) is True
    assert counted_as_committed(skipped, bill=bill) is False
    assert counted_as_committed(paid, bill=bill) is False
    assert counted_as_committed(an_occurrence(date(2026, 11, 1)), bill=bill) is True
    assert counted_as_committed(of_a_paused_bill, bill=stopped) is False


def test_BIL_R31_every_state_has_a_text_of_its_own() -> None:
    """`BIL-R31`, `SPD-R34`: six states, six texts, no two alike — a state is never color alone.

    Every state is read as words rather than left to a colour, and no two states share one: a
    screen that drew the same sentence for `DUE_SOON` and `OVERDUE` would be telling the member the
    same thing about two different situations.
    """
    said = {state: the_state_text(state, days_until_due=3) for state in State}
    assert len(said) == len(State)
    assert all(words.strip() for words in said.values()), said
    assert len(set(said.values())) == len(State), said


def test_BIL_R31_the_due_soon_text_names_the_days_remaining() -> None:
    """`BIL-R31`: the one state whose text carries a number, and both signs of it.

    The days are counted to the date: nought is today, one is worded "1 day" rather than "1 days",
    and a date whose window is still open behind it names the days it has slipped by — the same
    number with the other sign, which is the half of it a member acts on.
    """
    assert the_state_text(State.DUE_SOON, days_until_due=0) == "Due today"
    assert the_state_text(State.DUE_SOON, days_until_due=1) == "Due in 1 day"
    assert the_state_text(State.DUE_SOON, days_until_due=3) == "Due in 3 days"
    assert the_state_text(State.DUE_SOON, days_until_due=-1) == "1 day past"
    assert the_state_text(State.DUE_SOON, days_until_due=-3) == "3 days past"


def test_BIL_R33_the_upcoming_list_covers_thirty_days_in_date_order() -> None:
    """`BIL-R33`: the next thirty days, in date order, and every fact an entry names.

    Four dates, written out of order: today, twelve days ahead, the thirtieth day — inside, since
    the list covers thirty days — and the thirty-first, which is not. Each entry carries the bill,
    the amount the date expects, the date, the state and the account, which is the list `R33`
    names, and the text `R31` asks for as well, because a screen that wrote its own words for a
    state would be inventing what the state is (`SPD-R21`).
    """
    bill = a_bill(expected_amount_minor=-1599)
    last_day = date(2026, 12, 1) + timedelta(days=DAYS_THE_UPCOMING_LIST_COVERS)
    beyond = last_day + timedelta(days=1)
    listed = the_upcoming_list(
        bills=[bill],
        occurrences=the_days_of([date(2026, 12, 13), beyond, TODAY, last_day]),
        on=TODAY,
    )
    assert [entry.due_date for entry in listed] == [TODAY, date(2026, 12, 13), last_day]
    assert [entry.state for entry in listed] == [State.DUE_SOON, State.UPCOMING, State.UPCOMING]
    first = listed[0]
    assert first.bill.id == "bill-1"
    assert first.amount_minor == -1599
    assert first.account_id == CHECKING
    assert first.text == "Due today"


def test_BIL_R33_two_bills_due_on_one_day_are_ordered_by_the_bill_they_belong_to() -> None:
    """`BIL-R33`: "ordered by date", and the tie two bills can make, settled the same way twice.

    The date is the rule's; a tie is not. Two bills falling due on one day are ordered by their
    descriptions and then by their ids, which is an order a screen can rely on rather than one the
    database happened to hand back — and the same order whichever way the two lists arrive.
    """
    earlier = a_bill(id="bill-1", description="GYM")
    later = a_bill(id="bill-2", description="ZOO")
    on_one_day = [an_occurrence(TODAY, bill_id="bill-2"), an_occurrence(TODAY, bill_id="bill-1")]
    listed = the_upcoming_list(bills=[later, earlier], occurrences=on_one_day, on=TODAY)
    assert [entry.bill.description for entry in listed] == ["GYM", "ZOO"]
    assert listed == the_upcoming_list(bills=[earlier, later], occurrences=on_one_day, on=TODAY)


def test_BIL_R33_the_list_leaves_out_the_dates_a_member_has_already_answered() -> None:
    """`BIL-R33`, read: a list of what is coming holds what nobody has dealt with yet.

    `R33` names the state of every entry, and `R29`'s paid and skipped are states as well, so the
    list could hold them — but a date a member has paid or skipped needs nothing from them, and
    showing it as coming would be the one thing this list is not for. `BIL-R32`'s paused dates stay
    in it, shown as paused, which is what the middle of this test holds.
    """
    bill = a_bill()
    stopped = paused(a_bill(id="bill-2"))
    paid = an_occurrence(date(2026, 12, 6), paid="transaction-1")
    skipped = an_occurrence(date(2026, 12, 7), skipped=True)
    of_a_paused_bill = an_occurrence(date(2026, 12, 8), bill_id="bill-2")
    listed = the_upcoming_list(
        bills=[bill, stopped],
        occurrences=[an_occurrence(date(2026, 12, 5)), paid, skipped, of_a_paused_bill],
        on=TODAY,
    )
    assert [entry.due_date for entry in listed] == [date(2026, 12, 5), date(2026, 12, 8)]
    assert [entry.state for entry in listed] == [State.DUE_SOON, State.PAUSED]


def test_BIL_R29_the_next_date_of_a_bill_is_the_earliest_nobody_has_answered() -> None:
    """`BIL-R29`, read for a list: which date of a bill is "the next one".

    `R29` is asked of one date and a list of bills asks it of each bill's next one. The next date is
    the earliest a member still has to answer — paid and skipped are both answers (`BIL-R29`,
    `BIL-R30`) — and it may be *behind* the day it is read on: `FCT-R11` counts an overdue date as
    still owed, and the approved `bills.html` draws one as overdue in the list rather than hiding
    it. A bill whose every date is answered has no next date at all, and says so by answering
    nothing.
    """
    bill = a_bill()
    dates = the_days_of([date(2026, 11, 21), date(2026, 12, 21), date(2027, 1, 21)])

    soonest = the_next_date_of(bill, occurrences=dates, on=TODAY)
    assert soonest is not None
    assert soonest.due_date == date(2026, 11, 21)
    assert soonest.state is State.OVERDUE

    before_the_new_year = date(2027, 1, 1)
    answered = [
        replace(one, paid_transaction_id="transaction-1")
        if one.due_date < before_the_new_year
        else one
        for one in dates
    ]
    later = the_next_date_of(bill, occurrences=answered, on=TODAY)
    assert later is not None
    assert later.due_date == date(2027, 1, 21)

    all_answered = [replace(one, paid_transaction_id="transaction-1") for one in dates]
    assert the_next_date_of(bill, occurrences=all_answered, on=TODAY) is None
    assert the_next_date_of(bill, occurrences=[], on=TODAY) is None


def test_BIL_R33_the_bills_come_due_soonest_first_and_a_settled_one_comes_last() -> None:
    """The order the list is read in: soonest first, ties by description then id, nothing left last.

    `BIL-R33` fixes the order of the upcoming list and says nothing about a list of bills, so this
    is the reading the approved `bills.html` draws: the same tie-break `the_upcoming_list` uses, so
    two bills falling due on one day always read the same way twice. A bill whose every date is
    answered has nothing to sort by and comes after every bill that has something coming.
    """
    gym = a_bill(id="bill-1", description="GYM")
    zoo = a_bill(id="bill-2", description="ZOO")
    settled = a_bill(id="bill-3", description="AARDVARK")
    listed = the_bills_and_their_next_dates(
        bills=[zoo, settled, gym],
        occurrences=[
            an_occurrence(date(2026, 12, 21), bill_id="bill-2"),
            an_occurrence(date(2026, 12, 5), bill_id="bill-1"),
            an_occurrence(date(2026, 12, 5), bill_id="bill-3", paid="transaction-1"),
        ],
        on=TODAY,
    )
    assert [one.bill.description for one in listed] == ["GYM", "ZOO", "AARDVARK"]
    assert [one.next.due_date if one.next is not None else None for one in listed] == [
        date(2026, 12, 5),
        date(2026, 12, 21),
        None,
    ]
    assert listed == the_bills_and_their_next_dates(
        bills=[gym, zoo, settled],
        occurrences=[
            an_occurrence(date(2026, 12, 5), bill_id="bill-3", paid="transaction-1"),
            an_occurrence(date(2026, 12, 5), bill_id="bill-1"),
            an_occurrence(date(2026, 12, 21), bill_id="bill-2"),
        ],
        on=TODAY,
    )
    assert isinstance(listed[0], BillWithItsNextDate)
