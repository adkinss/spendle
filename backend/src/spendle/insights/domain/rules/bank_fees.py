"""`INS-R20`: `BANK_FEES` — what the household's own bank charges it, as its fee category shows.

One requirement, read as five decisions.

**The rule is tracked by an id, not a name.** `INS-R20` names the "Fees" category `CAT-R03`
created as setup ran, and `CAT-R03` makes every name renameable — so what arrives is the
category's own id, the finding's key is built from it (`the_dedup_key`), and the name is read
only to name it in a sentence. That is what "renaming it keeps the rule working" comes to on
the row: the same key, a new sentence.

**A deleted category is not a rule that looks and finds nothing.** `INS-R20` has the rule stay
silent when the fees category is gone, and `Survey.fees` is nothing at all in that case, so
there is no condition here to test and none to get wrong: a household without the category has
no row to read.

**The 90 days are a quarter, so a month is a twelfth of four of them.** The requirement's own
scenario settles the arithmetic — 9000 over the last 90 days is 3000 a month — which is
`the_monthly_amount` of `spendle.insights.domain.rates` with a count of four, the rounding
step `SPD-R02` gives a quarterly bill. The rule keeps the rows that fall inside the window
(the survey crosses the day it was read, and the rule's row is the day ninety back, at either
end in), and a total nobody charged in the window is no finding rather than a division by
nought.

**The severity is the requirement's, and its one open step is this slice's reading.**
`INS-R20` names `INFO` for an amount up to 5000 minor units a month and does not say what the
severity is above it; the rule answers `WARNING`, the one step up, and a spec amendment naming
`ALERT` instead would be one line here.

**The confidence is the folder's own drawn measure**: "three months of one fee, under $50.00 a
month" beside a `HIGH` (question 2 of `docs/mocks/phase-07-insights/README.md`, approved
2026-12-03), which the rule reads as the months the fee rows reach and whether they are all
one amount — three months of one amount `HIGH`, either of the two alone `MEDIUM`, neither
`LOW`. The drawn `$30.00` a month for three months is that reading's `HIGH`, and the drawn
`$90.00` over 90 days is the same total.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta

from spendle.insights.domain.insight import (
    Confidence,
    Estimate,
    EstimatePeriod,
    Evidence,
    Figure,
    Finding,
    RuleName,
    Severity,
    the_dedup_key,
    the_sentence,
    total_of,
    transaction_evidence,
)
from spendle.insights.domain.rates import the_monthly_amount
from spendle.insights.domain.rules.wording import the_count_in_words
from spendle.insights.domain.survey import FeeRow, SpendingRow, Survey
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth

#: `INS-R20`: how far back the rule reads, in days, and the quarters of a year that is.
THE_WINDOW_IN_DAYS = 90
QUARTERS_IN_A_YEAR = 4
#: `INS-R20`: the bar a monthly amount has to exceed for the finding to be more than `INFO`.
THE_BAR_MINOR = 5000
#: `INS-R05`, `INS-R20`: the months one amount has to reach across to be the surer reading.
MONTHS_FOR_THE_SURER_READING = 3


class BankFees:
    """`INS-R20`, `INS-S23`: the household's fees over the last 90 days, as one finding."""

    #: `INS-R01`: the rule every finding it answers with is attributed to.
    name = RuleName.BANK_FEES

    def inspect(self, survey: Survey) -> Sequence[Finding]:
        """`INS-R07`: the fees category's window as a finding, or nothing at all."""
        if survey.fees is None:
            return ()
        if survey.read_on is None:
            raise ValueError(
                "a survey read without the day it was read cannot keep INS-R20's last 90 days"
            )
        rows = _the_rows_within_the_window(fees=survey.fees, read_on=survey.read_on)
        if not rows:
            return ()
        return (_the_finding(fees=survey.fees, rows=rows),)


