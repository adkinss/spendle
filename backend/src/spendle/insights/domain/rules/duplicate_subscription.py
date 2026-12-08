"""`INS-R16`: `DUPLICATE_SUBSCRIPTION` — two subscriptions in one category, priced alike.

One requirement, read as five decisions.

**A pair, not a group.** `INS-R16` names "two confirmed bills", so the unit is a pair and a
household with three subscriptions in one category has as many findings as it has matching pairs.
Each pair is its own finding under its own key — the rule's name and the two bill ids, sorted
(`the_dedup_key`, `SPD-R19`) — so a pair whose amounts move keeps its identity (`INS-S11`) and a
pair that stops matching is withdrawn (`INS-S12`).

**Both sides are confirmed subscriptions with a cadence and a category.** The kind, the confirmation
and the category are the requirement's own words; the cadence is what makes the estimate a month's,
and a bill with no cadence (`BIL-R13`'s one-off) has no monthly amount to compare.

**The 25 per cent is taken against the larger amount.** `INS-R16` says "within 25 per cent of each
other" and does not say of which; question 4 of `docs/mocks/phase-07-insights/README.md`, in the
folder approved on 2026-12-03, draws the larger as the base — which is what makes its own NETFLIX
$18.00 and DISNEY PLUS $13.99 pair a duplicate. The reading is pinned by a test of its own
(`test_the_approved_folders_pair_is_a_duplicate_with_the_larger_amount_as_the_base`) and recorded in
`PLAN.md`, with a spec amendment still the user's to make.

**The estimate is the smaller of the two monthly amounts**, scaled from each bill's own cadence
(`INS-R04`, `spendle.insights.domain.rates`), and the severity is `WARNING` rather than `ALERT` —
which `INS-R16` says itself, "because two subscriptions in one category may both be wanted".

**The confidence measure is this rule's own reading, and it is said so.** `INS-R05` lists no measure
for this rule (question 2 of the same folder), so what is printed beside the confidence is how close
the two amounts are — the distance between them as a per cent of the larger — because closeness is
what makes two subscriptions likely to be one arrangement: within five per cent is `HIGH`, within
fifteen `MEDIUM`, and further `LOW`.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import combinations

from spendle.insights.domain.insight import (
    Confidence,
    Estimate,
    EstimatePeriod,
    Figure,
    Finding,
    RuleName,
    Severity,
    bill_evidence,
    the_dedup_key,
    the_sentence,
)
from spendle.insights.domain.rates import the_monthly_amount
from spendle.insights.domain.survey import BillRow, Survey
from spendle.shared.domain.money import Money

#: `INS-R16`: the room two amounts have around each other for the pair to be a duplicate, as a per
#: cent of the larger, and the two distances inside it that are surer than the rest.
WITHIN_PERCENT = 25
VERY_CLOSE_PERCENT = 5
CLOSE_PERCENT = 15


class DuplicateSubscription:
    """`INS-R16`, `INS-S16`: two subscriptions in one category that cost nearly the same."""

    #: `INS-R01`: the rule every finding it answers with is attributed to.
    name = RuleName.DUPLICATE_SUBSCRIPTION

    def inspect(self, survey: Survey) -> Sequence[Finding]:
        """`INS-R07`: every matching pair, in the order the bills arrive."""
        candidates = [
            one
            for one in survey.bills
            if one.is_a_subscription and one.is_confirmed and one.times_a_year is not None
        ]
        return [
            _the_finding(first=first, second=second)
            for first, second in combinations(candidates, 2)
            if _are_a_duplicate_pair(first=first, second=second)
        ]


def _the_monthly_amount_of(bill: BillRow) -> int:
    """`INS-R16`, `INS-R04`: what this bill comes to in a month, whole minor units.

    A bill with no cadence is dropped before it reaches here (`_are_a_duplicate_pair`), because the
    estimate is a month's and a one-off has none to give.
    """
    if bill.times_a_year is None:
        raise ValueError("a subscription with no cadence has no monthly amount (INS-R16)")
    return the_monthly_amount(
        amount_minor=bill.expected_amount_minor, times_a_year=bill.times_a_year
    )


def _are_a_duplicate_pair(*, first: BillRow, second: BillRow) -> bool:
    """`INS-R16`: two bills sharing a category, within 25 per cent of each other's expected amount.

    The comparison is between the two *monthly* amounts, so a monthly subscription and a quarterly
    one are compared like for like; the room is taken against the larger of the two, which is the
    base the approved folder settled; and a bill with no category shares none, so it is never half
    of a pair.
    """
    if first.category_id is None or first.category_id != second.category_id:
        return False
    if first.times_a_year is None or second.times_a_year is None:
        return False
    return _how_far_apart(first=first, second=second) <= WITHIN_PERCENT


def _how_far_apart(*, first: BillRow, second: BillRow) -> int:
    """`INS-R16`: the two monthly amounts' distance as a whole per cent of the larger of them.

    The larger is the base (`DUPLICATE_SUBSCRIPTION`'s docstring), and two amounts of nought are no
    distance apart at all rather than a division by nought.
    """
    larger = max(abs(_the_monthly_amount_of(first)), abs(_the_monthly_amount_of(second)))
    smaller = min(abs(_the_monthly_amount_of(first)), abs(_the_monthly_amount_of(second)))
    return 0 if larger == 0 else (larger - smaller) * 100 // larger


def _the_finding(*, first: BillRow, second: BillRow) -> Finding:
    """`INS-R01`, `INS-R16`: one matching pair, as the finding the engine settles and the store
    keeps."""
    one = bill_evidence(
        bill_id=first.bill_id,
        label=first.label,
        amount=Money.from_minor(first.expected_amount_minor),
    )
    other = bill_evidence(
        bill_id=second.bill_id,
        label=second.label,
        amount=Money.from_minor(second.expected_amount_minor),
    )
    smaller = min(abs(_the_monthly_amount_of(first)), abs(_the_monthly_amount_of(second)))
    apart = _how_far_apart(first=first, second=second)
    # `INS-R03`: the amount the sentence prints for each bill is a figure of that bill's own row.
    first_monthly = Figure(
        amount=Money.from_minor(abs(_the_monthly_amount_of(first))), from_evidence=(one,)
    )
    second_monthly = Figure(
        amount=Money.from_minor(abs(_the_monthly_amount_of(second))), from_evidence=(other,)
    )
    return Finding(
        rule=RuleName.DUPLICATE_SUBSCRIPTION,
        severity=Severity.WARNING,
        confidence=_the_confidence_of(apart=apart),
        confidence_measure=f"the two prices are {apart}% apart",
        explanation=the_sentence(
            first.label,
            " (",
            first_monthly,
            " a month) and ",
            second.label,
            " (",
            second_monthly,
            " a month) are similar subscriptions in the same category.",
        ),
        evidence=(one, other),
        dedup_key=the_dedup_key(
            rule=RuleName.DUPLICATE_SUBSCRIPTION,
            identifies=[first.bill_id, second.bill_id],
        ),
        estimate=Estimate(
            amount=Money.from_minor(smaller),
            period=EstimatePeriod.MONTH,
        ),
    )


def _the_confidence_of(*, apart: int) -> Confidence:
    """`INS-R05`, `INS-R16`: the closer the pair, the surer the rule is that they are one thing."""
    if apart <= VERY_CLOSE_PERCENT:
        return Confidence.HIGH
    if apart <= CLOSE_PERCENT:
        return Confidence.MEDIUM
    return Confidence.LOW
