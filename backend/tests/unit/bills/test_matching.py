"""Matching a payment to a due date, without a database: slice 5.4 of `PLAN.md`.

These are `BIL-R22` to `BIL-R24` and `BIL-R27` as arithmetic over records: the six conditions a
transaction and a date both have to meet, the room `BIL-R23` gives an amount and the exact match a
bill may require, which of two dates one transaction pays and which of two transactions pays a
date (`BIL-R24`), the pair a member has unmatched (`BIL-R27`), and the readings this slice takes
where the spec is silent — a date a member skipped is not paid, and a paused bill's dates still
are.

Nothing here reads a database, a clock or a setting: the bill, the dates and the rows are passed
in, which is what makes every edge testable.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from spendle.bills.domain.bills import (
    DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    EXACT_MATCH_PERCENT,
    Bill,
    bill_added_by_hand,
    paused,
)
from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.matching import (
    Condition,
    OpenDate,
    Payment,
    is_within_the_tolerance,
    pays,
    the_conditions_a_row_failed,
    the_merchant_form,
    the_payments_of,
    the_room_in_minor_units,
)
from spendle.bills.domain.occurrences import Occurrence
from spendle.shared.domain.matching import MatchableRow

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
HOUSEHOLD = "household-smiths"
MEMBER = "member-alex"
CHECKING = "account-checking"
SAVINGS = "account-savings"


def a_bill(
    *,
    account_id: str | None = CHECKING,
    match_text: str = "GYM",
    tolerance_percent: int = DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    cadence: Cadence | None = Cadence.MONTHLY,
    expected_amount_minor: int = -1599,
    next_due_date: date = date(2027, 1, 5),
) -> Bill:
    """A bill made by hand, the way `BIL-R13`'s act makes one."""
    return bill_added_by_hand(
        id="bill-1",
        household_id=HOUSEHOLD,
        member_id=MEMBER,
        now=NOW,
        description="GYM",
        expected_amount_minor=expected_amount_minor,
        cadence=cadence,
        next_due_date=next_due_date,
        account_id=account_id,
        match_text=match_text,
        amount_tolerance_percent=tolerance_percent,
    )


def an_occurrence(
    due_date: date,
    *,
    amount_minor: int = -1599,
    paid: str | None = None,
    skipped: bool = False,
) -> Occurrence:
    """One date of a bill, as the table holds it."""
    return Occurrence(
        id=f"occurrence-{due_date.isoformat()}",
        bill_id="bill-1",
        due_date=due_date,
        expected_amount_minor=amount_minor,
        paid_transaction_id=paid,
        skipped_at=NOW if skipped else None,
        skipped_by_member_id=MEMBER if skipped else None,
        created_at=NOW,
    )


def a_row(
    *,
    id: str = "transaction-1",
    account_id: str = CHECKING,
    posted_date: date = date(2027, 1, 6),
    amount_minor: int = -1599,
    description: str = "GYM",
    left_out_of_reports: bool = False,
) -> MatchableRow:
    """One transaction as matching reads it: the text its own source wrote."""
    return MatchableRow(
        transaction_id=id,
        account_id=account_id,
        posted_date=posted_date,
        amount_minor=amount_minor,
        description=description,
        left_out_of_reports=left_out_of_reports,
    )


def a_date(bill: Bill, occurrence: Occurrence) -> OpenDate:
    """One open date, with the bill whose date it is."""
    return OpenDate(bill=bill, occurrence=occurrence)