def _the_rows_within_the_window(*, fees: FeeRow, read_on: date) -> tuple[SpendingRow, ...]:
    """`INS-R20`, `INS-R08`: the fee rows inside the last 90 days, in one settled order.

    The far end is ninety days back and the day itself is in, which is what "the last 90 days"
    means at a boundary; the order is the day and then the id, so one set of rows answers one
    sentence whoever reads them (`SPD-R36`).
    """
    from_on = read_on - timedelta(days=THE_WINDOW_IN_DAYS)
    inside = [one for one in fees.transactions if from_on <= one.posted_date <= read_on]
    return tuple(sorted(inside, key=lambda one: (one.posted_date, one.transaction_id)))


def _the_evidence(*, rows: Sequence[SpendingRow]) -> tuple[Evidence, ...]:
    """`INS-S23`, `INS-R02`: the window's charges, which is the evidence it names."""
    return tuple(
        transaction_evidence(
            transaction_id=one.transaction_id,
            label=one.label,
            on=one.posted_date,
            amount=Money.from_minor(one.amount_minor),
        )
        for one in rows
    )


def _the_finding(*, fees: FeeRow, rows: tuple[SpendingRow, ...]) -> Finding:
    """`INS-R01`, `INS-R20`: one quarter of fees, as the finding the store keeps."""
    spent = total_of(_the_evidence(rows=rows))
    average = Figure(
        amount=Money.from_minor(
            the_monthly_amount(
                amount_minor=spent.amount.minor_units, times_a_year=QUARTERS_IN_A_YEAR
            )
        ),
        from_evidence=spent.from_evidence,
    )
    months = _the_months_covered(rows=rows)
    one_amount = len({one.amount_minor for one in rows}) == 1
    return Finding(
        rule=RuleName.BANK_FEES,
        severity=_the_severity_of(average=average),
        confidence=_the_confidence_of(months=months, one_amount=one_amount),
        confidence_measure=(
            f"{_the_months_in_words(months)} of {_the_amounts_in_words(one_amount=one_amount)}, "
            f"{_the_bar_in_words(average=average)}"
        ),
        explanation=the_sentence(
            fees.label,
            " has cost ",
            spent,
            f" over {THE_WINDOW_IN_DAYS} days — ",
            average,
            " a month in fees.",
        ),
        evidence=spent.from_evidence,
        dedup_key=the_dedup_key(rule=RuleName.BANK_FEES, identifies=[fees.category_id]),
        estimate=Estimate(
            amount=Money.from_minor(abs(average.amount.minor_units)), period=EstimatePeriod.MONTH
        ),
    )


def _the_months_covered(*, rows: Sequence[SpendingRow]) -> int:
    """`INS-R05`, `INS-R20`: how many calendar months of the window the fees reach into."""
    return len({YearMonth.from_date(one.posted_date) for one in rows})


def _the_months_in_words(months: int) -> str:
    """`INS-R20`: the months the fees reach, as the measure says it."""
    if months == 1:
        return f"{the_count_in_words(months)} month"
    return f"{the_count_in_words(months)} months"


def _the_amounts_in_words(*, one_amount: bool) -> str:
    """`INS-R05`, `INS-R20`: whether the fees are all one amount, as the measure says it."""
    return "one fee" if one_amount else "fees that moved about"


def _the_bar_in_words(*, average: Figure) -> str:
    """`INS-R20`: where the monthly figure stands against the requirement's own bar."""
    side = "over" if abs(average.amount.minor_units) > THE_BAR_MINOR else "under"
    return f"{side} {Money.from_minor(THE_BAR_MINOR).format()} a month"


def _the_severity_of(*, average: Figure) -> Severity:
    """`INS-R20`: `INFO` unless the amount exceeds the bar, and a step up when it does."""
    if abs(average.amount.minor_units) > THE_BAR_MINOR:
        return Severity.WARNING
    return Severity.INFO


def _the_confidence_of(*, months: int, one_amount: bool) -> Confidence:
    """`INS-R05`, `INS-R20`: the months covered and one amount together, either, or neither."""
    the_whole_window = months >= MONTHS_FOR_THE_SURER_READING
    if the_whole_window and one_amount:
        return Confidence.HIGH
    if the_whole_window or one_amount:
        return Confidence.MEDIUM
    return Confidence.LOW
