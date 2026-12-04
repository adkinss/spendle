"""The list, its order, its totals and what is out of a member's reach: 7.4c.

Slice 7.4's third task. 7.4a and 7.4b answer for one finding at a time; `INS-R26` and `INS-R27` are
about many at once, and `INS-R13` is about which of them a member may be told of at all.


**Three rules, three different sources.** The open total and the counts of what is hidden come
from the member's own acts (`INS-R26`), the order from the findings' severities and the instants
they were raised (`INS-R27`), and the reach from the accounts area's visibility rule read over
the rows a finding rests on (`INS-R13`). They are proven together because a screen reads them
together.


**The findings are arranged, not run.** No honest arrangement of one household's charges makes
five open findings and three dismissed ones, and the subject here is the read rather than the
rules — which is why `tests/support/insights.py` grows a helper that writes findings through
the real store. What is *not* arranged is anything about the read: the list, the states, the
store and the scope are all the application's own code, and the dismissals below are made by
`DismissTheInsight`, not by a row.


**`INS-R13`'s scenario is `INS-S13`, and it is a read.** It sits in `007`'s engine section, but
what it asserts is that a finding built from a private account "is absent" from another member's
answer while `sam` sees it — so it is proven here, over a real private account with real charges
on it, rather than by any rule's test.

"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

import pytest

from spendle.insights.application.states import DismissTheInsight, ReadOneInsight
from spendle.insights.application.the_list import ReadTheList
from spendle.insights.domain.errors import InsightNotFound
from spendle.insights.domain.insight import Insight, Severity
from spendle.insights.domain.states import State
from spendle.shared.domain.viewer import Role
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.insights import (
    NOW,
    THE_FEES_NAME,
    TheHousehold,
    a_finding,
    a_household_with_fees,
    add_account,
    add_category,
    add_household,
    add_member,
    committed,
    our_database,
    store_findings,
    the_charges,
    the_finding,
    the_run,
    the_viewer,
)

#: `INS-S29`: the five findings the scenario counts open, and the three it counts hidden.
FIVE_OPEN = 5
THREE_DISMISSED = 3
#: How many findings `INS-S29`'s household holds altogether.
EIGHT_FINDINGS = FIVE_OPEN + THREE_DISMISSED
#: `INS-S30`: a page of two, so six findings are three pages and the fourth is past the end.
A_PAGE_OF_TWO = 2


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


async def a_household_of_findings(
    database: TestDatabase, *, how_many: int = EIGHT_FINDINGS
) -> tuple[TheHousehold, list[Insight]]:
    """A household with fees, holding `how_many` findings a member may read.

    The findings are written through the store with a distinct reference each (`SPD-R19`), and each
    rests on a month row: `INS-R13` is not what this arrangement is for, so every one of them is in
    every member's reach (`tests/support/insights.py`'s `a_finding` says why).
    """
    household = await a_household_with_fees(database)
    findings = [
        a_finding(
            household.household_id,
            reference=f"finding {number}",
            raised_at=NOW + timedelta(minutes=number),
        )
        for number in range(how_many)
    ]
    await store_findings(database, household.household_id, findings)
    return household, findings


@pytest.mark.anyio
async def test_INS_S29_the_open_total_is_five_and_three_hidden_as_dismissed(
    database: TestDatabase,
) -> None:
    """`INS-S29`, `INS-R26`: the count a member sees, and why the rest are not in it.

    The three are dismissed by the real act, so what is hidden is hidden the way a member hides it:
    `INS-R26`'s totals are a reading of the states a member's own acts left, not of a column a test
    set. The page holds all eight — `INS-R28` filters the list by state in 7.4d — and five of them
    are counted open.
    """
    household, findings = await a_household_of_findings(database)
    viewer = the_viewer(household, household.member_id)

    async with our_database(database) as (mine, clock):
        dismiss = DismissTheInsight(database=mine, clock=clock)
        for one in findings[FIVE_OPEN:]:
            await dismiss(viewer=viewer, insight_id=one.id)
        the_list = await ReadTheList(database=mine, clock=clock)(
            viewer=viewer, limit=EIGHT_FINDINGS, offset=0
        )

    assert the_list.totals.open == FIVE_OPEN
    assert [(one.state, one.count) for one in the_list.totals.hidden] == [
        (State.DISMISSED, THREE_DISMISSED),
        (State.SNOOZED, 0),
    ]
    assert len(the_list.page.items) == EIGHT_FINDINGS
    assert the_list.page.total == EIGHT_FINDINGS
    hidden = [one for one in the_list.page.items if one.state is not State.OPEN]
    assert len(hidden) == THREE_DISMISSED


@pytest.mark.anyio
async def test_INS_S30_alerts_first_newest_within_and_each_page_once(
    database: TestDatabase,
) -> None:
    """`INS-S30`, `INS-R27`: the order, and paging that returns each finding exactly once.

    Two findings of each severity, raised at an instant of their own, so the order has something to
    get wrong in both halves: severity first, and then the instant within it. The pages are read one
    after another and put back together, because "paging returns each insight once" is a claim about
    the pages together rather than about any one of them (`SPD-R36`).
    """
    household = await a_household_with_fees(database)
    viewer = the_viewer(household, household.member_id)
    raised: dict[str, tuple[Severity, datetime]] = {
        "info newest": (Severity.INFO, NOW + timedelta(hours=5)),
        "alert newest": (Severity.ALERT, NOW + timedelta(hours=3)),
        "warning newest": (Severity.WARNING, NOW + timedelta(hours=4)),
        "alert oldest": (Severity.ALERT, NOW + timedelta(hours=1)),
        "warning oldest": (Severity.WARNING, NOW + timedelta(hours=2)),
        "info oldest": (Severity.INFO, NOW),
    }
    written = {
        reference: a_finding(
            household.household_id,
            severity=severity,
            raised_at=when,
            reference=reference,
        )
        for reference, (severity, when) in raised.items()
    }
    await store_findings(database, household.household_id, list(written.values()))
    in_order = [
        "alert newest",
        "alert oldest",
        "warning newest",
        "warning oldest",
        "info newest",
        "info oldest",
    ]
    expected = [written[reference].id for reference in in_order]

    async with our_database(database) as (mine, clock):
        read = ReadTheList(database=mine, clock=clock)
        whole = await read(viewer=viewer, limit=len(in_order), offset=0)
        pages = [
            await read(viewer=viewer, limit=A_PAGE_OF_TWO, offset=offset)
            for offset in (0, A_PAGE_OF_TWO, 2 * A_PAGE_OF_TWO)
        ]
        past_the_end = await read(viewer=viewer, limit=A_PAGE_OF_TWO, offset=len(in_order))

    assert [one.insight.id for one in whole.page.items] == expected
    assert [one.insight.id for page in pages for one in page.page.items] == expected
    assert past_the_end.page.items == ()


async def a_finding_on_sams_private_account(
    database: TestDatabase,
) -> tuple[TheHousehold, str, Insight]:
    """`INS-S13`: a household whose fees are charged on `sam`'s private account, and the finding.

    The account is `PRIVATE` and `sam`'s own, and the charges that make the fees finding are on that
    account alone — so the one finding a run raises rests on rows another member may not read, which
    is exactly the premise `INS-S13` gives. `ada` is a `MEMBER` of the same household.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        sam = await add_member(connection, household_id)
        ada = await add_member(connection, household_id, role="MEMBER", name="Ada")
        private = await add_account(
            connection, household_id, sam, visibility="PRIVATE", name="Sam's own"
        )
        fees = await add_category(
            connection, household_id, name=THE_FEES_NAME, default_name=THE_FEES_NAME
        )
    household = TheHousehold(
        household_id=household_id, member_id=sam, account_id=private, fees_id=fees
    )
    await the_charges(database, household)
    async with the_run(database) as run:
        outcome = await run()
        assert outcome is not None
        return household, ada, the_finding(outcome)


