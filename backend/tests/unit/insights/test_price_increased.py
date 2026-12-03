"""`INS-R15`: the `PRICE_INCREASED` rule, and the two confidence readings `INS-S05` compares.

`INS-R15` is one sentence with four facts in it. A price change has to be **accepted or recorded**
on a **confirmed** bill (`BIL-R34`); its estimate is the **monthly** difference between the old and
the new amount, **scaled from the bill's cadence**; its confidence comes from **the size of the
change and the number of occurrences seen at the old amount**; and `INS-S15` adds the one thing a
member reads — that one insight **names both amounts** with a monthly estimate of 300 for a bill
that rose from -1599 to -1899.

**Why a rule and its survey can be tested with no database.** `INS-R07` says the rules read rows
read once for the whole run, and `INS-R14` says the engine changes nothing: so what a rule is
handed is a `Survey` of records and what it answers with is `Finding`s, which is what this file
drives. The read that builds a `Survey` from the household's own tables is a later slice's, and the
column those rows come from is named here rather than read here.

**The severity is the approved folder's, not the spec's.** `INS-R01` requires a severity and
`INS-R15` names none; decision 13 of `docs/mocks/phase-07-insights/README.md`, approved on
2026-12-03, draws a price rise as a `WARNING`, so that is what the rule answers with — and the
open question it leaves is recorded in `PLAN.md`, where a spec amendment would be written.

**Two readings this file pins, each named where it is made.** A bill with *two* recorded rises is
one finding, the latest one (`SPD-R19` allows one row per deduplication key, and the earlier rise is
in the later one's baseline); and a fall in an amount is not a rise, so it raises nothing.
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
from spendle.insights.domain.rules.price_increased import PriceIncreased
from spendle.insights.domain.survey import BillRow, PaymentRow, RecordedPrice, Survey

#: The approved folder's own pair: NETFLIX rose from 15.99 to 18.99 a month, and `INS-S15`'s
#: monthly estimate of 300 minor units is the difference.
NETFLIX_WAS_MINOR = -1599
NETFLIX_NOW_MINOR = -1899
NETFLIX_RISE_MINOR = 300


def a_bill(
    *,
    times_a_year: int | None = 12,
    confirmed: bool = True,
    label: str = "NETFLIX",
    bill_id: str = "bill-netflix",
) -> BillRow:
    """One bill of the household, as `INS-R15` reads it: its cadence and whether it is confirmed.

    The amount it expects is its own (`BIL-R10`) and `INS-R15` does not read it: the old amount the
    rule cites is the price entry's own previous amount (`BIL-R34`), which is what the bill expected
    when that entry was recorded — so this figure is here because a bill has one, not because the
    rule needs it.
    """
    return BillRow(
        bill_id=bill_id,
        label=label,
        expected_amount_minor=NETFLIX_WAS_MINOR,
        is_confirmed=confirmed,
        times_a_year=times_a_year,
        category_id="category-entertainment",
    )


def a_rise(
    *,
    bill_id: str = "bill-netflix",
    previous_amount_minor: int = NETFLIX_WAS_MINOR,
    new_amount_minor: int = NETFLIX_NOW_MINOR,
    changed_on: date = date(2026, 11, 5),
    transaction_id: str = "txn-the-risen-price",
    accepted: bool = True,
    merchant: str = "NETFLIX",
) -> RecordedPrice:
    """`BIL-R34`: one price a bill moved to, accepted or merely recorded."""
    return RecordedPrice(
        bill_id=bill_id,
        previous_amount_minor=previous_amount_minor,
        new_amount_minor=new_amount_minor,
        changed_on=changed_on,
        transaction_id=transaction_id,
        is_accepted=accepted,
        merchant=merchant,
    )


def a_payment(
    *,
    bill_id: str = "bill-netflix",
    amount_minor: int = NETFLIX_WAS_MINOR,
    on: date = date(2026, 10, 5),
    transaction_id: str = "txn-paid-at-the-old-price",
) -> PaymentRow:
    """One payment of a bill, which is what `INS-R15`'s "seen at the old amount" counts."""
    return PaymentRow(
        bill_id=bill_id,
        transaction_id=transaction_id,
        amount_minor=amount_minor,
        posted_date=on,
        merchant="NETFLIX",
    )


def the_findings(survey: Survey) -> list[Finding]:
    """What `PRICE_INCREASED` finds, which is the whole of what this file is about."""
    return list(PriceIncreased().inspect(survey))


