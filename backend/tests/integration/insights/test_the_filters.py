"""The list's filters, and what each rule raised or withheld: 7.4d.

Slice 7.4's fourth task. 7.4c built the list, its order and its totals; `INS-R28` adds the two
things a member does *to* a list — narrow it to one state or one rule — and the line a screen
shows beside it, saying what each rule raised and what it withheld.


**The counts are of insights, and the scenario says so.** `INS-S31` gives "insights from three rules
and a rule that withheld" and requires "the counts per rule match the rows returned", so a rule's
count is read against what the list itself returns for that rule rather than against a number of
its own: what a rule *looked at* is not stored anywhere (`PLAN.md`'s 7.4d design note names
that, and the approved folder's `rules.html` numbers wait for a slice that records it).


**What the filter narrows, and what it does not.** The rows, and only the rows: the totals of
`INS-R26` and the counts stay over the member's whole list, because that is what the approved
folder's four state chips count. Both halves are asserted below, so the decision is held by a
test rather than by a note.


**The acts are the application's own.** The two findings that are withheld are withheld by
`DismissTheInsight` and `SnoozeTheInsight`, so the states the counts are read from are the rows
those acts leave rather than rows a test set — and the findings themselves are written through
the real store (`tests/support/insights.py` says why they are arranged rather than run).

"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence

import pytest

from spendle.insights.application.states import DismissTheInsight, SnoozeTheInsight
from spendle.insights.application.the_list import ReadTheList
from spendle.insights.domain.insight import Insight, RuleName
from spendle.insights.domain.states import SeenInsight, State
from spendle.insights.domain.the_list import InsightFilters
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.insights import (
    TheHousehold,
    a_finding,
    a_household_with_fees,
    our_database,
    store_findings,
    the_viewer,
)

#: `INS-S31`: the three rules whose findings this member sees open.
THE_RULES_THEY_SEE = (
    RuleName.PRICE_INCREASED,
    RuleName.DUPLICATE_SUBSCRIPTION,
    RuleName.CATEGORY_ABOVE_USUAL,
)
#: `INS-S31`: the rule that withheld — its finding the member dismissed, so it counts raised 0.
THE_DISMISSED_RULE = RuleName.BILL_EARLIER_OR_EXTRA
#: The rule whose finding the member snoozed, which is the second way a rule withholds one.
THE_SNOOZED_RULE = RuleName.NEW_REPEATING_CHARGE
#: The sixth rule of version 1, which has nothing to say in this household and is counted anyway.
THE_SILENT_RULE = RuleName.BANK_FEES
#: How long the snooze is set for, so the finding is hidden while the clock stands still.
A_MONTH = 30
#: `INS-S31`: one finding per rule that has something to say, and none at all for the sixth.
FINDINGS = len(RuleName) - 1
OPEN_ROWS = len(THE_RULES_THEY_SEE)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


async def a_finding_from_every_rule(
    database: TestDatabase,
) -> tuple[TheHousehold, dict[RuleName, Insight]]:
    """One finding per rule, for every rule except the one this household has nothing to say about.

    A rule's own count has to be read against rows of its own, which is why each rule with a finding
    gets one: the three whose findings are left open, and the two whose findings the test's own acts
    hide. `BANK_FEES` holds no finding at all, which is the sixth case the line has to answer for —
    a rule that ran and found nothing is named with noughts, because "each rule" is the requirement
    rather than "each rule with something to say".
    """
    household = await a_household_with_fees(database)
    findings = {
        rule: a_finding(household.household_id, rule=rule, reference=str(rule))
        for rule in RuleName
        if rule is not THE_SILENT_RULE
    }
    await store_findings(database, household.household_id, list(findings.values()))
    return household, findings


def the_ids_of(rows: Sequence[SeenInsight]) -> list[str]:
    """The ids of the rows one read returned, in the order it returned them."""
    return [one.insight.id for one in rows]


def the_rows_of(rows: Sequence[SeenInsight], rule: RuleName) -> list[SeenInsight]:
    """The rows one read returned for one rule, which is what `INS-S31` counts a rule's by."""
    return [one for one in rows if one.insight.rule is rule]


