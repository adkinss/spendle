"""`INS-R16`: the `DUPLICATE_SUBSCRIPTION` rule, and the base the folder settled the 25 per cent on.

`INS-R16` is one sentence with four facts in it. Two bills have to be **confirmed**, of the kind
**`SUBSCRIPTION`**, **sharing a category**, and their expected amounts have to be **within 25 per
cent of each other**; the estimate is **the smaller of the two monthly amounts**, and the severity
is `WARNING` **rather than `ALERT`**, "because two subscriptions in one category may both be
wanted".
`INS-S16` adds the pair a member reads — -1599 and -1799 a month in "Entertainment", one insight,
an estimate of 1599 — and `INS-S17` the pair that is not one: two subscriptions of the same amount
in *different* categories raise nothing.

**Which amount the 25 per cent is taken against is the question the folder answered.** `INS-R16`
says "within 25 per cent of each other" and does not say of which. Question 4 of
`docs/mocks/phase-07-insights/README.md`, in the folder approved on 2026-12-03, draws the reading
that the **larger is the base** — which is what makes its own NETFLIX $18.00 and DISNEY PLUS $13.99
pair a duplicate, 22.3 per cent apart against the larger and 28.7 per cent against the smaller. The
reading is pinned by a test below and recorded in `PLAN.md` as the folder's, with a spec amendment
still the user's to make.

**The confidence measure is this rule's own reading, and it is said so.** `INS-R05` lists the
measures of `PRICE_INCREASED` and `CATEGORY_ABOVE_USUAL` and leaves the other four rules needing one
each (question 2 of the same folder). What a member reads here is how close the two amounts are,
because that is what makes two subscriptions likely to be one arrangement: within five per cent is
`HIGH`, within fifteen `MEDIUM`, and further `LOW`.
"""

from __future__ import annotations

from spendle.insights.domain.insight import (
    Confidence,
    EstimatePeriod,
    EvidenceKind,
    Finding,
    RuleName,
    Severity,
    the_dedup_key,
)
from spendle.insights.domain.rules.duplicate_subscription import DuplicateSubscription
from spendle.insights.domain.survey import BillRow, Survey

#: The approved folder's own pair: NETFLIX 18.00 against DISNEY PLUS 13.99 a month, one category.
NETFLIX_MINOR = -1800
DISNEY_PLUS_MINOR = -1399


def a_subscription(
    *,
    bill_id: str = "bill-netflix",
    label: str = "NETFLIX",
    expected_amount_minor: int = -1799,
    category_id: str | None = "category-entertainment",
    times_a_year: int | None = 12,
    confirmed: bool = True,
    is_a_subscription: bool = True,
) -> BillRow:
    """One bill, as `INS-R16` reads it: its kind, its category, its cadence and its amount."""
    return BillRow(
        bill_id=bill_id,
        label=label,
        expected_amount_minor=expected_amount_minor,
        is_confirmed=confirmed,
        times_a_year=times_a_year,
        category_id=category_id,
        is_a_subscription=is_a_subscription,
    )


def the_findings(survey: Survey) -> list[Finding]:
    """What `DUPLICATE_SUBSCRIPTION` finds, which is the whole of what this file is about."""
    return list(DuplicateSubscription().inspect(survey))


def an_entertainment_pair() -> tuple[BillRow, BillRow]:
    """`INS-S16`'s own pair: two subscriptions in one category, -1599 and -1799 a month."""
    return (
        a_subscription(bill_id="bill-netflix", label="NETFLIX", expected_amount_minor=-1599),
        a_subscription(
            bill_id="bill-disney-plus", label="DISNEY PLUS", expected_amount_minor=-1799
        ),
    )


def test_INS_S16_two_subscriptions_in_one_category_raise_one_finding_of_the_smaller() -> None:
    """`INS-S16`, `INS-R16`: one insight, an estimate of 1599, and severity `WARNING`."""
    netflix, disney_plus = an_entertainment_pair()

    findings = the_findings(Survey(bills=(netflix, disney_plus)))

    assert len(findings) == 1
    found = findings[0]
    assert found.rule is RuleName.DUPLICATE_SUBSCRIPTION
    assert found.severity is Severity.WARNING
    assert found.estimate is not None
    assert found.estimate.amount.minor_units == 1599
    assert found.estimate.period is EstimatePeriod.MONTH
    assert {one.kind for one in found.evidence} == {EvidenceKind.BILL}
    assert {one.reference for one in found.evidence} == {"bill-netflix", "bill-disney-plus"}
    read = found.explanation.reads_as()
    assert "15.99" in read
    assert "17.99" in read
    # `INS-R03`: every row the sentence names is one of the finding's own rows.
    assert set(found.explanation.rests_on()) <= set(found.evidence)


def test_the_approved_folders_pair_is_a_duplicate_with_the_larger_amount_as_the_base() -> None:
    """`INS-R16`: 18.00 and 13.99 are 22.3 per cent apart against the larger and 28.7 against the
    smaller, so the pair is a duplicate under the reading the folder approved, and this pins it."""
    findings = the_findings(
        Survey(
            bills=(
                a_subscription(bill_id="bill-netflix", expected_amount_minor=NETFLIX_MINOR),
                a_subscription(bill_id="bill-disney-plus", expected_amount_minor=DISNEY_PLUS_MINOR),
            )
        )
    )

    assert len(findings) == 1
    assert findings[0].estimate is not None
    assert findings[0].estimate.amount.minor_units == 1399


def test_INS_S17_two_subscriptions_of_one_amount_in_different_categories_raise_nothing() -> None:
    """`INS-S17`, `INS-R16`: the pair has to share a category, so the same amount is not enough."""
    one = a_subscription(bill_id="bill-netflix", category_id="category-entertainment")
    another = a_subscription(bill_id="bill-gym", category_id="category-health")

    assert the_findings(Survey(bills=(one, another))) == []


