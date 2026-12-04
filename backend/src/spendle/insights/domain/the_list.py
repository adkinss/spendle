"""Many findings read at once: `INS-R26`, `INS-R27` and `INS-R13`.

7.4a and 7.4b are about one finding and one member. This is the other shape: a household's findings
read for one member, ordered, counted, and cut down to the ones that member may be told of at all.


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

from spendle.insights.domain.insight import EvidenceKind, Insight
from spendle.insights.domain.states import STORED_STATES, SeenInsight, State
from spendle.shared.domain.pagination import Page


@dataclass(frozen=True)
class HiddenCount:
    """`INS-R26`: how many findings are hidden from this member under one state, and that is why."""

    state: State
    count: int


@dataclass(frozen=True)
class Totals:
    """`INS-R26`: what a member's list counts, and every reason a finding is not in the count."""

    open: int
    hidden: tuple[HiddenCount, ...]


@dataclass(frozen=True)
class TheList:
    """`INS-R26`, `INS-R27`: one page of the findings a member may read, with the totals.

    The page is `spendle.shared.domain.pagination.Page`, the shape every list an endpoint returns
    has, so a client pages an insight list the way it pages a transaction list. The totals are over
    the member's *whole* list rather than the page: they are what a screen says above the list.
    """

    page: Page[SeenInsight]
    totals: Totals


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
