"""The engine: what one run makes of what the rules find, and of what is already stored.

`INS-R01` to `INS-R14`. The engine is two steps and one answer. `run_the_rules` asks every
rule what it finds in the data read once for the whole run (`INS-R07`) and records a rule that
failed instead of letting its silence pass for having nothing to say (`INS-R10`).
`the_engine_run` compares those findings with the insights the household already holds, so a
second run raises nothing new (`INS-R07`, `SPD-R19`), a finding whose evidence moved keeps its
identity and is updated (`INS-R11`), a finding that stopped being true is withdrawn with the
withdrawal kept on the row (`INS-R12`), and a finding whose explanation names a row that is
not its own evidence is refused rather than stored (`INS-R02`, `INS-R03`).

**No database is needed here, and that is this slice's own claim.** What the engine is handed
is one run's findings and the rows already stored; what it answers with is the rows the store
should now hold. The three tables, the reads that gather the survey and the persistence of
this answer are slice 7.2's; the six rules of `007` section 3.3 are 7.3's; the per-member
states, the filters and the list are 7.4's. So each scenario test below asserts the engine's
own answer, and where a scenario ends in something this layer cannot be — a stored row, a
database nothing changed, a viewer's scope, a sync that triggered a run — the docstring names
the slice that proves that half: `INS-S14` is 7.2's, and `INS-S13` and `INS-S09` are 7.4's.

**The rules this file drives are real rules, and what is under test is the engine around
them.** The scenarios of `007` section 4.2 are written about "a rule that finds something"
(`INS-S07`, `INS-S10`), so the engine has to be driven by something that finds. The rules
below compute their findings out of the survey they are handed, with the thresholds the spec
itself names, and every assertion below is about a row the engine did or did not produce — a
test that only asserted on the rules would be a test of this file.

The household is the approved mock folder's: Sam Rivera's, at the folder's own clock,
Wednesday 16 December 2026 at 08:00 in `America/New_York`.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta

from spendle.insights.domain.engine import (
    RuleFailure,
    run_the_engine,
    run_the_rules,
    the_engine_run,
)
from spendle.insights.domain.insight import (
    Confidence,
    Estimate,
    EstimatePeriod,
    Evidence,
    Finding,
    RuleName,
    Severity,
    average_of,
    bill_evidence,
    month_evidence,
    the_dedup_key,
    the_excess_of,
    the_sentence,
    total_of,
    transaction_evidence,
)
from spendle.insights.domain.states import State, dismissing, the_state_a_member_sees
from spendle.shared.domain.money import Money
from spendle.shared.domain.syncing import SyncedData
from spendle.shared.domain.timezone import YearMonth
from tests.support.fixed_clock import FixedClock

HOUSEHOLD = "household-rivera"
#: The whole folder's clock: 16 December 2026, 08:00 where the household is (`SPD-R05`).
NOW = FixedClock.at(2026, 12, 16, 8, 0, time_zone="America/New_York")
SEPTEMBER = YearMonth(2026, 9)
OCTOBER = YearMonth(2026, 10)
NOVEMBER = YearMonth(2026, 11)
DECEMBER = YearMonth(2026, 12)


@dataclass(frozen=True)
class Charge:
    """One payment the survey carries: the merchant, the row, the date and the amount."""

    merchant: str
    transaction_id: str
    on: date
    amount_minor: int


@dataclass(frozen=True)
class MonthSpend:
    """One category's month, read to a day, as the rows it is made of (`INS-R17`).

    The rows are what a finding of that rule rests on, and the total is the rows' own
    arithmetic rather than a figure written beside them (`SPD-R36`).
    """

    category: str
    month: YearMonth
    read_to_day: int
    rows: tuple[Charge, ...]

    @property
    def total_minor(self) -> int:
        """What the month's rows come to, the figure the rule compares with its baseline."""
        return sum(one.amount_minor for one in self.rows)


@dataclass(frozen=True)
class Subscription:
    """One confirmed subscription: a bill, the category it sits in and what it expects a month."""

    bill_id: str
    label: str
    category: str
    monthly_minor: int


@dataclass(frozen=True)
class Survey:
    """The rows one run is computed over (`INS-R07`).

    The engine never reads this: a rule does, and what a rule reads is the rules' own business
    — which is why the real survey arrives with the six rules in slice 7.3 and this file
    drives the engine with the smallest one its own rules need, holding real rows rather than
    stand-ins.
    """

    charges: tuple[Charge, ...] = ()
    months: tuple[MonthSpend, ...] = ()
    subscriptions: tuple[Subscription, ...] = ()


def a_charge(*, merchant: str, on: date, amount_minor: int, number: int = 1) -> Charge:
    """One row, with an id that reads as the row it is, so a reference can be checked by eye."""
    return Charge(
        merchant=merchant,
        transaction_id=f"tx-{merchant.lower()}-{number}",
        on=on,
        amount_minor=amount_minor,
    )


