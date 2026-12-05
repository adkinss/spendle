"""`INS-R17`: `CATEGORY_ABOVE_USUAL` — a month past the household's own usual for a category.

One requirement, read as five decisions.

**Two thresholds, and both have to be met.** `INS-R17` asks for at least 25 per cent *and* at least
5000 minor units above the baseline, so a month well above a small baseline and a month barely above
a large one both say nothing (`INS-S19` is the first of those, and this file's own tests are the
second).

**The baseline is an average of three complete months, read to the same day.** `INS-R17` reads each
of the last three complete months from the 1st up to the same day of the month, capping each at that
month's length, and averages them; the survey carries each month's slice already read
(`MonthOfSpending`), because which days of February exist is a calendar's business and not a rule's,
and `average_of` of `spendle.insights.domain.insight` is the average — whole minor units, the half
rounded away from zero (`SPD-R02`).

**The estimate is the difference so far**, which is `the_excess_of` of the same module: spending is
negative in the value itself (`SPD-R03`), so "above its usual" is "more spent than usual" and the
figure is positive, because it is money a member would not have spent.

**The evidence is the month's transactions, and the months behind them too.** `INS-R17` names the
month's rows, and `INS-R03` requires every figure the sentence prints to be one of the finding's own
— and the sentence names the baseline — so the three months travel with the finding as `MONTH` rows
(`month_evidence`). That is what the approved folder's `evidence.html` draws: the month's
transactions with their sum, and the three complete months with their average.

**The confidence is this rule's own measure, which `INS-R05` names**: the months averaged. A month
at least half again as far above the usual as the rule asks, with three months behind the average,
is the surer reading; either alone is `MEDIUM`, and neither is `LOW`. The severity is the approved
folder's — `ALERT` for spending above the household's own usual (decision 13, approved 2026-12-03),
which `INS-R17` leaves unsaid.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from spendle.insights.domain.insight import (
    Confidence,
    Estimate,
    EstimatePeriod,
    Evidence,
    Figure,
    Finding,
    RuleName,
    Severity,
    average_of,
    month_evidence,
    the_dedup_key,
    the_excess_of,
    the_sentence,
    total_of,
    transaction_evidence,
)
from spendle.insights.domain.survey import CategoryRow, Survey
from spendle.shared.domain.money import Money

#: `INS-R17`: the two bars a month has to clear, and the distance above the first one that is surer.
ABOVE_PERCENT = 25
ABOVE_MINOR = 5000
WELL_ABOVE_PERCENT = 50


class CategoryAboveUsual:
    """`INS-R17`, `INS-S18`: a category's month past the household's own usual, one finding each."""

    #: `INS-R01`: the rule every finding it answers with is attributed to.
    name = RuleName.CATEGORY_ABOVE_USUAL

    def inspect(self, survey: Survey) -> Sequence[Finding]:
        """`INS-R07`: every category over both of the rule's bars, in the order the rows arrive."""
        findings: list[Finding] = []
        for row in survey.categories:
            found = _the_finding(row=row)
            if found is not None:
                findings.append(found)
        return findings


@dataclass(frozen=True)
class PastTheUsual:
    """`INS-R17`: one category's month past the household's own usual, as the rule worked it out.

    The rule's own working-out, in the terms its sentence is written in: what the month has spent,
    the baseline it is above, the excess, how many months that baseline averaged and the excess as
    a whole per cent of it. It exists so the decision is taken in one place — this record is what
    `the_above_usual_of` answers and what the finding is built from — and it is no other area's
    value: what crosses to the dashboard is `spendle.shared.domain.above_usual`'s record.
    """

    spent: Figure
    usual: Figure
    excess: Figure
    months: int
    percent: int


