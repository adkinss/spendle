"""`INS-R15`: `PRICE_INCREASED` — a bill that has become dearer, and what a month of it costs more.

One requirement, read as four decisions.

**Which price a member is told about.** `INS-R15` names "an accepted or recorded price change on a
confirmed bill", so a change is eligible when its bill is confirmed, when the bill has a cadence to
scale from, and when the new amount is *more spent* than the old one — a bill that got cheaper is
not a rise. Of two recorded rises on one bill the latest is the finding, because the earlier rise is
in the later one's baseline and `SPD-R19` allows one row per deduplication key; the order is the
day and then the transaction's id, so two runs over one bill answer alike (`INS-R08`).

**Both amounts are the finding's own rows.** The old amount is cited as the bill
(`bill_evidence`, `BIL-R34`'s previous amount, which *is* what the bill expected) and the new one as
the transaction that paid it (`transaction_evidence`), and the money a month costs more is a
`Figure` built from those two rows — so the sentence's figures are its evidence's figures by
construction (`INS-R03`).

**The estimate is a month's, scaled from the cadence.** `the_monthly_amount` of
`spendle.insights.domain.rates` does it, and the cadence arrives as the count of a year it falls
due (`INS-R15`), because this area names nothing of the bills area's vocabulary.

**The confidence is the two things `INS-R15` names.** A change of at least ten per cent is one
worth a member's attention and three payments at the old amount are a pattern; both together are
`HIGH`, either alone `MEDIUM`, and neither `LOW`. The measure printed beside it is the distance
moved and the occurrences seen, which is `INS-R05`'s "distance moved" for this rule and what
`INS-S05` compares.

**The severity is the approved folder's.** `INS-R01` requires a severity and `INS-R15` names none;
decision 13 of `docs/mocks/phase-07-insights/README.md` (approved 2026-12-03) draws a price rise as
`WARNING`, and the open question it leaves is recorded in `PLAN.md`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from spendle.insights.domain.insight import (
    Confidence,
    Estimate,
    EstimatePeriod,
    Evidence,
    Figure,
    Finding,
    RuleName,
    Sentence,
    Severity,
    bill_evidence,
    the_dedup_key,
    the_sentence,
    transaction_evidence,
)
from spendle.insights.domain.rates import the_monthly_amount
from spendle.insights.domain.rules.wording import the_day_in_words
from spendle.insights.domain.survey import BillRow, PaymentRow, RecordedPrice, Survey
from spendle.shared.domain.money import Money

#: `INS-R15`: the size of a change that is worth a member's attention, as a per cent of the old
#: amount, and the occurrences at the old amount that are a pattern rather than a coincidence.
A_CHANGE_WORTH_NOTING_PERCENT = 10
PAYMENTS_THAT_ARE_A_PATTERN = 3


class PriceIncreased:
    """`INS-R15`, `INS-S15`: a confirmed bill whose price has risen, as one finding per bill."""

    #: `INS-R01`: the rule every finding it answers with is attributed to.
    name = RuleName.PRICE_INCREASED

    def inspect(self, survey: Survey) -> Sequence[Finding]:
        """`INS-R07`: every eligible rise, the latest on each bill, in the order the rows arrive."""
        bills = {one.bill_id: one for one in survey.bills}
        return [
            _the_finding(bill=bill, times_a_year=times_a_year, price=price, survey=survey)
            for bill, times_a_year, price in _the_rises_a_member_reads(survey=survey, bills=bills)
        ]


def _the_rises_a_member_reads(
    *, survey: Survey, bills: Mapping[str, BillRow]
) -> list[tuple[BillRow, int, RecordedPrice]]:
    """`INS-R15`, `INS-R08`: the latest rise on each confirmed bill with a cadence, in row order.

    "A confirmed bill with a cadence" is the requirement's own words, so the bills it excludes are
    dropped here rather than by the caller; and the count of a year's occurrences travels back as an
    `int` beside the bill, so the arithmetic below is never handed nothing to scale.
    """
    latest: dict[str, tuple[BillRow, int, RecordedPrice]] = {}
    for price in survey.prices:
        bill = bills.get(price.bill_id)
        if bill is None or not bill.is_confirmed or bill.times_a_year is None:
            continue
        if abs(price.new_amount_minor) <= abs(price.previous_amount_minor):
            continue
        held = latest.get(price.bill_id)
        if held is None or _the_order_of(price) > _the_order_of(held[2]):
            latest[price.bill_id] = (bill, bill.times_a_year, price)
    return list(latest.values())


def _the_order_of(price: RecordedPrice) -> tuple[date, str]:
    """`INS-R08`, `SPD-R36`: which of two rises on one bill is the later one, in one order only."""
    return (price.changed_on, price.transaction_id)


def _the_finding(
    *, bill: BillRow, times_a_year: int, price: RecordedPrice, survey: Survey
) -> Finding:
    """`INS-R01`, `INS-R15`: one rise, as the finding the engine settles and the store keeps."""
    was = bill_evidence(
        bill_id=bill.bill_id,
        label=bill.label,
        amount=Money.from_minor(price.previous_amount_minor),
    )
    now = transaction_evidence(
        transaction_id=price.transaction_id,
        label=price.merchant,
        on=price.changed_on,
        amount=Money.from_minor(price.new_amount_minor),
    )
    moved = _how_far_it_moved(was=was, now=now)
    seen = _the_payments_at_the_old_amount(survey=survey, price=price)
    confidence, measure = _the_confidence_of(moved=moved, was=was, seen=seen)
    return Finding(
        rule=RuleName.PRICE_INCREASED,
        severity=Severity.WARNING,
        confidence=confidence,
        confidence_measure=measure,
        explanation=_the_sentence_of(bill=bill, was=was, now=now, moved=moved, price=price),
        evidence=(was, now),
        dedup_key=the_dedup_key(rule=RuleName.PRICE_INCREASED, identifies=[bill.bill_id]),
        estimate=Estimate(
            amount=Money.from_minor(
                the_monthly_amount(amount_minor=moved.amount.minor_units, times_a_year=times_a_year)
            ),
            period=EstimatePeriod.MONTH,
        ),
    )


def _how_far_it_moved(*, was: Evidence, now: Evidence) -> Figure:
    """`INS-R15`, `INS-R03`: the money a month costs more, from the two rows it moved between."""
    return Figure(
        amount=Money.from_minor(abs(now.amount.minor_units) - abs(was.amount.minor_units)),
        from_evidence=(was, now),
    )


def _the_payments_at_the_old_amount(
    *, survey: Survey, price: RecordedPrice
) -> tuple[PaymentRow, ...]:
    """`INS-R15`: this bill's occurrences seen at the old amount, which is what confidence reads.

    A payment of any other amount is not an occurrence *at the old amount*, and a payment of the new
    price in particular is not one — so the price's own transaction is never counted, its amount
    being the new one.
    """
    return tuple(
        one
        for one in survey.payments
        if one.bill_id == price.bill_id and one.amount_minor == price.previous_amount_minor
    )


def _the_confidence_of(
    *, moved: Figure, was: Evidence, seen: Sequence[PaymentRow]
) -> tuple[Confidence, str]:
    """`INS-R05`, `INS-R15`: from the size of the change and the occurrences seen at the old amount.

    Each of the two readings is worth a step and which of them is present decides the word: both are
    `HIGH`, one alone is `MEDIUM`, and neither is `LOW`. A bill that expected nothing has no
    percentage to take — the whole of the new amount is the change — so it reads as the largest step
    rather than as a division by nought.
    """
    old_minor = abs(was.amount.minor_units)
    percent = 100 if old_minor == 0 else abs(moved.amount.minor_units) * 100 // old_minor
    a_change_worth_noting = percent >= A_CHANGE_WORTH_NOTING_PERCENT
    a_pattern = len(seen) >= PAYMENTS_THAT_ARE_A_PATTERN
    if a_change_worth_noting and a_pattern:
        confidence = Confidence.HIGH
    elif a_change_worth_noting or a_pattern:
        confidence = Confidence.MEDIUM
    else:
        confidence = Confidence.LOW
    payments = "payment" if len(seen) == 1 else "payments"
    measure = f"{len(seen)} {payments} at the old price, up {percent}%"
    return confidence, measure


def _the_sentence_of(
    *, bill: BillRow, was: Evidence, now: Evidence, moved: Figure, price: RecordedPrice
) -> Sentence:
    """`INS-R15`, `INS-R03`: one sentence naming the rise, both amounts and the day.

    The two amounts are the finding's own rows and the difference is its own figure, so what the
    sentence prints and what the finding rests on cannot drift apart (`INS-R03`); the words around
    them are the rule's own. The day is the day a person reads rather than `date.isoformat()`'s,
    which is a database's form (`INS-R33`). Whether the entry was accepted or merely recorded is
    not in the sentence: it is a fact about the household's own answer, and the finding is the same
    finding either way.
    """
    return the_sentence(
        bill.label,
        " went up ",
        moved,
        ", from ",
        was,
        " to ",
        now,
        " a month, on ",
        the_day_in_words(price.changed_on),
    )