def the_charges(merchant: str, rows: Sequence[tuple[date, int]]) -> tuple[Charge, ...]:
    """One merchant's rows, one per date and amount given, in the order given."""
    return tuple(
        a_charge(merchant=merchant, on=on, amount_minor=amount_minor, number=index)
        for index, (on, amount_minor) in enumerate(rows, start=1)
    )


def cleanpro() -> tuple[Charge, ...]:
    """CLEANPRO's four rows of $95.00 a month, the survey `INS-R19`'s rule speaks about."""
    return the_charges(
        "CLEANPRO",
        (
            (date(2026, 8, 31), -9500),
            (date(2026, 9, 30), -9500),
            (date(2026, 10, 31), -9500),
            (date(2026, 11, 30), -9500),
        ),
    )


def a_month(
    category: str, *, month: YearMonth, read_to_day: int, amounts: Sequence[int]
) -> MonthSpend:
    """One category's month read to a day, whose rows carry one amount each."""
    rows = tuple(
        a_charge(
            merchant=f"{category.upper()}-{index}",
            on=date(month.year, month.month, index + 1),
            amount_minor=amount,
            number=index + 1,
        )
        for index, amount in enumerate(amounts)
    )
    return MonthSpend(category=category, month=month, read_to_day=read_to_day, rows=rows)


def shopping(*, in_december: Sequence[int] = (-18450, -12999, -8551)) -> tuple[MonthSpend, ...]:
    """Shopping as the approved folder draws it: $400.00 this month against $320, $280 and $300.

    September, October and November are each read on the 1st to the 16th, because that is the
    slice of them `INS-R17`'s baseline averages, and December's three rows are the finding's
    own evidence.
    """
    return (
        a_month("Shopping", month=SEPTEMBER, read_to_day=16, amounts=(-32000,)),
        a_month("Shopping", month=OCTOBER, read_to_day=16, amounts=(-28000,)),
        a_month("Shopping", month=NOVEMBER, read_to_day=16, amounts=(-30000,)),
        a_month("Shopping", month=DECEMBER, read_to_day=16, amounts=in_december),
    )


def a_subscription(
    *, label: str, category: str = "Entertainment", monthly_minor: int
) -> Subscription:
    """One confirmed subscription, in the category the duplicate rule groups by (`INS-R16`)."""
    return Subscription(
        bill_id=f"bill-{label.lower().replace(' ', '-')}",
        label=label,
        category=category,
        monthly_minor=monthly_minor,
    )


def the_survey(
    *,
    charges: Sequence[Charge] = (),
    months: Sequence[MonthSpend] = (),
    subscriptions: Sequence[Subscription] = (),
) -> Survey:
    """The rows one run is computed over, from whatever a test hands over."""
    return Survey(charges=tuple(charges), months=tuple(months), subscriptions=tuple(subscriptions))


def as_evidence(charge: Charge) -> Evidence:
    """One charge as the evidence row a finding names it by (`INS-R02`)."""
    return transaction_evidence(
        transaction_id=charge.transaction_id,
        label=charge.merchant,
        on=charge.on,
        amount=Money.from_minor(charge.amount_minor),
    )


def the_pair(*, netflix_minor: int = -1800, disney_minor: int = -1399) -> Survey:
    """The duplicate pair as the approved folder draws it: two subscriptions in one category."""
    return the_survey(
        subscriptions=(
            a_subscription(label="NETFLIX", monthly_minor=netflix_minor),
            a_subscription(label="DISNEY PLUS", monthly_minor=disney_minor),
        )
    )


class RepeatingCharges:
    """`INS-R19`'s rule in miniature: a merchant the survey charges twice or more, unanswered.

    Its confidence is `INS-R05`'s own measure for this rule — how many occurrences it saw — so
    two rows are Medium and four are High, and its estimate is the rows' average, a month's
    amount. The ruled-upon version of it is slice 7.3's; what this file needs is a rule that
    finds something out of the rows it is handed, so that the engine has findings to
    reconcile.
    """

    name = RuleName.NEW_REPEATING_CHARGE
    severity = Severity.WARNING
    #: `INS-R05`: from four occurrences at one amount, the rule has seen enough to be sure of it.
    HIGH_FROM = 4

    def inspect(self, survey: Survey) -> tuple[Finding, ...]:
        """Every merchant charged more than once, in name order, so a run is deterministic."""
        by_merchant: dict[str, list[Charge]] = {}
        for charge in survey.charges:
            by_merchant.setdefault(charge.merchant, []).append(charge)
        findings: list[Finding] = []
        for merchant in sorted(by_merchant):
            rows = sorted(by_merchant[merchant], key=lambda one: one.on)
            if len(rows) < 2:
                continue
            evidence = tuple(as_evidence(one) for one in rows)
            monthly = average_of(evidence)
            findings.append(
                Finding(
                    rule=self.name,
                    severity=self.severity,
                    confidence=(
                        Confidence.HIGH if len(rows) >= self.HIGH_FROM else Confidence.MEDIUM
                    ),
                    confidence_measure=f"{len(rows)} occurrences",
                    explanation=the_sentence(
                        f"{merchant} has charged ", monthly, f" a month {len(rows)} times."
                    ),
                    evidence=evidence,
                    dedup_key=the_dedup_key(rule=self.name, identifies=[merchant]),
                    estimate=Estimate(amount=abs(monthly.amount)),
                )
            )
        return tuple(findings)