def the_above_usual_of(*, row: CategoryRow) -> PastTheUsual | None:
    """`INS-R17`: one category's month past the household's own usual, or nothing at all.

    The rule's whole decision on one row, and the only place either of its bars is applied: the
    month's rows totalled, the complete months behind it averaged, the excess and the per cent taken
    from them, and both of `INS-R17`'s thresholds — 25 per cent and 5000 minor units — required. A
    category with no complete month behind it has no average to be above (`average_of` refuses an
    empty set rather than inventing a nought), and a category with no row this month has nothing to
    measure.

    **It is public because a second reader needs the same decision.** The dashboard's Categorized
    Spending panel is told which of its rows are past the household's usual (`DSH-R10`, `DSH-R20`),
    and that answer is this one — so the read that serves it calls this rather than writing a second
    copy of the thresholds, which would be two rules that could disagree.
    """
    if not row.transactions or not row.baseline_months:
        return None
    spent = total_of(_the_month_as_evidence(row=row))
    usual = average_of(_the_months_as_evidence(row=row))
    excess = the_excess_of(spent=spent, usual=usual)
    percent = _the_percent_of(excess=excess, usual=usual)
    if excess.amount.minor_units < ABOVE_MINOR or percent < ABOVE_PERCENT:
        return None
    return PastTheUsual(
        spent=spent,
        usual=usual,
        excess=excess,
        months=len(row.baseline_months),
        percent=percent,
    )


def _the_finding(*, row: CategoryRow) -> Finding | None:
    """`INS-R17`: one category's month as a finding, or nothing when either bar is not cleared."""
    held = the_above_usual_of(row=row)
    if held is None:
        return None
    return _the_raised(
        row=row,
        spent=held.spent,
        usual=held.usual,
        excess=held.excess,
        months=held.months,
        percent=held.percent,
    )


def _the_month_as_evidence(*, row: CategoryRow) -> tuple[Evidence, ...]:
    """`INS-R17`, `INS-R02`: the month's transactions, which is the evidence it names."""
    return tuple(
        transaction_evidence(
            transaction_id=one.transaction_id,
            label=one.label,
            on=one.posted_date,
            amount=Money.from_minor(one.amount_minor),
        )
        for one in row.transactions
    )


def _the_months_as_evidence(*, row: CategoryRow) -> tuple[Evidence, ...]:
    """`INS-R17`, `INS-R02`: the complete months behind the average, as resolvable rows."""
    return tuple(
        month_evidence(month=one.month, amount=Money.from_minor(one.amount_minor))
        for one in row.baseline_months
    )


def _the_percent_of(*, excess: Figure, usual: Figure) -> int:
    """`INS-R17`: how far above the usual the month is, as a whole per cent of the usual.

    A baseline of nothing leaves no percentage to take — every minor unit spent is above it — so the
    reading is the largest step rather than a division by nought, exactly as `PRICE_INCREASED` reads
    a bill that expected nothing.
    """
    usual_minor = abs(usual.amount.minor_units)
    return 100 if usual_minor == 0 else abs(excess.amount.minor_units) * 100 // usual_minor


def _the_raised(
    *,
    row: CategoryRow,
    spent: Figure,
    usual: Figure,
    excess: Figure,
    months: int,
    percent: int,
) -> Finding:
    """`INS-R01`, `INS-R17`: the category's month, as the finding the engine settles and the store
    keeps."""
    return Finding(
        rule=RuleName.CATEGORY_ABOVE_USUAL,
        severity=Severity.ALERT,
        confidence=_the_confidence_of(percent=percent, months=months),
        confidence_measure=(
            f"the average of {months} complete months at {usual.reads_as} a month; "
            f"{spent.reads_as} so far is {percent}% more"
        ),
        explanation=the_sentence(
            row.label,
            " is ",
            spent,
            " so far this month, ",
            excess,
            " above its usual ",
            usual,
            f" a month (the average of {months} complete months)",
        ),
        evidence=(*_the_month_as_evidence(row=row), *_the_months_as_evidence(row=row)),
        dedup_key=the_dedup_key(rule=RuleName.CATEGORY_ABOVE_USUAL, identifies=[row.category_id]),
        estimate=Estimate(
            amount=Money.from_minor(excess.amount.minor_units), period=EstimatePeriod.MONTH
        ),
    )


def _the_confidence_of(*, percent: int, months: int) -> Confidence:
    """`INS-R05`, `INS-R17`: how far above the usual, and how many months are averaged."""
    a_long_way_above = percent >= WELL_ABOVE_PERCENT
    a_months_worth_of_history = months >= 3
    if a_long_way_above and a_months_worth_of_history:
        return Confidence.HIGH
    if a_long_way_above or a_months_worth_of_history:
        return Confidence.MEDIUM
    return Confidence.LOW
