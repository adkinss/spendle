"""`INS-R20`: the `BANK_FEES` rule — spending in the "Fees" category setup created.

`INS-R20` is one sentence and four facts: **spending in the "Fees" category `CAT-R03`
created**, **tracked by that category's id so renaming it keeps the rule working**, **over the
last 90 days**, with **an estimate of the average monthly amount over them** and **a severity
of `INFO` unless that amount exceeds 5000 minor units a month**. `INS-S23` is the case those
numbers are read with: 9000 over the last 90 days, one insight naming the transactions with a
monthly estimate of 3000 and severity `INFO`, which the approved folder draws as a `Fee &
charges` card reading "has cost $90.00 over 90 days — $30.00 a month".

**Two of the four facts are the read's, and two are the rule's.** The *id* is what makes the
rule work after a rename, so the read hands the category's own id and its current name; and a
deleted category is no category to read at all, so the survey simply carries no fee row and
the rule is silent without a condition of its own to test. The *90 days* and the *5000 bar*
are the requirement's own thresholds, so the rule keeps the rows that fall inside the window
(the survey crosses its two ends as the day it was read) and reads the bar against the figure
it works out.

**The 90 days are a quarter, so a month is a twelfth of four of them.** `INS-R20`'s own
scenario settles the arithmetic: 9000 over 90 days is 3000 a month, which is
`the_monthly_amount` of `spendle.insights.domain.rates` with a count of four — the same
rounding step `SPD-R02` gives a quarterly bill, rather than a second way of dividing by three
written here.

**The confidence is the folder's own drawn measure**: "three months of one fee, under $50.00 a
month" (question 2 of `docs/mocks/phase-07-insights/README.md`, approved 2026-12-03) beside a
`HIGH`, which the rule reads as the months the fee rows reach and whether they are all one
amount — three months of one amount `HIGH`, either of the two `MEDIUM`, neither `LOW`. The
drawn `$30.00` of one amount across three months is exactly that reading's `HIGH`.

**The severity above the bar is this slice's own reading, and it is named as one.** `INS-R20`
says `INFO` unless the amount exceeds 5000 a month and does not say what it is then; the rule
answers `WARNING`, the one step up, and a spec amendment to make it `ALERT` would be one line
here.
"""

from __future__ import annotations

from datetime import date

import pytest

from spendle.insights.domain.insight import (
    Confidence,
    EstimatePeriod,
    Finding,
    RuleName,
    Severity,
)
from spendle.insights.domain.rules.bank_fees import BankFees
from spendle.insights.domain.survey import FeeRow, SpendingRow, Survey

#: `INS-S23`: the scenario's own figures, a quarter of $30.00 fees.
THE_FEES_CATEGORY_ID = "category-fees"
THIRTY_DOLLARS = -3000
#: The day the folder's run reads: Wednesday 16 December 2026.
THE_READ_DAY = date(2026, 12, 16)


def a_fee(
    *,
    transaction_id: str = "txn-fee-september",
    amount_minor: int = THIRTY_DOLLARS,
    posted_date: date = date(2026, 9, 17),
) -> SpendingRow:
    """One charge in the fees category."""
    return SpendingRow(
        transaction_id=transaction_id,
        label="MONTHLY MAINTENANCE FEE",
        posted_date=posted_date,
        amount_minor=amount_minor,
    )


def the_three_fees() -> tuple[SpendingRow, ...]:
    """`INS-S23`, the folder's own quarter: one amount a month across three months."""
    return (
        a_fee(),
        a_fee(transaction_id="txn-fee-october", posted_date=date(2026, 10, 17)),
        a_fee(transaction_id="txn-fee-november", posted_date=date(2026, 11, 17)),
    )


def a_fees_row(
    *,
    label: str = "Fees & charges",
    transactions: tuple[SpendingRow, ...] | None = None,
) -> FeeRow:
    """`INS-R20`: the setup-created fees category, read over the last 90 days."""
    return FeeRow(
        category_id=THE_FEES_CATEGORY_ID,
        label=label,
        transactions=the_three_fees() if transactions is None else transactions,
    )


def a_survey(*, read_on: date | None = THE_READ_DAY) -> Survey:
    """A survey of one day's reading, holding the fees category under test."""
    return Survey(read_on=read_on, fees=a_fees_row())


def a_survey_without_fees(*, read_on: date | None = THE_READ_DAY) -> Survey:
    """`INS-R20`: a household whose fees category has been deleted, so there is no row to read."""
    return Survey(read_on=read_on)


def the_findings(survey: Survey) -> list[Finding]:
    """What `BANK_FEES` finds, which is the whole of what this file is about."""
    return list(BankFees().inspect(survey))


def test_INS_S23_ninety_days_of_fees_names_its_rows_and_its_monthly_average() -> None:
    """`INS-S23`, `INS-R20`: one insight, its transactions, an average of 3000 and `INFO`."""
    findings = the_findings(a_survey())

    assert len(findings) == 1
    found = findings[0]
    assert found.rule is RuleName.BANK_FEES
    assert found.severity is Severity.INFO
    assert {one.reference for one in found.evidence} == {
        "txn-fee-september",
        "txn-fee-october",
        "txn-fee-november",
    }
    assert found.estimate is not None
    assert found.estimate.amount.minor_units == 3000
    assert found.estimate.period is EstimatePeriod.MONTH
    assert set(found.explanation.rests_on()) <= set(found.evidence)
    read = found.explanation.reads_as()
    assert "Fees & charges" in read
    assert "90.00" in read
    assert "30.00" in read
    assert "90 days" in read
    assert found.confidence is Confidence.HIGH
    assert "the same fee in each of 3 months" in found.confidence_measure
    assert "under $50.00 a month" in found.confidence_measure