def test_BIL_R22_a_payment_needs_all_six_conditions() -> None:
    """`BIL-R22`: the same account, the tolerance, the text, the window, an open date, no flag.

    Every clause is mutated on its own against one date that a good row pays, so a rule that
    dropped one of them fails here rather than in whichever scenario happens to notice.
    """
    bill = a_bill()
    date_ = an_occurrence(date(2027, 1, 5))

    assert pays(bill, date_, a_row())

    assert not pays(bill, date_, a_row(account_id=SAVINGS)), "another account"
    assert not pays(bill, date_, a_row(amount_minor=-1800)), "outside the tolerance"
    assert not pays(bill, date_, a_row(description="SWIMMING")), "the text is not the bill's"
    assert not pays(bill, date_, a_row(posted_date=date(2027, 1, 20))), "outside the window"
    assert not pays(bill, an_occurrence(date(2027, 1, 5), paid="transaction-9"), a_row()), (
        "already paid"
    )
    assert not pays(bill, date_, a_row(left_out_of_reports=True)), "marked leave out of reports"


def test_BIL_R22_the_match_text_is_looked_for_in_the_row_s_merchant() -> None:
    """`BIL-R22` with `ACC-R24`: a bill's text is found in the row's own merchant form.

    `BIL-R01` groups a repeating payment by the merchant `ACC-R24` makes of a description, and
    `BIL-R14` makes a confirmed bill's match text that very merchant — so both sides of this
    comparison are read in one form, and punctuation and case cannot part a bill from the rows it
    was found among. A text whose own form is nothing matches nothing, rather than everything.
    """
    coffee = a_bill(match_text="Sq Coffee Co.", expected_amount_minor=-450)
    date_ = an_occurrence(date(2027, 1, 5), amount_minor=-450)
    row = a_row(description="SQ *COFFEE CO 104", amount_minor=-450, posted_date=date(2027, 1, 5))

    assert the_merchant_form("Sq *Coffee Co.") == "SQ COFFEE CO"
    assert the_merchant_form("  gYm  ") == "GYM"
    assert pays(coffee, date_, row)
    assert pays(a_bill(match_text="COFFEE", expected_amount_minor=-450), date_, row), (
        "a member's shorter text is enough"
    )
    assert not pays(a_bill(match_text="CAFE", expected_amount_minor=-450), date_, row)
    assert not pays(a_bill(match_text="!!!"), an_occurrence(date(2027, 1, 5)), a_row())


def test_BIL_R23_ten_per_cent_is_the_default_and_nought_is_the_exact_match() -> None:
    """`BIL-R23`: 10 per cent of the expected amount, and a bill that requires the exact one.

    The room is the tolerance's whole minor units, so a fraction of a unit is not room a payment
    may use: 10 per cent of 1599 is 159, and a payment 160 away from it is outside.
    """
    assert DEFAULT_AMOUNT_TOLERANCE_PERCENT == 10
    assert EXACT_MATCH_PERCENT == 0
    assert the_room_in_minor_units(-1599, tolerance_percent=10) == 159

    assert is_within_the_tolerance(-1600, expected_amount_minor=-1599, tolerance_percent=10)
    assert is_within_the_tolerance(-1758, expected_amount_minor=-1599, tolerance_percent=10)
    assert not is_within_the_tolerance(-1759, expected_amount_minor=-1599, tolerance_percent=10)
    assert not is_within_the_tolerance(-1800, expected_amount_minor=-1599, tolerance_percent=10)

    exact = a_bill(tolerance_percent=EXACT_MATCH_PERCENT)
    date_ = an_occurrence(date(2027, 1, 5))

    assert pays(exact, date_, a_row())
    assert not pays(exact, date_, a_row(amount_minor=-1600)), "the exact match is required"


def test_BIL_R24_the_nearer_of_two_dates_the_transaction_could_pay() -> None:
    """`BIL-R24`: "the nearer occurrence SHALL be paid and the other SHALL stay open".

    Both dates hold the row here, which is the shape the rule is written for: `BIL-R18`'s rooms do
    not overlap for a bill's own consecutive dates — every cadence's spacing is at least the seven
    days the widest room opens — so a case where the choice can be seen is made of two dates of
    one bill rather than of a schedule one cadence produces.
    """
    bill = a_bill()
    near = an_occurrence(date(2027, 1, 5))
    far = an_occurrence(date(2027, 1, 12))
    row = a_row(posted_date=date(2027, 1, 6))

    payments = the_payments_of(open_dates=[a_date(bill, near), a_date(bill, far)], rows=[row])

    assert payments == [Payment(occurrence=near, transaction_id="transaction-1")]
    assert far.id not in {payment.occurrence.id for payment in payments}, "the other stays open"