def test_INS_S15_a_monthly_rise_names_both_amounts_with_a_monthly_estimate_of_300() -> None:
    """`INS-S15`, `INS-R15`: one insight, both amounts, 300 minor units a month."""
    survey = Survey(bills=(a_bill(),), prices=(a_rise(),), payments=(a_payment(),))

    findings = the_findings(survey)

    assert len(findings) == 1
    found = findings[0]
    assert found.rule is RuleName.PRICE_INCREASED
    assert found.severity is Severity.WARNING
    assert found.estimate is not None
    assert found.estimate.amount.minor_units == NETFLIX_RISE_MINOR
    assert found.estimate.period is EstimatePeriod.MONTH
    assert {one.kind for one in found.evidence} == {EvidenceKind.BILL, EvidenceKind.TRANSACTION}
    read = found.explanation.reads_as()
    assert "15.99" in read
    assert "18.99" in read
    # `INS-R03`: every row the sentence names is one of the finding's own rows.
    assert set(found.explanation.rests_on()) <= set(found.evidence)


def test_a_merely_recorded_price_raises_one_as_an_accepted_one_does() -> None:
    """`INS-R15`'s "accepted *or* recorded price change": the entry need not be accepted yet."""
    recorded = Survey(bills=(a_bill(),), prices=(a_rise(accepted=False),))
    accepted = Survey(bills=(a_bill(),), prices=(a_rise(accepted=True),))

    assert len(the_findings(recorded)) == 1
    assert len(the_findings(accepted)) == 1


def test_INS_S05_a_rise_seen_at_the_old_amount_four_times_is_surer_than_one_seen_once() -> None:
    """`INS-S05`, `INS-R05`: the occurrences seen at the old amount, and the size of the change."""
    seen_once = Survey(bills=(a_bill(),), prices=(a_rise(),), payments=(a_payment(),))
    seen_four_times = Survey(
        bills=(a_bill(),),
        prices=(a_rise(),),
        payments=(
            a_payment(on=date(2026, 7, 5), transaction_id="txn-july"),
            a_payment(on=date(2026, 8, 5), transaction_id="txn-august"),
            a_payment(on=date(2026, 9, 5), transaction_id="txn-september"),
            a_payment(on=date(2026, 10, 5), transaction_id="txn-october"),
            # A payment of the new amount is not a payment at the old one, so it is not counted.
            a_payment(
                amount_minor=NETFLIX_NOW_MINOR,
                on=date(2026, 11, 5),
                transaction_id="txn-november",
            ),
        ),
    )

    once = the_findings(seen_once)[0]
    four = the_findings(seen_four_times)[0]

    assert once.confidence is Confidence.MEDIUM
    assert four.confidence is Confidence.HIGH
    assert four.confidence.rank > once.confidence.rank
    assert "4 payments" in four.confidence_measure
    assert "1 payment" in once.confidence_measure


def test_a_quarterly_rise_is_scaled_from_the_bills_cadence_to_a_month() -> None:
    """`INS-R15`'s "scaled from the bill's cadence": 300 a quarter is 100 a month."""
    survey = Survey(bills=(a_bill(times_a_year=4),), prices=(a_rise(),))

    found = the_findings(survey)[0]

    assert found.estimate is not None
    assert found.estimate.amount.minor_units == 100


def test_a_one_off_bill_has_no_cadence_to_scale_from_and_raises_nothing() -> None:
    """`INS-R15`: the estimate is a month's, so a bill with no cadence has none to give."""
    survey = Survey(bills=(a_bill(times_a_year=None),), prices=(a_rise(),))

    assert the_findings(survey) == []


def test_a_bill_no_member_has_confirmed_raises_nothing() -> None:
    """`INS-R15`'s "on a confirmed bill": a candidate is not one."""
    survey = Survey(bills=(a_bill(confirmed=False),), prices=(a_rise(),))

    assert the_findings(survey) == []


def test_a_fall_in_an_amount_is_not_an_increase() -> None:
    """`INS-R15`: the rule is about a rise, so a bill that got cheaper says nothing."""
    survey = Survey(
        bills=(a_bill(),), prices=(a_rise(new_amount_minor=-1499),), payments=(a_payment(),)
    )

    assert the_findings(survey) == []


def test_two_recorded_rises_on_one_bill_are_one_finding_and_it_is_the_latest_one() -> None:
    """`INS-R15`, `SPD-R19`: one bill, one finding, and the rise a member reads is the latest."""
    survey = Survey(
        bills=(a_bill(),),
        prices=(
            a_rise(changed_on=date(2026, 11, 5), transaction_id="txn-november"),
            a_rise(
                previous_amount_minor=NETFLIX_NOW_MINOR,
                new_amount_minor=-2199,
                changed_on=date(2026, 12, 5),
                transaction_id="txn-december",
            ),
        ),
        payments=(a_payment(),),
    )

    findings = the_findings(survey)

    assert len(findings) == 1
    read = findings[0].explanation.reads_as()
    assert "18.99" in read
    assert "21.99" in read


def test_a_price_of_a_bill_that_is_not_among_the_bills_raises_nothing() -> None:
    """`INS-R15`: a price change is read against its own bill, and nothing else is."""
    survey = Survey(bills=(a_bill(bill_id="bill-netflix"),), prices=(a_rise(bill_id="bill-other"),))

    assert the_findings(survey) == []