def test_INS_S23_a_monthly_average_over_fifty_dollars_is_a_warning() -> None:
    """`INS-R20`: `INFO` unless the amount exceeds 5000 minor units a month."""
    dearer = tuple(
        a_fee(
            transaction_id=one.transaction_id,
            amount_minor=-6000,
            posted_date=one.posted_date,
        )
        for one in the_three_fees()
    )

    under = the_findings(a_survey())[0]
    over = the_findings(Survey(read_on=THE_READ_DAY, fees=a_fees_row(transactions=dearer)))[0]

    assert under.severity is Severity.INFO
    assert over.severity is Severity.WARNING
    assert over.estimate is not None
    assert over.estimate.amount.minor_units == 6000
    assert "over $50.00 a month" in over.confidence_measure


def test_the_rule_is_silent_when_the_fees_category_has_been_deleted() -> None:
    """`INS-R20`: "if that category is deleted, the rule SHALL stay silent"."""
    assert the_findings(a_survey_without_fees()) == []


def test_the_rule_is_silent_when_no_fee_was_charged() -> None:
    """`INS-R20`, `INS-R06`: there is no average of nothing to print."""
    no_rows = Survey(read_on=THE_READ_DAY, fees=a_fees_row(transactions=()))

    assert the_findings(no_rows) == []


def test_a_fee_older_than_ninety_days_is_not_part_of_the_window() -> None:
    """`INS-R20`: the window is the last 90 days, and September's sixteenth is outside it."""
    outside = a_fee(posted_date=date(2026, 9, 16))

    findings = the_findings(
        Survey(read_on=THE_READ_DAY, fees=a_fees_row(transactions=(*the_three_fees(), outside)))
    )

    assert len(findings) == 1
    assert "txn-fee-september" in {one.reference for one in findings[0].evidence}
    assert findings[0].estimate is not None
    assert findings[0].estimate.amount.minor_units == 3000


def test_a_fee_on_the_ninetieth_day_is_inside_the_window() -> None:
    """`INS-R20`: "the last 90 days" takes the ninetieth day in, at the far end."""
    ninety_days_ago = date(2026, 9, 17)
    assert (THE_READ_DAY - ninety_days_ago).days == 90

    findings = the_findings(
        Survey(
            read_on=THE_READ_DAY,
            fees=a_fees_row(transactions=(a_fee(posted_date=ninety_days_ago),)),
        )
    )

    assert len(findings) == 1
    assert findings[0].estimate is not None
    assert findings[0].estimate.amount.minor_units == 1000


def test_a_survey_read_without_its_own_day_refuses_rather_than_guessing() -> None:
    """`INS-R07`, `INS-R20`, `INS-R10`: there is no 90 days to keep rows from without a day."""
    with pytest.raises(ValueError, match="90 days"):
        the_findings(a_survey(read_on=None))


def test_the_fees_rows_answer_in_one_order_however_they_arrive() -> None:
    """`INS-R08`, `SPD-R36`: one set of rows answers one sentence, whoever reads them."""
    in_order = the_findings(a_survey())
    reversed_rows = the_findings(
        Survey(
            read_on=THE_READ_DAY,
            fees=a_fees_row(transactions=tuple(reversed(the_three_fees()))),
        )
    )

    assert in_order[0].dedup_key == reversed_rows[0].dedup_key
    assert in_order[0].explanation.reads_as() == reversed_rows[0].explanation.reads_as()


def test_the_renamed_category_keeps_the_same_insight() -> None:
    """`INS-R20`, `SPD-R19`: the rule is tracked by the category's id, not by its name."""
    renamed = the_findings(Survey(read_on=THE_READ_DAY, fees=a_fees_row(label="Bank charges")))

    assert renamed[0].dedup_key == the_findings(a_survey())[0].dedup_key
    assert "Bank charges" in renamed[0].explanation.reads_as()


def test_the_months_covered_and_one_amount_are_the_two_surer_facts() -> None:
    """`INS-R05`, `INS-R20`: three months and one amount together, either of them alone, or
    neither."""
    moved_about = (
        a_fee(),
        a_fee(
            transaction_id="txn-fee-october",
            amount_minor=-4500,
            posted_date=date(2026, 10, 17),
        ),
        a_fee(transaction_id="txn-fee-november", posted_date=date(2026, 11, 17)),
    )
    two_months_moved_about = (
        a_fee(),
        a_fee(
            transaction_id="txn-fee-october",
            amount_minor=-4500,
            posted_date=date(2026, 10, 17),
        ),
    )

    def confidence_of(rows: tuple[SpendingRow, ...]) -> Confidence:
        """The reading this rule answers with for one set of fee rows."""
        return the_findings(Survey(read_on=THE_READ_DAY, fees=a_fees_row(transactions=rows)))[
            0
        ].confidence

    assert confidence_of(the_three_fees()) is Confidence.HIGH
    assert confidence_of(moved_about) is Confidence.MEDIUM
    assert confidence_of(the_three_fees()[:1]) is Confidence.MEDIUM
    assert confidence_of(two_months_moved_about) is Confidence.LOW
