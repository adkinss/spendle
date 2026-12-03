"""`INS-R18`: `BILL_EARLIER_OR_EXTRA` — one bill paid twice inside a single billing window.

One requirement, read as five decisions.

**A window is the finding, not a pair of rows.** `INS-R18` names "two transactions paying one bill
inside a single billing window", so what a finding is about is the window: three payments inside one
window of one bill are one finding whose evidence is all three, which is what lets `INS-R11` move it
when a fourth arrives, and two windows of one bill each raise their own (`SPD-R19`, the key being
the bill and the date the window is around).

**The expected payment is the earlier one.** Payments are ordered by the day and then the
transaction's id, so the row the bill was written to expect is the first and every later one inside
the window is the extra — one order for one set of rows, whoever reads them (`INS-R08`, `SPD-R36`).

**Only the payments inside the window count.** The survey carries the window's two ends as plain
dates (`BIL-R18`'s arithmetic is the bills area's own), and the rule keeps only the payments whose
day falls inside them, so a payment outside the window is not one of the two the requirement names.

**The estimate is the amount of the second payment**, in `INS-R18`'s own words, which is not
necessarily the larger of the two — and it is a `ONE_PAYMENT` estimate rather than a month's, which
is the approved folder's reading of `007`'s open question 3: the one-off is drawn as one payment and
kept out of the monthly total, because `INS-R04`'s "a month" cannot be a figure that happened once.

**The confidence measure is this rule's own reading, and it is said so.** `INS-R05` names no measure
for this rule (question 2 of the same folder), so what is printed is how the second payment stands
against the first: the same amount is `HIGH` (a probable double charge), within ten per cent
`MEDIUM`, and further `LOW`. The severity is the approved folder's `ALERT` for a bill paid twice
(decision 13, approved 2026-12-03), which `INS-R18` leaves unsaid.
"""

from __future__ import annotations

from collections.abc import Sequence

from spendle.insights.domain.insight import (
    Confidence,
    Estimate,
    EstimatePeriod,
    Evidence,
    Figure,
    Finding,
    Piece,
    RuleName,
    Sentence,
    Severity,
    the_dedup_key,
    the_sentence,
    transaction_evidence,
)
from spendle.insights.domain.rules.wording import the_times_in_words
from spendle.insights.domain.survey import PaymentRow, Survey, WindowOfPayments
from spendle.shared.domain.money import Money

#: `INS-R18`: how far the second payment may be from the first and still read as the same charge.
WITHIN_PERCENT = 10


class BillEarlierOrExtra:
    """`INS-R18`, `INS-S20`: a bill paid twice inside one window, one finding per window."""

    #: `INS-R01`: the rule every finding it answers with is attributed to.
    name = RuleName.BILL_EARLIER_OR_EXTRA

    def inspect(self, survey: Survey) -> Sequence[Finding]:
        """`INS-R07`: every window more than one payment fell in, in the order the rows arrive."""
        findings: list[Finding] = []
        for window in survey.windows:
            paid = _the_payments_inside(window=window)
            if len(paid) < 2:
                continue
            findings.append(_the_finding(window=window, paid=paid))
        return findings


def _the_payments_inside(*, window: WindowOfPayments) -> tuple[PaymentRow, ...]:
    """`INS-R18`, `INS-R08`: the window's payments that fall inside it, in one settled order."""
    inside = [one for one in window.payments if window.holds(one.posted_date)]
    return tuple(sorted(inside, key=lambda one: (one.posted_date, one.transaction_id)))


def _the_finding(*, window: WindowOfPayments, paid: tuple[PaymentRow, ...]) -> Finding:
    """`INS-R01`, `INS-R18`: one window paid more than once, as the finding the store keeps."""
    expected = paid[0]
    second = paid[1]
    rows = tuple(_the_row(one=payment) for payment in paid)
    amount = Figure(
        amount=Money.from_minor(abs(second.amount_minor)),
        from_evidence=rows,
    )
    apart = _how_far_apart(expected=expected, second=second)
    return Finding(
        rule=RuleName.BILL_EARLIER_OR_EXTRA,
        severity=Severity.ALERT,
        confidence=_the_confidence_of(apart=apart),
        confidence_measure=(
            f"the second payment is {abs(second.amount_minor)} minor units against the first's "
            f"{abs(expected.amount_minor)}, {apart}% apart"
        ),
        explanation=_the_sentence_of(window=window, paid=paid, amount=amount),
        evidence=rows,
        dedup_key=the_dedup_key(
            rule=RuleName.BILL_EARLIER_OR_EXTRA,
            identifies=[window.bill_id, window.due_date.isoformat()],
        ),
        estimate=Estimate(
            amount=Money.from_minor(abs(second.amount_minor)), period=EstimatePeriod.ONE_PAYMENT
        ),
    )


def _the_row(*, one: PaymentRow) -> Evidence:
    """`INS-R02`: one payment as the row a finding names it by."""
    return transaction_evidence(
        transaction_id=one.transaction_id,
        label=one.merchant,
        on=one.posted_date,
        amount=Money.from_minor(one.amount_minor),
    )


def _how_far_apart(*, expected: PaymentRow, second: PaymentRow) -> int:
    """`INS-R05`, `INS-R18`: how the second payment stands against the first, as a whole per cent.

    The larger of the two is the base, which is the reading the approved folder settled for
    `INS-R16`'s own percentage; a pair of noughts is no distance apart rather than a division by
    nought.
    """
    larger = max(abs(expected.amount_minor), abs(second.amount_minor))
    smaller = min(abs(expected.amount_minor), abs(second.amount_minor))
    return 0 if larger == 0 else (larger - smaller) * 100 // larger


def _the_confidence_of(*, apart: int) -> Confidence:
    """`INS-R05`, `INS-R18`: the closer the second payment is to the first, the surer the rule."""
    if apart == 0:
        return Confidence.HIGH
    if apart <= WITHIN_PERCENT:
        return Confidence.MEDIUM
    return Confidence.LOW


def _the_sentence_of(
    *, window: WindowOfPayments, paid: tuple[PaymentRow, ...], amount: Figure
) -> Sentence:
    """`INS-R18`, `INS-R03`: one sentence naming every payment of the window and the extra's amount.

    Each payment is printed from its own row, so `INS-S20`'s "names both transactions" is a fact
    about the pieces rather than a promise about the wording; the amount the sentence prints last is
    the estimate, which is a figure of those same rows.
    """
    pieces: list[Piece] = [
        window.label,
        f" was paid {the_times_in_words(len(paid))} inside one billing window: ",
    ]
    for index, payment in enumerate(paid):
        if index:
            pieces.append(" and " if index == 1 else ", ")
        pieces.append(_the_row(one=payment))
        pieces.append(f" on {payment.posted_date.isoformat()}")
    pieces.extend([", ", amount, " more, one payment, an estimate"])
    return the_sentence(*pieces)
