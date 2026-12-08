"""Many findings read at once: `INS-R26` to `INS-R29` and `INS-R13`.

7.4a and 7.4b are about one finding and one member. This is the other shape: a household's findings
read for one member, ordered, counted, cut down to the ones that member may be told of at all,
narrowed to the state or the rule they asked for, and summed into what they are worth a month
(`INS-R29`).


**The order is total, not merely sorted.** `INS-R27` names two keys — severity, and the time raised
with the newest first among equals — and two findings of one severity raised at one instant would
tie under them. A tie is what breaks paging: a list read twice could return one finding on both
pages and never the other, and `INS-R27`'s "stable order" forbids exactly that. So the order is
settled from the bottom up — by id first, then by the instant, then by severity — and each pass is
Python's stable sort, which is what keeps the pass beneath it as the tie-breaker. `Severity.rank`
is the ranking `spendle.insights.domain.insight` already carries for this requirement.


**Counts say what is not in them.** `INS-R26` has a total of what the member sees open and, in the
same breath, how many are hidden from them and why. Every state a row can hold is named, a count of
nought included: an answer that omitted a reason would leave a caller guessing whether nobody
dismissed anything or nothing was counted (`SPD-R25`).


**A finding out of reach is not counted either.** `INS-R13` returns nothing to a viewer who may not
read the account a finding rests on, and nothing about the account beyond that — so a total that
included such a finding under any heading would be the one thing the requirement forbids, an answer
that says the account exists (`ACC-R11`, and `CAT-R35` says the same of a category's incomplete
total). The reach is decided here from two sets of ids the areas that own those rows answered with:
the transactions behind a finding, and its bills. A month row is in no account, so it is in no
private one either, which is the reading `BIL-R37` makes of a bill with no account.


**A withdrawn finding is not a finding.** `INS-R12` keeps the row after the thing it found stopped
being true, and a list a member acts from holds what is true: the record is kept for the record, not
offered as advice.

"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime

from spendle.insights.domain.insight import (
    Estimate,
    EstimatePeriod,
    EvidenceKind,
    Insight,
    RuleName,
)
from spendle.insights.domain.states import STORED_STATES, SeenInsight, State
from spendle.shared.domain.money import sum_money
from spendle.shared.domain.pagination import Page


@dataclass(frozen=True)
class HiddenCount:
    """`INS-R26`: how many findings are hidden from this member under one state, and that is why."""

    state: State
    count: int


@dataclass(frozen=True)
class InsightFilters:
    """`INS-R28`: what a member asked the list to hold, as the two things a screen offers.

    `None` is the whole list: the approved folder's four state chips are `Open`, `Dismissed`,
    `Snoozed` and `All`, and `All` is nothing asked for rather than a word of its own — so a filter
    that names no state is every state, and a filter that names no rule is all six of `RuleName`.
    The two combine, which is what makes "the open rows of one rule" one answer rather than two.
    """

    state: State | None = None
    rule: RuleName | None = None


#: `INS-R28`: the filter that asks for everything, which is the approved folder's "All" chip — no
#: state named and no rule named. It is a singleton because it is the value a read's own default
#: wants, and an argument default may not be a call.
NOTHING_ASKED_FOR = InsightFilters()


@dataclass(frozen=True)
class RuleCount:
    """`INS-R28`: one rule's own line — what it raised for this member, and what it withheld.

    `raised` is the findings of this rule the member sees open, and `withheld` is the ones hidden
    from them by their own acts. Both are counts of *insights* rather than of what a rule looked at,
    because that is what `INS-S31` measures them against — "the counts per rule match the rows
    returned" — and because nothing in this application records what a rule examined
    (`PLAN.md`'s 7.4d note).
    """

    rule: RuleName
    raised: int
    withheld: int


@dataclass(frozen=True)
class Totals:
    """`INS-R26`: what a member's list counts, and every reason a finding is not in the count."""

    open: int
    hidden: tuple[HiddenCount, ...]


@dataclass(frozen=True)
class TheList:
    """`INS-R26` to `INS-R29`: one page of the findings a member may read, with what they come to.

    The page is `spendle.shared.domain.pagination.Page`, the shape every list an endpoint returns
    has, so a client pages an insight list the way it pages a transaction list. The totals are over
    the member's *whole* list rather than the page: they are what a screen says above the list.

    `per_rule` is `INS-R28`'s line beside it, and it is over the whole list too, for the same
    reason: a screen offers its rule chooser while a filter is on, so the counts cannot be the
    filtered ones. What a filter narrows is `page` and nothing else — and `savings` is the one
    number that is not the whole list's, because `INS-R29` names its own scope: "the insights in the
    state the viewer is looking at". So the rule chooser does not move it and the state chip does.
    """

    page: Page[SeenInsight]
    totals: Totals
    savings: Estimate
    per_rule: tuple[RuleCount, ...]
    #: `INS-R30`: the sync the whole list rests on, so a screen can name it **once** rather than on
    #: every card — and so an empty list can still say when its data was last refreshed. It is the
    #: same instant the rows carry, read once (`INS-R33`).
    last_successful_sync_at: datetime | None = None


def the_order_of(seen: Sequence[SeenInsight]) -> list[SeenInsight]:
    """`INS-R27`: alerts first, then warnings, then info, the newest raised first within each.

    Settled from the bottom up — id, then the instant raised, then severity — because the last pass
    has to be the severity and every pass has to keep what the pass before it decided where it has
    no opinion of its own. That is `INS-R27`'s "stable order": two reads of one list agree, so
    paging returns each finding once.
    """
    by_id = sorted(seen, key=lambda one: one.insight.id)
    newest_first = sorted(by_id, key=lambda one: one.insight.raised_at, reverse=True)
    return sorted(newest_first, key=lambda one: one.insight.severity.rank, reverse=True)


def the_totals_of(seen: Sequence[SeenInsight]) -> Totals:
    """`INS-R26`: the count this member sees open, and every reason a finding is not in it."""
    return Totals(
        open=sum(1 for one in seen if one.state is State.OPEN),
        hidden=tuple(
            HiddenCount(state=state, count=sum(1 for one in seen if one.state is state))
            for state in STORED_STATES
        ),
    )


def the_savings_of(seen: Sequence[SeenInsight]) -> Estimate:
    """`INS-R29`: what these findings are worth a month, as an estimate and never money saved.

    Only the *monthly* estimates are summed, which is `INS-R29`'s own word and the reading the
    approved folder drew: `INS-R18`'s second payment is an `EstimatePeriod.ONE_PAYMENT` estimate —
    the amount of one payment rather than a rate — and a finding with no estimate at all contributes
    nothing rather than nought to a sum. What comes back is an `Estimate`, because that class is
    already how this area names a monthly saving and labels it (`INS-R04`, `SPD-R23`): the period
    travels with the amount, so a caller cannot print the figure without saying what it is for.

    The rows this is given are the ones the reader is looking at — `INS-R29`'s "the state the viewer
    is looking at" — and the caller narrows them, exactly as it narrows a page.
    """
    return Estimate(
        amount=sum_money(
            one.insight.estimate.amount
            for one in seen
            if one.insight.estimate is not None
            and one.insight.estimate.period is EstimatePeriod.MONTH
        ),
        period=EstimatePeriod.MONTH,
    )


def the_rows_a_member_asked_for(
    seen: Sequence[SeenInsight], filters: InsightFilters
) -> list[SeenInsight]:
    """`INS-R28`: the list narrowed to the state and the rule the member asked for.

    Two conditions and one answer, because `INS-S31` has the two filters combine: a filter naming
    both returns the rows that are both, and a filter naming neither returns the whole list. The
    order is the one it was given (`INS-R27`), so a narrowed list is the same list read shorter
    rather than a second reading of the rows.
    """
    return [
        one
        for one in seen
        if (filters.state is None or one.state is filters.state)
        and (filters.rule is None or one.insight.rule is filters.rule)
    ]


def the_counts_per_rule(seen: Sequence[SeenInsight]) -> tuple[RuleCount, ...]:
    """`INS-R28`: every rule of version 1, with what it raised for this member and what it withheld.

    All six rules are named, in the order `RuleName` keeps them, because "each rule" is the
    requirement rather than each rule with something to say: a rule with noughts on both sides is a
    rule that was asked and found nothing, which `INS-R06` makes a fact about the run and `INS-R10`
    keeps apart from a rule that failed.

    A finding out of the member's reach is in neither count, because `INS-R13` forbids the answer
    saying that account exists and every other number here is read over the same set — so a rule's
    two numbers add up to what the list holds for it and never to what the household holds.
    """
    return tuple(
        RuleCount(
            rule=rule,
            raised=sum(1 for one in seen if one.insight.rule is rule and one.state is State.OPEN),
            withheld=sum(
                1 for one in seen if one.insight.rule is rule and one.state is not State.OPEN
            ),
        )
        for rule in RuleName
    )


def the_references(insights: Sequence[Insight], kind: EvidenceKind) -> tuple[str, ...]:
    """`INS-R02`, `INS-R13`: the references of one kind these findings cite, each named once.

    One id per row rather than one per finding: two findings resting on one transaction ask about it
    together, and the question `INS-R13` puts to another area is about rows rather than findings.
    Written here rather than in either read of `spendle.insights.application`, because both the list
    and the one finding an act is about ask it, and one copy is one thing to keep right.
    """
    return tuple(
        dict.fromkeys(row.reference for one in insights for row in one.evidence if row.kind is kind)
    )


def rests_only_on_rows_the_viewer_may_read(
    insight: Insight,
    *,
    readable_transactions: Collection[str],
    readable_bills: Collection[str],
) -> bool:
    """`INS-R13`: whether every row of this finding sits where this viewer may read it.

    The two sets are what the areas that own those rows answered with, so nothing here decides who
    may read an account: `ACC-R09` and `ACC-R11` are the accounts area's rule and `BIL-R36` is the
    bills area's, each read where its own table is. What this function is, is the one place that
    asks the question of a finding — and it is asked of the acts and the single read as well as of
    the list, because `INS-R13` says an insight out of reach is not returned.
    """
    for row in insight.evidence:
        if row.kind is EvidenceKind.TRANSACTION and row.reference not in readable_transactions:
            return False
        if row.kind is EvidenceKind.BILL and row.reference not in readable_bills:
            return False
    return True


def the_findings_in_reach(
    insights: Sequence[Insight],
    *,
    readable_transactions: Collection[str],
    readable_bills: Collection[str],
) -> list[Insight]:
    """`INS-R13`, `INS-R12`: the findings a member may read, in the order they were given.

    Two rules and one answer, because both are about what a finding *is* to this member: one whose
    account they may not read is not theirs to be told of, and one that was withdrawn is not a
    finding any more.
    """
    return [
        one
        for one in insights
        if one.is_open
        and rests_only_on_rows_the_viewer_may_read(
            one, readable_transactions=readable_transactions, readable_bills=readable_bills
        )
    ]