@pytest.mark.anyio
async def test_INS_S13_a_finding_on_a_private_account_is_absent_for_another_member(
    database: TestDatabase,
) -> None:
    """`INS-S13`, `INS-R13`: absent, and nothing about the account revealed — and `sam` sees it.

    The other member's answer is nought in every part of it: no finding, no open total, and no count
    of what is hidden either, because `ACC-R11` says an account the viewer may not read is answered
    "as if it did not exist" and a count of one tells them it does (`CAT-R35` says the same of a
    category's total).
    """
    household, ada, finding = await a_finding_on_sams_private_account(database)

    async with our_database(database) as (mine, clock):
        read = ReadTheList(database=mine, clock=clock)
        as_sam = await read(viewer=the_viewer(household, household.member_id), limit=10, offset=0)
        as_ada = await read(viewer=the_viewer(household, ada, Role.MEMBER), limit=10, offset=0)

    assert [one.insight.id for one in as_sam.page.items] == [finding.id]
    assert as_sam.totals.open == 1

    assert as_ada.page.items == ()
    assert as_ada.page.total == 0
    assert as_ada.totals.open == 0
    assert [(one.state, one.count) for one in as_ada.totals.hidden] == [
        (State.DISMISSED, 0),
        (State.SNOOZED, 0),
    ]