def test_the_estimate_is_the_smaller_of_the_two_monthly_amounts() -> None:
    """`INS-R16`: an amount is scaled from its own cadence before the two are compared."""
    quarterly = a_subscription(
        bill_id="bill-quarterly", label="STREAMING", expected_amount_minor=-4800, times_a_year=4
    )
    monthly = a_subscription(
        bill_id="bill-monthly", label="SPORT", expected_amount_minor=-1800, times_a_year=12
    )

    findings = the_findings(Survey(bills=(quarterly, monthly)))

    assert len(findings) == 1
    assert findings[0].estimate is not None
    # 4800 a quarter is 1600 a month, which is the smaller of the two.
    assert findings[0].estimate.amount.minor_units == 1600


def test_two_bills_that_are_not_of_the_subscription_kind_raise_nothing() -> None:
    """`INS-R16`'s "of the kind `SUBSCRIPTION`": a household's other repeating bills are not
    these."""
    both_subscriptions = Survey(bills=an_entertainment_pair())
    neither_is = Survey(
        bills=(
            a_subscription(bill_id="bill-netflix", is_a_subscription=False),
            a_subscription(bill_id="bill-disney-plus", is_a_subscription=False),
        )
    )

    assert len(the_findings(both_subscriptions)) == 1
    assert the_findings(neither_is) == []


def test_two_bills_in_one_category_further_than_25_per_cent_apart_raise_nothing() -> None:
    """`INS-R16`: 10.00 and 15.00 are a third apart against the larger, which is not a duplicate."""
    cheaper = a_subscription(bill_id="bill-cheaper", expected_amount_minor=-1000)
    dearer = a_subscription(bill_id="bill-dearer", expected_amount_minor=-1500)

    assert the_findings(Survey(bills=(cheaper, dearer))) == []


def test_two_subscriptions_without_a_category_share_none() -> None:
    """`INS-R16`: a bill a member tracks without a category shares no category with anything."""
    one = a_subscription(bill_id="bill-netflix", category_id=None)
    another = a_subscription(bill_id="bill-disney-plus", category_id=None)

    assert the_findings(Survey(bills=(one, another))) == []


def test_an_unconfirmed_subscription_pairs_with_nothing() -> None:
    """`INS-R16`'s "confirmed bills": a candidate is not one, on either side of a pair."""
    netflix, _ = an_entertainment_pair()
    unconfirmed = a_subscription(bill_id="bill-disney-plus", confirmed=False)

    assert the_findings(Survey(bills=(netflix, unconfirmed))) == []
    assert the_findings(Survey(bills=(unconfirmed,))) == []


def test_a_subscription_with_no_cadence_has_no_monthly_amount_and_pairs_with_nothing() -> None:
    """`INS-R16`: the estimate is a month's, so a one-off has none to compare."""
    one_off = a_subscription(bill_id="bill-netflix", times_a_year=None)

    assert the_findings(Survey(bills=(one_off, a_subscription(bill_id="bill-disney-plus")))) == []


def test_three_subscriptions_in_one_category_raise_one_finding_per_qualifying_pair() -> None:
    """`INS-R16`, `SPD-R19`: each pair that matches is its own finding, under its own key."""
    bills = (
        a_subscription(bill_id="bill-a", label="A", expected_amount_minor=-1000),
        a_subscription(bill_id="bill-b", label="B", expected_amount_minor=-1100),
        a_subscription(bill_id="bill-c", label="C", expected_amount_minor=-1200),
    )

    findings = the_findings(Survey(bills=bills))

    assert len(findings) == 3
    assert {one.dedup_key for one in findings} == {
        the_dedup_key(rule=RuleName.DUPLICATE_SUBSCRIPTION, identifies=["bill-a", "bill-b"]),
        the_dedup_key(rule=RuleName.DUPLICATE_SUBSCRIPTION, identifies=["bill-a", "bill-c"]),
        the_dedup_key(rule=RuleName.DUPLICATE_SUBSCRIPTION, identifies=["bill-b", "bill-c"]),
    }


def test_a_pairs_identity_is_its_two_bills_however_their_amounts_move() -> None:
    """`INS-S11`'s premise, `SPD-R19`: the evidence moves and the key does not."""
    before = the_findings(
        Survey(
            bills=(
                a_subscription(bill_id="bill-netflix", expected_amount_minor=-1599),
                a_subscription(bill_id="bill-disney-plus", expected_amount_minor=-1799),
            )
        )
    )
    after = the_findings(
        Survey(
            bills=(
                a_subscription(bill_id="bill-netflix", expected_amount_minor=-1699),
                a_subscription(bill_id="bill-disney-plus", expected_amount_minor=-1899),
            )
        )
    )

    assert len(before) == 1
    assert len(after) == 1
    assert before[0].dedup_key == after[0].dedup_key


def test_the_closer_two_amounts_are_the_higher_the_confidence() -> None:
    """`INS-R05`, `INS-R16`: the measure is how close the pair is, and it is printed beside it."""
    almost_the_same = the_findings(
        Survey(
            bills=(
                a_subscription(bill_id="bill-netflix", expected_amount_minor=-1799),
                a_subscription(bill_id="bill-disney-plus", expected_amount_minor=-1800),
            )
        )
    )[0]
    further_apart = the_findings(Survey(bills=an_entertainment_pair()))[0]

    assert almost_the_same.confidence is Confidence.HIGH
    assert further_apart.confidence is Confidence.MEDIUM
    assert further_apart.confidence.rank < almost_the_same.confidence.rank
    assert "11%" in further_apart.confidence_measure