class SpendingAboveUsual:
    """`INS-R17`'s rule in miniature: this month's slice against the three months read before it.

    Both thresholds are the spec's own, so either can be driven with data rather than with a
    knob: the month must be above its baseline by at least 25 per cent *and* by at least 5000
    minor units. A category with no complete month behind it has no baseline and is passed
    over.
    """

    name = RuleName.CATEGORY_ABOVE_USUAL
    severity = Severity.ALERT
    TWENTY_FIVE_PER_CENT = 25
    #: `INS-R17`: ... and by at least 5000 minor units, so a small move is never a finding.
    BY_AT_LEAST_MINOR = 5000

    def inspect(self, survey: Survey) -> tuple[Finding, ...]:
        """One finding per above-baseline category, in name order, so a run is deterministic."""
        by_category: dict[str, list[MonthSpend]] = {}
        for month in survey.months:
            by_category.setdefault(month.category, []).append(month)
        findings: list[Finding] = []
        for category in sorted(by_category):
            months = sorted(by_category[category], key=lambda one: one.month)
            in_progress, baseline = months[-1], months[:-1]
            if not baseline:
                continue
            spent = total_of(tuple(as_evidence(one) for one in in_progress.rows))
            usual = average_of(
                tuple(
                    month_evidence(month=one.month, amount=Money.from_minor(one.total_minor))
                    for one in baseline
                )
            )
            above = the_excess_of(spent=spent, usual=usual)
            if above.amount.minor_units < self.BY_AT_LEAST_MINOR:
                continue
            if (
                above.amount.minor_units * 100
                < abs(usual.amount.minor_units) * self.TWENTY_FIVE_PER_CENT
            ):
                continue
            findings.append(
                Finding(
                    rule=self.name,
                    severity=self.severity,
                    confidence=(Confidence.HIGH if len(baseline) >= 3 else Confidence.MEDIUM),
                    confidence_measure=f"{len(baseline)} months averaged",
                    explanation=the_sentence(
                        f"{category} is ",
                        spent,
                        " so far this month, against a ",
                        usual,
                        " three-month baseline — ",
                        above,
                        " above it.",
                    ),
                    evidence=(*spent.from_evidence, *usual.from_evidence),
                    dedup_key=the_dedup_key(
                        rule=self.name, identifies=[category, str(in_progress.month)]
                    ),
                    estimate=Estimate(amount=above.amount),
                )
            )
        return tuple(findings)


class TwoSubscriptionsAlike:
    """`INS-R16`'s rule in miniature: two subscriptions in one category, close in amount.

    The base the 25 per cent is read against is the larger of the two, which is the approved
    mock folder's reading of the question `INS-R16` leaves open; the estimate is the smaller
    of the two amounts, and the severity is `WARNING` rather than `ALERT`, because two
    subscriptions in one category may both be wanted.
    """

    name = RuleName.DUPLICATE_SUBSCRIPTION
    severity = Severity.WARNING
    TWENTY_FIVE_PER_CENT = 25
    #: `INS-R05`: how far apart the pair sits is this rule's own measure of its own confidence.
    CLOSE_PER_CENT = 10

    def inspect(self, survey: Survey) -> tuple[Finding, ...]:
        """One finding per category holding exactly such a pair, in name order."""
        by_category: dict[str, list[Subscription]] = {}
        for subscription in survey.subscriptions:
            by_category.setdefault(subscription.category, []).append(subscription)
        findings: list[Finding] = []
        for category in sorted(by_category):
            pair = sorted(by_category[category], key=lambda one: abs(one.monthly_minor))
            if len(pair) != 2:
                continue
            smaller, larger = pair
            apart = (
                (abs(larger.monthly_minor) - abs(smaller.monthly_minor))
                * 100
                // abs(larger.monthly_minor)
            )
            if apart > self.TWENTY_FIVE_PER_CENT:
                continue
            smaller_row = bill_evidence(
                bill_id=smaller.bill_id,
                label=smaller.label,
                amount=Money.from_minor(smaller.monthly_minor),
            )
            larger_row = bill_evidence(
                bill_id=larger.bill_id,
                label=larger.label,
                amount=Money.from_minor(larger.monthly_minor),
            )
            findings.append(
                Finding(
                    rule=self.name,
                    severity=self.severity,
                    confidence=(
                        Confidence.HIGH if apart <= self.CLOSE_PER_CENT else Confidence.MEDIUM
                    ),
                    confidence_measure=f"{apart} per cent apart",
                    explanation=the_sentence(
                        f"{larger.label} at ",
                        larger_row,
                        f" a month and {smaller.label} at ",
                        smaller_row,
                        f" a month share {category}, {apart} per cent apart.",
                    ),
                    evidence=(smaller_row, larger_row),
                    dedup_key=the_dedup_key(
                        rule=self.name, identifies=[smaller.bill_id, larger.bill_id]
                    ),
                    estimate=Estimate(amount=abs(Money.from_minor(smaller.monthly_minor))),
                )
            )
        return tuple(findings)


