"""`INS-R17`: the `CATEGORY_ABOVE_USUAL` rule, and its two thresholds.

`INS-R17` is one sentence with four facts in it. A category's spending **so far this month** has to
exceed **both** its 3-month baseline **by at least 25 per cent** *and* **by at least 5000 minor
units**; the baseline is **the average of that category's spending in the last 3 complete months
from the 1st up to the same day**; the estimate is **the difference so far**; and the evidence is
**the month's transactions in that category**. `INS-S18` adds what a member reads — "Dining" 6000
above the average at the same point, one insight, an estimate of 6000 — and `INS-S19` the case that
is *not* one: 20 per cent above but only 2000 more, because both thresholds must be met.

**The two thresholds are why the meal pair has to be read twice.** 6000 above a 24000 baseline is
exactly 25 per cent, which `INS-S18`'s "at least" admits; the same 6000 above a 40000 baseline is
15 per cent and raises nothing; 2000 above a 10000 baseline is 20 per cent and raises nothing
either.

**What the finding rests on is both halves of the arithmetic.** `INS-R17` names the month's
transactions as the evidence, and `INS-R03` requires every figure a sentence prints to be one of the
finding's own rows — and the sentence names the baseline too — so the finding carries the month's
transactions *and* the three months the baseline was averaged from, which is what the approved
folder's `evidence.html` draws: December's transactions with their sum, and the three complete
months read the 1st to the 16th with their average.

**The confidence measure is the one `INS-R05` names for this rule** — the months averaged — and the
severity is the approved folder's, `ALERT` for spending above the household's own usual
(decision 13, approved 2026-12-03), which `INS-R17` leaves unsaid.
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
from spendle.insights.domain.rules.category_above_usual import CategoryAboveUsual
from spendle.insights.domain.survey import (
    CategoryRow,
    MonthOfSpending,
    SpendingRow,
    Survey,
)
from spendle.shared.domain.timezone import YearMonth

#: `INS-S18`: "Dining" spent 30000 in the month so far against a 24000 baseline, which is the 6000
#: the scenario names and exactly the 25 per cent `INS-R17` asks for.
DINING_BASELINE_MINOR = -24000
DINING_SPENT_MINOR = -30000
DINING_EXCESS_MINOR = 6000


def a_month(*, month: str, amount_minor: int) -> MonthOfSpending:
    """`INS-R17`: one complete month's slice, read the 1st up to the same day of the month."""
    year, number = month.split("-")
    return MonthOfSpending(month=YearMonth(int(year), int(number)), amount_minor=amount_minor)


def the_three_months_behind(
    *, amount_minor: int = DINING_BASELINE_MINOR
) -> tuple[MonthOfSpending, ...]:
    """The last three complete months before December 2026, each read to the same day."""
    return (
        a_month(month="2026-09", amount_minor=amount_minor),
        a_month(month="2026-10", amount_minor=amount_minor),
        a_month(month="2026-11", amount_minor=amount_minor),
    )


def a_spending(*, transaction_id: str, amount_minor: int) -> SpendingRow:
    """`INS-R17`, `INS-R02`: one transaction of the month, which is the rule's own evidence."""
    return SpendingRow(
        transaction_id=transaction_id,
        label="WHOLE FOODS MARKET",
        posted_date=date(2026, 12, 9),
        amount_minor=amount_minor,
    )


def a_category(
    *,
    label: str = "Dining",
    spent: tuple[int, ...] = (DINING_SPENT_MINOR,),
    baseline: tuple[MonthOfSpending, ...] | None = None,
) -> CategoryRow:
    """One category, with the month's transactions and the months behind them."""
    return CategoryRow(
        category_id="category-dining",
        label=label,
        transactions=tuple(
            a_spending(transaction_id=f"txn-dining-{index}", amount_minor=amount_minor)
            for index, amount_minor in enumerate(spent)
        ),
        baseline_months=the_three_months_behind() if baseline is None else baseline,
    )


def the_findings(survey: Survey) -> list[Finding]:
    """What `CATEGORY_ABOVE_USUAL` finds, which is the whole of what this file is about."""
    return list(CategoryAboveUsual().inspect(survey))


def test_INS_S18_dining_six_thousand_above_its_baseline_raises_one_of_six_thousand() -> None:
    """`INS-S18`, `INS-R17`: 6000 above a 24000 average is 25 per cent and 6000, so it is raised."""
    survey = Survey(categories=(a_category(),))

    findings = the_findings(survey)

    assert len(findings) == 1
    found = findings[0]
    assert found.rule is RuleName.CATEGORY_ABOVE_USUAL
    assert found.severity is Severity.ALERT
    assert found.estimate is not None
    assert found.estimate.amount.minor_units == DINING_EXCESS_MINOR
    assert found.estimate.period is EstimatePeriod.MONTH
    # `INS-R17`: the month's transactions are the evidence, and the months behind them are too,
    # because the sentence names the baseline and `INS-R03` allows it no row of its own.
    assert {one.kind for one in found.evidence} == {EvidenceKind.TRANSACTION, EvidenceKind.MONTH}
    assert {one.reference for one in found.evidence} == {
        "txn-dining-0",
        "2026-09",
        "2026-10",
        "2026-11",
    }
    assert set(found.explanation.rests_on()) <= set(found.evidence)
    read = found.explanation.reads_as()
    # 30000, 6000 and 24000 minor units read as dollars, which is how a member sees them.
    assert "300.00" in read
    assert "60.00" in read
    assert "240.00" in read