@pytest.mark.anyio
async def test_INS_S13_a_member_may_not_act_on_a_finding_out_of_their_reach(
    database: TestDatabase,
) -> None:
    """`INS-R13`: the same scope on the acts and on the single read, refused as not there.

    `INS-R13` says a finding out of reach is not *returned*, and an act that accepted it would
    answer the question the list is refused an answer to: that the account exists. The refusal is
    the one a finding nobody holds gets (`ACC-R12`, `IDN-R49`), so the two cases are one answer
    rather than two — and the finding is still `sam`'s to act on, which is what makes the refusal
    about reach rather than about the act.
    """
    household, ada, finding = await a_finding_on_sams_private_account(database)
    ada_viewer = the_viewer(household, ada, Role.MEMBER)

    async with our_database(database) as (mine, clock):
        dismiss = DismissTheInsight(database=mine, clock=clock)
        read_one = ReadOneInsight(database=mine, clock=clock)
        with pytest.raises(InsightNotFound):
            await dismiss(viewer=ada_viewer, insight_id=finding.id)
        with pytest.raises(InsightNotFound):
            await read_one(viewer=ada_viewer, insight_id=finding.id)
        as_sam = await dismiss(
            viewer=the_viewer(household, household.member_id), insight_id=finding.id
        )

    assert as_sam.state is State.DISMISSED


@pytest.mark.anyio
async def test_INS_R12_a_withdrawn_finding_is_not_in_the_list(database: TestDatabase) -> None:
    """`INS-R12`: the row a stopped finding left is kept, and is not a finding a member reads.

    The withdrawn finding is written through the store as one whose instant of withdrawal is on it,
    so what the list leaves out is the row `INS-R12` keeps for the record rather than one a test
    made up.
    """
    household = await a_household_with_fees(database)
    viewer = the_viewer(household, household.member_id)
    still_true = a_finding(
        household.household_id, reference="still true", raised_at=NOW + timedelta(minutes=1)
    )
    stopped = a_finding(
        household.household_id,
        reference="stopped being true",
        raised_at=NOW,
        withdrawn_at=NOW + timedelta(hours=1),
    )
    await store_findings(database, household.household_id, [still_true, stopped])

    async with our_database(database) as (mine, clock):
        the_list = await ReadTheList(database=mine, clock=clock)(viewer=viewer, limit=10, offset=0)

    assert [one.insight.id for one in the_list.page.items] == [still_true.id]
    assert the_list.totals.open == 1