class CannotBeRead:
    """A rule that fails: `INS-R10` requires the engine to record it, not to pass its silence on."""

    name = RuleName.BANK_FEES

    def inspect(self, survey: Survey) -> tuple[Finding, ...]:
        """Fail the way a rule fails when the rows behind it cannot be read at all."""
        raise RuntimeError("the fees category could not be read")


class NamesARowThatIsNotItsOwn:
    """A rule whose explanation names a row outside its evidence, which `INS-R03` forbids."""

    name = RuleName.PRICE_INCREASED

    def inspect(self, survey: Survey) -> tuple[Finding, ...]:
        """Answer with a finding citing a row it does not carry, so the engine must refuse it."""
        rows = tuple(as_evidence(one) for one in survey.charges)
        return (
            Finding(
                rule=self.name,
                severity=Severity.WARNING,
                confidence=Confidence.HIGH,
                confidence_measure="one occurrence",
                explanation=the_sentence("A charge of ", rows[0], " was seen."),
                evidence=rows[1:],
                dedup_key=the_dedup_key(rule=self.name, identifies=["NETFLIX"]),
            ),
        )


class FindsNothingToShow:
    """A rule whose finding carries no evidence, which `INS-R02` forbids the engine to raise."""

    name = RuleName.BILL_EARLIER_OR_EXTRA

    def inspect(self, survey: Survey) -> tuple[Finding, ...]:
        """Answer with a finding a member could not weigh, so the engine must refuse it."""
        return (
            Finding(
                rule=self.name,
                severity=Severity.ALERT,
                confidence=Confidence.HIGH,
                confidence_measure="two payments",
                explanation=the_sentence("A bill was paid twice inside one window."),
                evidence=(),
                dedup_key=the_dedup_key(rule=self.name, identifies=["bill-broadband"]),
            ),
        )


def test_INS_S01_a_finding_becomes_an_insight_that_carries_everything_it_needs() -> None:
    """`INS-R01`, `INS-S01`: the rule, severity, confidence, sentence, rows, estimate, time, key.

    The requirement is a list of fields, so the insight is checked field by field: the rule
    that made it, its severity and confidence with the measure that confidence came from, its
    one-sentence explanation, the rows themselves, its monthly estimate, the instant it was
    raised, the household and its deduplication key — and an id that is a version 7 UUID of
    that instant (`SPD-R05`).
    """
    outcome = run_the_engine(
        household_id=HOUSEHOLD,
        rules=(RepeatingCharges(),),
        survey=the_survey(charges=cleanpro()),
        known=(),
        clock=NOW,
    )

    assert outcome.raised
    assert not outcome.updated
    assert not outcome.withdrawn
    (insight,) = outcome.raised
    assert insight.rule is RuleName.NEW_REPEATING_CHARGE
    assert insight.severity is Severity.WARNING
    assert insight.confidence is Confidence.HIGH
    assert insight.confidence_measure == "4 occurrences"
    assert insight.explanation == "CLEANPRO has charged $95.00 a month 4 times."
    assert [one.reference for one in insight.evidence] == [one.transaction_id for one in cleanpro()]
    assert insight.estimate == Estimate(amount=Money.from_minor(9500))
    assert insight.raised_at == NOW.now()
    assert insight.updated_at == NOW.now()
    assert insight.household_id == HOUSEHOLD
    assert insight.dedup_key == "NEW_REPEATING_CHARGE:CLEANPRO"
    assert uuid.UUID(insight.id).version == 7


def test_INS_S02_a_rule_that_finds_nothing_raises_nothing_and_its_rows_resolve() -> None:
    """`INS-R02`, `INS-S02`: one row is below the rule's threshold, and a named row really is a
    row.

    Two halves of the requirement, because they are one question asked twice. With a single
    charge the rule is silent (`INS-R06`) and nothing at all is raised, not even an empty one;
    with four, every reference the finding names is one of the survey's own transaction ids,
    which is what "resolvable to the transaction it names" comes to at this layer. Reading
    those ids back out of the database is slice 7.2's.
    """
    below_the_threshold = run_the_engine(
        household_id=HOUSEHOLD,
        rules=(RepeatingCharges(),),
        survey=the_survey(charges=cleanpro()[:1]),
        known=(),
        clock=NOW,
    )

    assert below_the_threshold.raised == ()
    assert below_the_threshold.insights == ()
    assert below_the_threshold.reports[0].findings == ()

    (report,) = run_the_rules(rules=(RepeatingCharges(),), survey=the_survey(charges=cleanpro()))
    (finding,) = report.findings
    assert {one.reference for one in finding.evidence} == {one.transaction_id for one in cleanpro()}


