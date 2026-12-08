"""`INS-R18`: the `BILL_EARLIER_OR_EXTRA` rule, and the window the two payments have to share.

`INS-R18` is one sentence with three facts in it. **Two transactions paying one bill inside a
single billing window** are the finding; **its estimate is the amount of the second payment**; and
`BIL-R18` says what that window is — seven days either side of the date for a monthly, quarterly or
annual bill, and two for a weekly or fortnightly one. `INS-S20` adds what a member reads: "one
insight names both transactions with an estimate of the second payment", which the approved folder
draws as BROADBAND paid $64.50 on 19 November and $64.50 again on 23 November.

**The window is the read's, and the payments inside it are the rule's.** `BIL-R18`'s arithmetic is
the bills area's own (`the_window_of`), so the survey carries each window's two ends as plain dates
and the rule keeps only the payments that fall inside them — a payment outside the window is not
part of "a single billing window", and a rule that took the read's word for it would be trusting a
grouping it cannot check.

**The estimate is a one-off, which is the folder's reading of `007`'s open question 3.** `INS-R04`
calls an estimate a month's and `INS-R18` calls this one "the amount of the second payment"; the
approved folder draws it as a one-payment estimate and keeps it out of the monthly total
(`EstimatePeriod.ONE_PAYMENT`), and that is what the rule answers with.
"""

from __future__ import annotations

from datetime import date

from spendle.insights.domain.insight import (
    Confidence,
    EstimatePeriod,
    EvidenceKind,
    Finding,
    RuleName,
    Severity,
)
from spendle.insights.domain.rules.bill_earlier_or_extra import BillEarlierOrExtra
from spendle.insights.domain.survey import PaymentRow, Survey, WindowOfPayments

#: `INS-S20`, the approved folder's own pair: BROADBAND, $64.50 on the 19th and again on the 23rd.
BROADBAND_PAYMENT_MINOR = -6450
THE_WINDOW_OPENS_ON = date(2026, 11, 13)
THE_WINDOW_CLOSES_ON = date(2026, 11, 27)


def a_payment(
    *,
    transaction_id: str = "txn-broadband-first",
    amount_minor: int = BROADBAND_PAYMENT_MINOR,
    posted_date: date = date(2026, 11, 19),
) -> PaymentRow:
    """One payment of a bill, as a window's own row."""
    return PaymentRow(
        bill_id="bill-broadband",
        transaction_id=transaction_id,
        amount_minor=amount_minor,
        posted_date=posted_date,
        merchant="BROADBAND",
    )


def the_two_payments(
    *,
    first_amount_minor: int = BROADBAND_PAYMENT_MINOR,
    second_amount_minor: int = BROADBAND_PAYMENT_MINOR,
) -> tuple[PaymentRow, ...]:
    """`INS-S20`'s pair: the same amount twice, four days apart, both inside one window."""
    return (
        a_payment(amount_minor=first_amount_minor),
        a_payment(
            transaction_id="txn-broadband-again",
            amount_minor=second_amount_minor,
            posted_date=date(2026, 11, 23),
        ),
    )


def a_window(
    *,
    due_date: date = date(2026, 11, 20),
    starts_on: date = THE_WINDOW_OPENS_ON,
    ends_on: date = THE_WINDOW_CLOSES_ON,
    payments: tuple[PaymentRow, ...] | None = None,
) -> WindowOfPayments:
    """`BIL-R18`: one date a bill falls due on, its window, and the payments inside it."""
    return WindowOfPayments(
        bill_id="bill-broadband",
        label="BROADBAND",
        due_date=due_date,
        starts_on=starts_on,
        ends_on=ends_on,
        payments=the_two_payments() if payments is None else payments,
    )


def the_findings(survey: Survey) -> list[Finding]:
    """What `BILL_EARLIER_OR_EXTRA` finds, which is the whole of what this file is about."""
    return list(BillEarlierOrExtra().inspect(survey))


def test_INS_S20_a_monthly_bill_paid_twice_in_one_window_names_both_of_them() -> None:
    """`INS-S20`, `INS-R18`: one insight, both transactions, an estimate of the second payment."""
    survey = Survey(windows=(a_window(),))

    findings = the_findings(survey)

    assert len(findings) == 1
    found = findings[0]
    assert found.rule is RuleName.BILL_EARLIER_OR_EXTRA
    assert found.severity is Severity.ALERT
    assert found.estimate is not None
    assert found.estimate.amount.minor_units == abs(BROADBAND_PAYMENT_MINOR)
    assert found.estimate.period is EstimatePeriod.ONE_PAYMENT
    assert {one.kind for one in found.evidence} == {EvidenceKind.TRANSACTION}
    assert {one.reference for one in found.evidence} == {
        "txn-broadband-first",
        "txn-broadband-again",
    }
    assert set(found.explanation.rests_on()) <= set(found.evidence)
    read = found.explanation.reads_as()
    assert "64.50" in read
    # The days are the days a person reads, not `date.isoformat()`'s (`INS-R33`).
    assert "19 Nov 2026" in read
    assert "23 Nov 2026" in read