def test_BIL_R24_the_earlier_transaction_pays_the_date() -> None:
    """`BIL-R24`: "when two transactions could pay one occurrence the earlier one SHALL pay it".

    The later row is passed first, so what decides it is the rule rather than the order the caller
    happened to hand the rows over in — and a match is one-to-one (`SPD-R21`): the later row pays
    nothing once the earlier one holds the date.
    """
    bill = a_bill()
    date_ = an_occurrence(date(2027, 1, 5))
    earlier = a_row(id="transaction-early", posted_date=date(2027, 1, 4))
    later = a_row(id="transaction-late", posted_date=date(2027, 1, 6))

    payments = the_payments_of(open_dates=[a_date(bill, date_)], rows=[later, earlier])

    assert payments == [Payment(occurrence=date_, transaction_id="transaction-early")]


def test_BIL_R27_a_pair_a_member_unmatched_is_left_alone() -> None:
    """`BIL-R27`: a transaction a member unmatched is not matched to that bill again.

    The refusal is a fact about the pair — that bill and that transaction — so what it stops is
    that one match rather than the transaction: another bill's date may still be paid by it, and
    this bill's date may still be paid by another transaction.
    """
    bill = a_bill()
    date_ = an_occurrence(date(2027, 1, 5))
    row = a_row()
    refused = frozenset({(bill.id, row.transaction_id)})

    assert the_payments_of(open_dates=[a_date(bill, date_)], rows=[row]) == [
        Payment(occurrence=date_, transaction_id=row.transaction_id)
    ]
    assert the_payments_of(open_dates=[a_date(bill, date_)], rows=[row], unmatched=refused) == []
    another = a_row(id="transaction-2", posted_date=date(2027, 1, 6))
    assert the_payments_of(open_dates=[a_date(bill, date_)], rows=[another], unmatched=refused) == [
        Payment(occurrence=date_, transaction_id=another.transaction_id)
    ]


def test_BIL_R22_a_date_a_member_skipped_is_not_paid() -> None:
    """`BIL-R22` and `BIL-R30`, read together: a skip is a member's own answer about that date.

    The rule names the date that is "not yet paid" and says nothing about a skipped one, and this
    slice takes the reading `spendle.bills.domain.occurrences` already takes for a recomputation
    (`BIL-R20`): a skipped date is one a member has dealt with, so a payment does not quietly undo
    what they said.
    """
    bill = a_bill()
    skipped = an_occurrence(date(2027, 1, 5), skipped=True)

    assert not pays(bill, skipped, a_row())
    assert the_payments_of(open_dates=[a_date(bill, skipped)], rows=[a_row()]) == []


def test_BIL_R22_a_paused_bill_s_dates_are_still_paid() -> None:
    """`BIL-R22`: six conditions, and the bill's state is not among them.

    `BIL-R21` pauses a bill, which stops it being counted as committed (`FCT-R09`) and moves
    nothing else; the money still leaves the account, so a payment that meets every condition of
    `BIL-R22` pays the date of a paused bill as it does any other.
    """
    bill = paused(a_bill())
    date_ = an_occurrence(date(2027, 1, 5))

    assert not bill.counts_as_committed
    assert pays(bill, date_, a_row())
    assert the_payments_of(open_dates=[a_date(bill, date_)], rows=[a_row()]) == [
        Payment(occurrence=date_, transaction_id="transaction-1")
    ]