def test_INS_S03_the_figures_in_the_explanation_are_the_figures_of_its_evidence() -> None:
    """`INS-R03`, `INS-S03`: the sentence is built from the rows, so no figure sits beside them.

    The sentence names what was spent, the baseline it is read against and how far above it
    the month is, and each of the three is worked out from the finding's own rows rather than
    written into the prose by hand. Moving a row moves the sentence with it: the second run's
    sentence names the new figures and the old one nowhere, which is the property the
    requirement exists for.
    """
    (report,) = run_the_rules(rules=(SpendingAboveUsual(),), survey=the_survey(months=shopping()))
    (finding,) = report.findings

    assert [one.minor_units for one in finding.explanation.figures()] == [-40000, -30000, 10000]
    assert finding.explanation.reads_as() == (
        "Shopping is $400.00 so far this month, against a $300.00 three-month baseline — "
        "$100.00 above it."
    )
    named = {abs(one.amount.minor_units) for one in finding.explanation.rests_on()}
    assert named <= {abs(one.amount.minor_units) for one in finding.evidence}

    (moved,) = run_the_rules(
        rules=(SpendingAboveUsual(),),
        survey=the_survey(months=shopping(in_december=(-25000, -25000, -25000))),
    )
    (moved_finding,) = moved.findings

    assert [one.minor_units for one in moved_finding.explanation.figures()] == [
        -75000,
        -30000,
        45000,
    ]
    assert "$750.00" in moved_finding.explanation.reads_as()
    assert "$400.00" not in moved_finding.explanation.reads_as()


def test_INS_S04_an_estimate_is_a_whole_number_of_minor_units_a_month_and_says_so() -> None:
    """`INS-R04`, `INS-S04`: the estimate is minor units, a month's, and labelled an estimate.

    The four rows are $95.00 a month, so the estimate is 9500 minor units — an integer rather
    than a rounded decimal — its period is a month, and the words a screen prints beside it
    say both that it is a month's and that it is an estimate rather than money already saved
    (`SPD-R23`).
    """
    outcome = run_the_engine(
        household_id=HOUSEHOLD,
        rules=(RepeatingCharges(),),
        survey=the_survey(charges=cleanpro()),
        known=(),
        clock=NOW,
    )

    (insight,) = outcome.raised
    estimate = insight.estimate
    assert estimate is not None
    assert estimate.amount == Money.from_minor(9500)
    assert isinstance(estimate.amount.minor_units, int)
    assert estimate.period is EstimatePeriod.MONTH
    assert estimate.in_words == "about $95.00 a month"


def test_INS_S05_confidence_comes_from_the_rules_own_measure() -> None:
    """`INS-R05`, `INS-S05`: four occurrences are surer than two, and the measure is printed.

    The two runs differ only in how many times the same amount was seen, which is this rule's
    own measure of its own confidence, and the words a screen shows beside the word travel
    with it, so a member can weigh a confidence rather than trust it. `PRICE_INCREASED`'s
    measure — how far a price moved and how often the old amount was seen — is slice 7.3's;
    what is held here is that the confidence on an insight is the rule's own answer and not
    the engine's guess.
    """
    twice = run_the_rules(rules=(RepeatingCharges(),), survey=the_survey(charges=cleanpro()[:2]))
    four_times = run_the_rules(rules=(RepeatingCharges(),), survey=the_survey(charges=cleanpro()))
    (seen_twice,) = twice[0].findings
    (seen_four,) = four_times[0].findings

    assert seen_twice.confidence is Confidence.MEDIUM
    assert seen_twice.confidence_measure == "2 occurrences"
    assert seen_four.confidence is Confidence.HIGH
    assert seen_four.confidence_measure == "4 occurrences"
    assert seen_four.confidence.rank > seen_twice.confidence.rank


def test_INS_S06_every_rule_is_asked_and_a_finding_without_evidence_is_refused() -> None:
    """`INS-R06`, `INS-S06`: one report per rule in the order given, and no finding without rows.

    The second half of `INS-R02` belongs here too: a rule that answers with a finding no
    member could weigh has that finding refused and the reason written against the rule,
    because raising it would put an insight into the list with nothing behind it. The "each of
    the six rules has its own named test" half of the scenario is slice 7.3's, where the six
    rules are.
    """
    reports = run_the_rules(
        rules=(RepeatingCharges(), FindsNothingToShow(), SpendingAboveUsual()),
        survey=the_survey(charges=cleanpro(), months=shopping()),
    )

    assert [one.rule for one in reports] == [
        "NEW_REPEATING_CHARGE",
        "BILL_EARLIER_OR_EXTRA",
        "CATEGORY_ABOVE_USUAL",
    ]
    assert len(reports[0].findings) == 1
    assert reports[1].findings == ()
    assert reports[1].failure is not None
    assert reports[1].failure.reason == "A finding with no evidence a person can read."
    assert len(reports[2].findings) == 1