@pytest.mark.anyio
async def test_INS_S31_each_filter_narrows_and_the_counts_match_the_rows_returned(
    database: TestDatabase,
) -> None:
    """`INS-S31`, `INS-R28`: two filters over one list, and a count per rule that the rows confirm.

    Every claim `INS-S31` makes is read off the list itself: the state filter returns the rows of
    that state, the rule filter the rows of that rule, the two together the rows that are both —
    and for each of the six rules, `raised` is what the list returns for it with `OPEN` asked for,
    `raised + withheld` is what it returns unfiltered, with the withheld half matching the dismissed
    and snoozed readings row for row. The silent rule is named with noughts, because a rule with
    nothing to say is still a rule the line reports on.
    """
    household, findings = await a_finding_from_every_rule(database)
    viewer = the_viewer(household, household.member_id)

    async with our_database(database) as (mine, clock):
        await DismissTheInsight(database=mine, clock=clock)(
            viewer=viewer, insight_id=findings[THE_DISMISSED_RULE].id
        )
        await SnoozeTheInsight(database=mine, clock=clock)(
            viewer=viewer, insight_id=findings[THE_SNOOZED_RULE].id, days=A_MONTH
        )
        read = ReadTheList(database=mine, clock=clock)
        whole = await read(viewer=viewer, limit=FINDINGS, offset=0)
        open_only = await read(
            viewer=viewer, filters=InsightFilters(state=State.OPEN), limit=FINDINGS, offset=0
        )
        dismissed = await read(
            viewer=viewer, filters=InsightFilters(state=State.DISMISSED), limit=FINDINGS, offset=0
        )
        snoozed = await read(
            viewer=viewer, filters=InsightFilters(state=State.SNOOZED), limit=FINDINGS, offset=0
        )
        the_one_rule = await read(
            viewer=viewer, filters=InsightFilters(rule=THE_DISMISSED_RULE), limit=FINDINGS, offset=0
        )
        both = await read(
            viewer=viewer,
            filters=InsightFilters(state=State.OPEN, rule=THE_DISMISSED_RULE),
            limit=FINDINGS,
            offset=0,
        )

    # Each filter narrows the answer, and the two of them combine: open, dismissed and snoozed are
    # three disjoint readings of the one list, the rule filter takes one rule's rows out of it, and
    # asking for open rows of the dismissed rule returns nothing at all. The state reading is
    # compared with the whole list filtered the same way, because the order is `INS-R27`'s (`7.4c`)
    # rather than this slice's — and the rows it holds are checked against the three rules meant.
    assert len(whole.page.items) == FINDINGS
    assert whole.page.total == FINDINGS
    assert the_ids_of(open_only.page.items) == [
        one.insight.id for one in whole.page.items if one.state is State.OPEN
    ]
    assert sorted(the_ids_of(open_only.page.items)) == sorted(
        findings[rule].id for rule in THE_RULES_THEY_SEE
    )
    assert the_ids_of(dismissed.page.items) == [findings[THE_DISMISSED_RULE].id]
    assert the_ids_of(snoozed.page.items) == [findings[THE_SNOOZED_RULE].id]
    assert the_ids_of(the_one_rule.page.items) == [findings[THE_DISMISSED_RULE].id]
    assert the_one_rule.page.total == 1
    assert both.page.items == ()
    assert both.page.total == 0

    # The line beside the list names each of the six rules, in the order `RuleName` keeps them.
    assert [one.rule for one in whole.per_rule] == list(RuleName)

    # What each rule raised and withheld, checked against what the list itself returned for it: the
    # open reading is the raised half, and the dismissed and snoozed readings together are the
    # withheld half, so no count here is a number of its own.
    for counted in whole.per_rule:
        assert counted.raised == len(the_rows_of(open_only.page.items, counted.rule)), counted
        assert counted.withheld == len(the_rows_of(dismissed.page.items, counted.rule)) + len(
            the_rows_of(snoozed.page.items, counted.rule)
        ), counted
        assert counted.raised + counted.withheld == len(the_rows_of(whole.page.items, counted.rule))

    assert [(one.rule, one.raised, one.withheld) for one in whole.per_rule] == [
        (rule, 1, 0) for rule in THE_RULES_THEY_SEE
    ] + [
        (THE_DISMISSED_RULE, 0, 1),
        (THE_SNOOZED_RULE, 0, 1),
        (THE_SILENT_RULE, 0, 0),
    ]

    # The filter narrows the rows rather than the report: the totals and the counts are over the
    # member's whole list, which is what the four state chips of the approved folder count.
    assert open_only.totals == whole.totals
    assert open_only.per_rule == whole.per_rule
    assert whole.totals.open == OPEN_ROWS