def test_a_window_one_payment_pays_raises_nothing() -> None:
    """`INS-R18`: "two transactions paying one bill", so one payment is the ordinary case."""
    survey = Survey(windows=(a_window(payments=(a_payment(),)),))

    assert the_findings(survey) == []


def test_a_payment_outside_the_window_is_not_part_of_the_window() -> None:
    """`INS-R18`, `BIL-R18`: the second payment has to fall inside the same window."""
    outside = a_payment(
        transaction_id="txn-broadband-late",
        posted_date=date(2026, 12, 5),
    )
    survey = Survey(windows=(a_window(payments=(a_payment(), outside)),))

    assert the_findings(survey) == []


def test_two_payments_in_two_windows_of_one_bill_raise_nothing() -> None:
    """`INS-R18`: the two belong to *one* window, so one each is not a finding."""
    window = a_window(payments=(a_payment(),))
    next_window = a_window(
        due_date=date(2026, 12, 20),
        starts_on=date(2026, 12, 13),
        ends_on=date(2026, 12, 27),
        payments=(
            a_payment(
                transaction_id="txn-broadband-december",
                posted_date=date(2026, 12, 19),
            ),
        ),
    )

    assert the_findings(Survey(windows=(window, next_window))) == []


def test_two_windows_of_one_bill_each_paid_twice_are_two_findings() -> None:
    """`INS-R18`, `SPD-R19`: a window is what a finding is about, so each one has its own key."""
    november = a_window()
    december = a_window(
        due_date=date(2026, 12, 20),
        starts_on=date(2026, 12, 13),
        ends_on=date(2026, 12, 27),
        payments=(
            a_payment(
                transaction_id="txn-december-first",
                posted_date=date(2026, 12, 19),
            ),
            a_payment(
                transaction_id="txn-december-again",
                posted_date=date(2026, 12, 23),
            ),
        ),
    )

    findings = the_findings(Survey(windows=(november, december)))

    keys = {one.dedup_key for one in findings}
    assert len(keys) == 2
    assert all("bill-broadband" in key for key in keys)


def test_the_second_payment_is_the_estimate_even_when_it_is_the_smaller_of_the_two() -> None:
    """`INS-R18`: "the amount of the second payment" is the rule's own words, not the larger."""
    survey = Survey(
        windows=(
            a_window(
                payments=the_two_payments(
                    first_amount_minor=BROADBAND_PAYMENT_MINOR, second_amount_minor=-2000
                )
            ),
        )
    )

    findings = the_findings(survey)

    assert len(findings) == 1
    assert findings[0].estimate is not None
    assert findings[0].estimate.amount.minor_units == 2000


def test_three_payments_in_one_window_are_one_finding_naming_all_three() -> None:
    """`INS-R18`, `INS-R11`: the window is the finding, so a third payment moves its evidence."""
    third = a_payment(
        transaction_id="txn-broadband-a-third-time",
        posted_date=date(2026, 11, 25),
    )
    survey = Survey(windows=(a_window(payments=(*the_two_payments(), third)),))

    findings = the_findings(survey)

    assert len(findings) == 1
    assert {one.reference for one in findings[0].evidence} == {
        "txn-broadband-first",
        "txn-broadband-again",
        "txn-broadband-a-third-time",
    }
    assert findings[0].estimate is not None
    assert findings[0].estimate.amount.minor_units == abs(BROADBAND_PAYMENT_MINOR)


def test_the_two_payments_answer_in_one_order_however_the_rows_arrive() -> None:
    """`INS-R08`, `SPD-R36`: the expected payment is the earlier one, whatever order it arrives
    in."""
    in_order = the_findings(Survey(windows=(a_window(),)))
    reversed_rows = the_findings(
        Survey(windows=(a_window(payments=tuple(reversed(the_two_payments()))),))
    )

    assert in_order[0].dedup_key == reversed_rows[0].dedup_key
    assert in_order[0].explanation.reads_as() == reversed_rows[0].explanation.reads_as()


def test_a_second_payment_of_the_same_amount_is_the_surer_reading() -> None:
    """`INS-R05`, `INS-R18`: the measure is how the second payment stands against the first."""
    the_same = the_findings(Survey(windows=(a_window(),)))[0]
    a_different_amount = the_findings(
        Survey(
            windows=(
                a_window(
                    payments=the_two_payments(
                        first_amount_minor=BROADBAND_PAYMENT_MINOR, second_amount_minor=-2000
                    )
                ),
            )
        )
    )[0]

    assert the_same.confidence is Confidence.HIGH
    assert a_different_amount.confidence.rank < the_same.confidence.rank