def test_INS_S07_three_runs_leave_two_insights_and_never_a_third() -> None:
    """`INS-R07`, `INS-S07`, `SPD-R19`: the later runs raise nothing and leave the same two rows.

    Two rules find two things, and each run is handed what the run before it left — which is
    what the store hands the next run. The second and the third raise nothing at all, and the
    two insights are the same two, by id and by key, rather than a third appearing beside
    them. Slice 7.2 proves the same about rows in the database.
    """
    survey = the_survey(charges=cleanpro(), months=shopping())
    rules = (RepeatingCharges(), SpendingAboveUsual())

    first = run_the_engine(household_id=HOUSEHOLD, rules=rules, survey=survey, known=(), clock=NOW)
    assert len(first.raised) == 2
    assert len(first.insights) == 2

    second = run_the_engine(
        household_id=HOUSEHOLD, rules=rules, survey=survey, known=first.insights, clock=NOW
    )
    assert second.raised == ()
    assert second.updated == ()
    assert len(second.unchanged) == 2

    third = run_the_engine(
        household_id=HOUSEHOLD, rules=rules, survey=survey, known=second.insights, clock=NOW
    )
    assert third.raised == ()
    assert [one.id for one in third.insights] == [one.id for one in first.insights]
    assert [one.dedup_key for one in third.insights] == [one.dedup_key for one in first.insights]
    assert [one.updated_at for one in third.insights] == [one.updated_at for one in first.insights]


def test_INS_S08_two_runs_over_one_household_at_one_instant_are_identical() -> None:
    """`INS-R08`, `INS-S08`: the same rows at the same instant answer with the same insights.

    Determinism is read the way the spec means it: the engine is handed the rows the run
    before it left — which is what a store does — and it answers identically, row for row,
    down to the update times, because nothing was raised and nothing moved. A run that read
    the clock twice, or that let the order in which the rules reached their findings into a
    row, would fail this.
    """
    survey = the_survey(
        charges=cleanpro(),
        months=shopping(),
        subscriptions=(
            a_subscription(label="NETFLIX", monthly_minor=-1800),
            a_subscription(label="DISNEY PLUS", monthly_minor=-1399),
        ),
    )
    rules = (RepeatingCharges(), SpendingAboveUsual(), TwoSubscriptionsAlike())

    first = run_the_engine(household_id=HOUSEHOLD, rules=rules, survey=survey, known=(), clock=NOW)
    second = run_the_engine(
        household_id=HOUSEHOLD, rules=rules, survey=survey, known=first.insights, clock=NOW
    )

    assert len(first.raised) == 3
    assert second.insights == first.insights
    assert second == the_engine_run(
        household_id=HOUSEHOLD, reports=second.reports, known=first.insights, clock=NOW
    )


def test_INS_S10_one_rule_failing_leaves_the_others_and_is_recorded_against_it() -> None:
    """`INS-R10`, `INS-S10`: the two rules that found something did, and the third is written
    down.

    The rule that fails is in the middle of the run, so what is under test is that a failure
    neither stops the rules after it nor leaves a nought where its finding would have been:
    its own report carries the failure and the reason, and the other two rules' findings are
    raised as usual. The banner a screen draws for it, and "never a nought in its counts"
    (`INS-R28`), are 7.4's and 7.5's.
    """
    outcome = run_the_engine(
        household_id=HOUSEHOLD,
        rules=(RepeatingCharges(), CannotBeRead(), SpendingAboveUsual()),
        survey=the_survey(charges=cleanpro(), months=shopping()),
        known=(),
        clock=NOW,
    )

    assert {one.rule for one in outcome.raised} == {
        RuleName.NEW_REPEATING_CHARGE,
        RuleName.CATEGORY_ABOVE_USUAL,
    }
    (failure,) = outcome.failures
    assert isinstance(failure, RuleFailure)
    assert failure.rule == "BANK_FEES"
    assert "the fees category could not be read" in failure.reason
    assert outcome.reports[1].findings == ()
    assert len(outcome.reports[2].findings) == 1
    assert len(outcome.insights) == 2