def test_INS_S19_twenty_per_cent_above_with_only_two_thousand_more_raises_nothing() -> None:
    """`INS-S19`, `INS-R17`: both thresholds must be met, and 2000 over 10000 is 20 per cent."""
    baseline = the_three_months_behind(amount_minor=-10000)
    survey = Survey(categories=(a_category(spent=(-12000,), baseline=baseline),))

    assert the_findings(survey) == []


def test_six_thousand_above_a_forty_thousand_baseline_is_too_small_a_percentage() -> None:
    """`INS-R17`: the amount bar is cleared and the percentage one is not, so nothing is raised."""
    baseline = the_three_months_behind(amount_minor=-40000)
    survey = Survey(categories=(a_category(spent=(-46000,), baseline=baseline),))

    assert the_findings(survey) == []


def test_a_category_far_above_its_baseline_by_a_small_amount_raises_nothing() -> None:
    """`INS-R17`: 50 per cent above a 4000 baseline is 2000, and 2000 is under the 5000 floor."""
    baseline = the_three_months_behind(amount_minor=-4000)
    survey = Survey(categories=(a_category(spent=(-6000,), baseline=baseline),))

    assert the_findings(survey) == []


def test_a_category_with_no_months_behind_it_has_no_average_to_be_above() -> None:
    """`INS-R17`: the baseline is an average of complete months, and nothing has no average."""
    survey = Survey(categories=(a_category(baseline=()),))

    assert the_findings(survey) == []


def test_a_category_that_spent_nothing_this_month_raises_nothing() -> None:
    """`INS-R17`: spending has to *exceed* the baseline, so a quiet month says nothing."""
    survey = Survey(categories=(a_category(spent=()),))

    assert the_findings(survey) == []


def test_a_category_under_its_baseline_raises_nothing() -> None:
    """`INS-R17`: a month below the household's own usual is not a finding."""
    survey = Survey(categories=(a_category(spent=(-18000,)),))

    assert the_findings(survey) == []


def test_the_baseline_is_the_average_of_the_months_behind_and_not_one_of_them() -> None:
    """`INS-R17`: 30000, 24000 and 18000 average to 24000, which 30000 is exactly 25 pc above."""
    survey = Survey(
        categories=(
            a_category(
                spent=(-30000,),
                baseline=(
                    a_month(month="2026-09", amount_minor=-30000),
                    a_month(month="2026-10", amount_minor=-24000),
                    a_month(month="2026-11", amount_minor=-18000),
                ),
            ),
        )
    )

    findings = the_findings(survey)

    assert len(findings) == 1
    assert findings[0].estimate is not None
    assert findings[0].estimate.amount.minor_units == DINING_EXCESS_MINOR


def test_every_transaction_of_the_month_is_evidence_and_they_sum_to_what_was_spent() -> None:
    """`INS-R17`, `INS-R03`: the month's transactions are named, and their sum is what was spent."""
    survey = Survey(categories=(a_category(spent=(-12000, -12000, -6000)),))

    found = the_findings(survey)[0]

    named = {one.reference for one in found.evidence if one.kind is EvidenceKind.TRANSACTION}
    assert named == {"txn-dining-0", "txn-dining-1", "txn-dining-2"}
    assert found.estimate is not None
    assert found.estimate.amount.minor_units == DINING_EXCESS_MINOR


def test_the_confidence_names_the_months_the_baseline_was_averaged_from() -> None:
    """`INS-R05`, `INS-R17`: this rule's own measure is the months averaged, printed beside it."""
    found = the_findings(Survey(categories=(a_category(),)))[0]

    assert found.confidence is Confidence.MEDIUM
    assert "3 complete months" in found.confidence_measure


def test_further_above_an_average_of_three_months_is_the_surer_reading() -> None:
    """`INS-R05`: how far above, and how many months are behind the average, both count."""
    just_over = the_findings(Survey(categories=(a_category(spent=(-30000,)),)))[0]
    # 42000 is 75 per cent above the 24000 baseline, where 30000 is exactly 25.
    far_above = the_findings(Survey(categories=(a_category(spent=(-42000,)),)))[0]

    assert far_above.confidence.rank > just_over.confidence.rank


def test_a_category_that_spent_against_no_baseline_raises_when_the_amount_is_large() -> None:
    """`INS-R17`: a baseline of nothing is a percentage with no division, as the price rule reads
    one."""
    baseline = the_three_months_behind(amount_minor=0)
    survey = Survey(categories=(a_category(spent=(-6000,), baseline=baseline),))

    findings = the_findings(survey)

    assert len(findings) == 1
    assert findings[0].estimate is not None
    assert findings[0].estimate.amount.minor_units == 6000


def test_each_category_is_read_against_its_own_baseline() -> None:
    """`INS-R17`: a baseline is a category's own, so another category's spending is not in it."""
    dining = a_category()
    shopping = CategoryRow(
        category_id="category-shopping",
        label="Shopping",
        transactions=(a_spending(transaction_id="txn-shopping", amount_minor=-30000),),
        baseline_months=the_three_months_behind(amount_minor=-30000),
    )

    findings = the_findings(Survey(categories=(dining, shopping)))

    assert len(findings) == 1
    assert findings[0].dedup_key.endswith("category-dining")