def test_BIL_R22_a_bill_without_an_account_pays_nothing() -> None:
    """`BIL-R10`, `BIL-R22`: an account is optional on a bill, and the first condition needs one.

    A bill a member tracks without an account (`BIL-R10`) has no account for a transaction to
    share, so no row pays it.
    """
    bill = a_bill(account_id=None)
    date_ = an_occurrence(date(2027, 1, 5))

    assert not pays(bill, date_, a_row())
    assert the_payments_of(open_dates=[a_date(bill, date_)], rows=[a_row()]) == []


def test_BIL_R22_a_one_off_bill_uses_the_wider_window() -> None:
    """`BIL-R18` read by the matching rule: a one-off has no cadence, so it takes the wider room.

    The reading is written where it is decided (`spendle.bills.domain.occurrences`): a single
    payment is not the fast rhythm the narrow window is for, and no window at all would leave a
    one-off unmatchable. A payment seven days late pays it, which a weekly bill refuses.
    """
    one_off = a_bill(cadence=None, next_due_date=date(2027, 1, 5))
    date_ = an_occurrence(date(2027, 1, 5))
    seven_days_late = a_row(posted_date=date(2027, 1, 12))

    assert pays(one_off, date_, seven_days_late)
    assert not pays(a_bill(cadence=Cadence.WEEKLY), date_, seven_days_late)


def test_BIL_R22_and_R34_the_condition_a_row_failed_is_named() -> None:
    """`BIL-R22`, `BIL-R34`: the six conditions named one by one, which is what a screen shows.

    `BIL-R34`'s second way into a price change is "a member accepts a suggested match that the
    tolerance refused", so a screen that offers a member a row has to say *which* condition refused
    it — and the one condition that is a price is told from the others by the name itself. Nothing
    here is a second reading of the rule: `pays` is the empty answer, every other answer is a
    refusal, and the order is the order `BIL-R22` lists them in, so the first name a reader sees is
    the one the requirement would name.
    """
    bill = a_bill()
    date_ = an_occurrence(date(2027, 1, 5))

    assert the_conditions_a_row_failed(bill, date_, a_row()) == ()
    assert pays(bill, date_, a_row())

    assert the_conditions_a_row_failed(bill, date_, a_row(account_id=SAVINGS)) == (
        Condition.SAME_ACCOUNT,
    )
    assert the_conditions_a_row_failed(bill, date_, a_row(amount_minor=-1800)) == (
        Condition.WITHIN_TOLERANCE,
    )
    assert the_conditions_a_row_failed(bill, date_, a_row(description="SWIMMING")) == (
        Condition.MATCH_TEXT,
    )
    assert the_conditions_a_row_failed(bill, date_, a_row(posted_date=date(2027, 1, 20))) == (
        Condition.IN_WINDOW,
    )
    assert the_conditions_a_row_failed(
        bill, an_occurrence(date(2027, 1, 5), paid="transaction-9"), a_row()
    ) == (Condition.NOT_SETTLED,)
    assert the_conditions_a_row_failed(bill, date_, a_row(left_out_of_reports=True)) == (
        Condition.COUNTED_IN_REPORTS,
    )


def test_BIL_R22_a_row_that_failed_more_than_one_condition_names_every_one_of_them() -> None:
    """`BIL-R22`: the answer is all six clauses, not the first that refused.

    A screen that showed one reason would hide the others: a payment on another account that is also
    outside the tolerance is both of those things, and a member reading the row decides about it
    with every fact in front of them. A bill with no account fails the first condition for every
    row, which is the one case where the first name is the only one that can be given.
    """
    bill = a_bill()
    date_ = an_occurrence(date(2027, 1, 5))
    on_another_account_and_too_much = a_row(
        account_id=SAVINGS, amount_minor=-9000, posted_date=date(2027, 3, 5)
    )

    assert the_conditions_a_row_failed(bill, date_, on_another_account_and_too_much) == (
        Condition.SAME_ACCOUNT,
        Condition.WITHIN_TOLERANCE,
        Condition.IN_WINDOW,
    )
    assert the_conditions_a_row_failed(a_bill(account_id=None), date_, a_row()) == (
        Condition.SAME_ACCOUNT,
    )