def test_INS_S35_a_reworded_rule_updates_a_stored_finding_and_a_dismissal_survives() -> None:
    """`INS-R11`, `INS-S35`: a change in the sentence updates the row in place, and it stays
    dismissed.

    A finding already stored keeps the sentence the rule rendered when it was raised. When the
    rule's own wording changes — which is what the member asked for on 2026-12-07 — the row has
    to take the new sentence, or the household would keep reading the old one for ever. Nothing
    about the finding changes: its id, its raised time and the fingerprint of its evidence are the
    same, so a member's dismissal, which is keyed to that fingerprint (`INS-R23`), still holds.

    The rule driven here is this file's own miniature, as every engine test's is; the ruled-upon
    sentences are slice 7.3's, and that a dismissal is kept in a table is 7.2's.
    """
    clock = FixedClock.at(2026, 12, 16, 8, 0, time_zone="America/New_York")
    rules = (RepeatingCharges(),)

    first = run_the_engine(
        household_id=HOUSEHOLD,
        rules=rules,
        survey=the_survey(charges=cleanpro()),
        known=(),
        clock=clock,
    )
    (insight,) = first.raised
    dismissed = dismissing(insight=insight, member_id="sam", reason=None, at=clock.now())
    # The row as a member read it before the rule was reworded.
    stored = replace(insight, explanation="CLEANPRO has charged $95.00 a month, 4 times.")

    clock.advance(timedelta(days=1))
    second = run_the_engine(
        household_id=HOUSEHOLD,
        rules=rules,
        survey=the_survey(charges=cleanpro()),
        known=(stored,),
        clock=clock,
    )

    assert second.raised == ()
    (updated,) = second.updated
    assert updated.id == insight.id
    assert updated.raised_at == insight.raised_at
    assert updated.evidence_fingerprint == insight.evidence_fingerprint
    assert updated.explanation == insight.explanation
    assert updated.explanation != stored.explanation

    seen = the_state_a_member_sees(
        insight=updated,
        act=dismissed,
        now=clock.now(),
        synced=SyncedData(last_successful_sync_at=clock.now()),
    )
    assert seen.state is State.DISMISSED


def test_INS_S11_changed_evidence_updates_the_insight_and_keeps_its_identity() -> None:
    """`INS-R11`, `INS-S11`: one amount moves, the pair still matches, and it is the same
    insight.

    Its id, its key and the instant it was raised are unchanged — the finding is the same
    finding — while its rows, its sentence and its figures are the new ones and the instant it
    was updated moves. Nothing is raised a second time, which is what "rather than appear
    twice" forbids. Writing that update to the database is slice 7.2's.
    """
    clock = FixedClock.at(2026, 12, 16, 8, 0, time_zone="America/New_York")
    rules = (TwoSubscriptionsAlike(),)

    first = run_the_engine(
        household_id=HOUSEHOLD, rules=rules, survey=the_pair(), known=(), clock=clock
    )
    (insight,) = first.raised
    assert insight.explanation == (
        "NETFLIX at $18.00 a month and DISNEY PLUS at $13.99 a month share Entertainment, "
        "22 per cent apart."
    )

    clock.advance(timedelta(hours=6))
    second = run_the_engine(
        household_id=HOUSEHOLD,
        rules=rules,
        survey=the_pair(netflix_minor=-1750),
        known=first.insights,
        clock=clock,
    )

    assert second.raised == ()
    (updated,) = second.updated
    assert updated.id == insight.id
    assert updated.dedup_key == insight.dedup_key
    assert updated.raised_at == insight.raised_at
    assert updated.updated_at == clock.now()
    assert updated.updated_at > insight.updated_at
    assert updated.evidence != insight.evidence
    assert "$17.50" in updated.explanation
    assert updated.estimate == Estimate(amount=Money.from_minor(1399))


def test_INS_S12_a_finding_that_stops_being_true_is_withdrawn_and_its_row_is_kept() -> None:
    """`INS-R12`, `INS-S12`: the pair no longer matches, so the insight is withdrawn, not
    deleted.

    The withdrawal is a fact about the row rather than a disappearance: it keeps its id, its
    key and every row it rested on, and gains the instant it was withdrawn, and it is answered
    apart from the findings of the run rather than among them. That the row is kept in a table
    is slice 7.2's, and that no member reads it among the open ones is 7.4's.
    """
    clock = FixedClock.at(2026, 12, 16, 8, 0, time_zone="America/New_York")
    rules = (TwoSubscriptionsAlike(),)

    first = run_the_engine(
        household_id=HOUSEHOLD, rules=rules, survey=the_pair(), known=(), clock=clock
    )
    (insight,) = first.raised

    clock.advance(timedelta(days=1))
    second = run_the_engine(
        household_id=HOUSEHOLD,
        rules=rules,
        survey=the_pair(netflix_minor=-2500),
        known=first.insights,
        clock=clock,
    )

    assert second.raised == ()
    assert second.unchanged == ()
    (withdrawn,) = second.withdrawn
    assert withdrawn.id == insight.id
    assert withdrawn.is_withdrawn
    assert not withdrawn.is_open
    assert withdrawn.withdrawn_at == clock.now()
    assert withdrawn.evidence == insight.evidence
    assert withdrawn.explanation == insight.explanation
    assert withdrawn.estimate == insight.estimate
    assert second.insights == (withdrawn,)


def test_INS_R03_a_finding_naming_a_row_that_is_not_on_it_is_refused() -> None:
    """`INS-R03`, `INS-R02`: a sentence citing a row the finding does not carry is never raised.

    The requirement says an explanation and its evidence can never disagree. What makes that
    structural rather than hopeful is that a finding whose sentence names a row outside its
    own evidence is refused at the door, recorded against the rule that answered with it, and
    never becomes an insight a member reads.
    """
    outcome = run_the_engine(
        household_id=HOUSEHOLD,
        rules=(NamesARowThatIsNotItsOwn(),),
        survey=the_survey(charges=cleanpro()),
        known=(),
        clock=NOW,
    )

    assert outcome.raised == ()
    (failure,) = outcome.failures
    assert failure.rule == "PRICE_INCREASED"
    assert failure.reason == "A finding's explanation names a row that is not its evidence."


def test_INS_R04_an_average_of_rows_is_a_whole_number_of_minor_units() -> None:
    """`INS-R04`, `INS-R17`: an averaged baseline is minor units, rounded half away from zero.

    Two rows of $10.00 and $10.01 average to half a cent, which is not an amount: the figure
    is 1001 minor units, the half rounded away from zero, which is the rounding `SPD-R02`
    gives a parsed amount. The rows it came from travel with it, so a sentence naming it can
    still be checked against them (`INS-R03`).
    """
    rows = (
        transaction_evidence(
            transaction_id="tx-grocer-1",
            label="GROCER",
            on=date(2026, 11, 2),
            amount=Money.from_minor(-1000),
        ),
        transaction_evidence(
            transaction_id="tx-grocer-2",
            label="GROCER",
            on=date(2026, 11, 9),
            amount=Money.from_minor(-1001),
        ),
    )

    average = average_of(rows)
    assert average.amount == Money.from_minor(-1001)
    assert average.from_evidence == rows


def test_INS_R07_two_rules_that_reach_the_same_finding_produce_one_insight() -> None:
    """`INS-R07`, `SPD-R19`: one key is one insight, however many computations reach it.

    The same computation is run twice, which is what two rules reaching one finding comes to
    at this layer, and the household is left with one insight rather than two: the second
    finding's key has already been reached in this run, so it is neither a second row nor a
    second id.
    """
    outcome = run_the_engine(
        household_id=HOUSEHOLD,
        rules=(RepeatingCharges(), RepeatingCharges()),
        survey=the_survey(charges=cleanpro()),
        known=(),
        clock=NOW,
    )

    assert len(outcome.raised) == 1
    assert len(outcome.reports) == 2
    assert len(outcome.reports[1].findings) == 1


def test_INS_R01_the_dedup_key_is_the_same_however_the_things_are_ordered() -> None:
    """`INS-R01`, `SPD-R19`: the key is the finding's identity, so the order of its parts is not.

    Two bills named in either order make one key, and a key names the rule as well as the
    things it found, so the same things reached by two different rules are two findings rather
    than one.
    """
    one_order = the_dedup_key(rule=RuleName.DUPLICATE_SUBSCRIPTION, identifies=["bill-a", "bill-b"])
    the_other = the_dedup_key(rule=RuleName.DUPLICATE_SUBSCRIPTION, identifies=["bill-b", "bill-a"])

    assert one_order == the_other
    assert one_order.startswith("DUPLICATE_SUBSCRIPTION:")
    assert the_dedup_key(rule=RuleName.BANK_FEES, identifies=["cat-fees"]) != (
        the_dedup_key(rule=RuleName.DUPLICATE_SUBSCRIPTION, identifies=["cat-fees"])
    )


def test_INS_R12_an_insight_withdrawn_and_then_true_again_is_open_under_its_own_id() -> None:
    """`INS-R12`, `INS-R11`: a withdrawn insight is kept, so the finding's return revives it.

    The pair matches, then does not, then does again. The third run answers with the first
    run's id — the row was never deleted, so it is the same insight coming back rather than a
    new one — and the withdrawal is cleared, which is what "recorded rather than deleted"
    needs the row to have kept.
    """
    clock = FixedClock.at(2026, 12, 16, 8, 0, time_zone="America/New_York")
    rules = (TwoSubscriptionsAlike(),)

    first = run_the_engine(
        household_id=HOUSEHOLD, rules=rules, survey=the_pair(), known=(), clock=clock
    )
    (insight,) = first.raised

    clock.advance(timedelta(days=1))
    apart = run_the_engine(
        household_id=HOUSEHOLD,
        rules=rules,
        survey=the_pair(netflix_minor=-2500),
        known=first.insights,
        clock=clock,
    )
    (withdrawn,) = apart.withdrawn

    clock.advance(timedelta(days=1))
    back = run_the_engine(
        household_id=HOUSEHOLD, rules=rules, survey=the_pair(), known=apart.insights, clock=clock
    )

    assert back.raised == ()
    (revived,) = back.updated
    assert revived.id == insight.id
    assert revived.is_open
    assert revived.withdrawn_at is None
    assert withdrawn.withdrawn_at is not None
