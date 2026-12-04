"""The savings total and the freshness behind every finding: 7.4e. `INS-S32`, `INS-S33`.

Slice 7.4's fifth task, and the two facts the list of 7.4c does not carry: what the findings being
read are worth a month (`INS-R29`) and when the data behind each of them was last written
(`INS-R30`).


**The estimates are arranged; nothing about the read is.** No arrangement of one household's charges
makes three findings with the estimates a scenario names, and the subject here is the sum rather
than the rules — so the findings go in through the real store, as 7.4c's do. What is *not* arranged
is the answer: the rows, the states, the sum and the sync are read through the application's own
reads, the dismissal is made by `DismissTheInsight`, and the instant the answer names is one written
through the sync area's own migration (`tests/support/insights.py`'s `add_connection` says why that
row is a row of its own).


**The two halves of one answer are proven together.** `INS-R29` and `INS-R30` are two facts of the
same reading, and the folder draws them in the same strip and on the same cards — so the arrangement
is made once and read for both, rather than two households that differ by nothing.

"""

from __future__ import annotations

import asyncio
from datetime import timedelta

import pytest

from spendle.insights.application.states import DismissTheInsight, ReadOneInsight
from spendle.insights.application.the_list import ReadTheList
from spendle.insights.domain.insight import Estimate, EstimatePeriod, Insight
from spendle.insights.domain.states import State
from spendle.insights.domain.the_list import InsightFilters
from spendle.shared.domain.money import Money
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.insights import (
    NOW,
    TheHousehold,
    a_finding,
    a_household_with_fees,
    add_connection,
    committed,
    our_database,
    store_findings,
    the_viewer,
)

#: `INS-S33`: the last successful sync, five hours before the reference time.
FIVE_HOURS = timedelta(hours=5)
LAST_SYNC = NOW - FIVE_HOURS
#: `INS-S32`: the three monthly estimates the scenario sums, in the order it names them.
THE_MONTHLY_ESTIMATES = (300, 1599, 9000)
THE_TOTAL_OF_THE_THREE = 10899
#: `INS-S32`: what the three come to, as `SPD-R08` writes an amount and `SPD-R23` labels it.
THE_TOTAL_IN_WORDS = "$108.99 a month, an estimate"
#: The fourth finding's monthly estimate: it is dismissed, so it is in the whole list's total only.
A_MONTHLY_ESTIMATE_THAT_IS_HIDDEN = 2500
THE_TOTAL_OF_EVERYTHING_MONTHLY = THE_TOTAL_OF_THE_THREE + A_MONTHLY_ESTIMATE_THAT_IS_HIDDEN
#: `INS-R18`, `INS-R29`: a one-off, which is not a rate a month and so is in no total at all.
A_ONE_PAYMENT_ESTIMATE = 6450
#: How many findings the arrangement leaves open: the scenario's three, and the one-off.
FOUR_OPEN_FINDINGS = 4


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


async def a_household_of_estimates(
    database: TestDatabase,
) -> tuple[TheHousehold, list[Insight]]:
    """One household holding the scenario's three monthly estimates, and two findings besides.

    The fourth carries a monthly estimate too and is dismissed in the test below, so the state a
    reader is looking at is what decides whether its 2500 is in the total (`INS-R29`). The fifth
    carries `INS-R18`'s one-off, which no total sums — and it is left `OPEN`, so a total that
    wrongly included it would be 19849 rather than 10899. The connection is the household's own, so
    the instant every finding names is one a real row holds (`SYN-R07`, `INS-R30`).
    """
    household = await a_household_with_fees(database)
    async with committed(database) as connection:
        await add_connection(
            connection,
            household.household_id,
            household.member_id,
            last_successful_sync_at=LAST_SYNC,
        )
    findings = [
        a_finding(
            household.household_id,
            reference=f"a month of {minor}",
            raised_at=NOW + timedelta(minutes=number),
            estimate=Estimate(amount=Money.from_minor(minor)),
        )
        for number, minor in enumerate(THE_MONTHLY_ESTIMATES)
    ]
    findings.append(
        a_finding(
            household.household_id,
            reference="a month that will be dismissed",
            raised_at=NOW + timedelta(minutes=FOUR_OPEN_FINDINGS),
            estimate=Estimate(amount=Money.from_minor(A_MONTHLY_ESTIMATE_THAT_IS_HIDDEN)),
        )
    )
    findings.append(
        a_finding(
            household.household_id,
            reference="the second payment",
            raised_at=NOW + timedelta(minutes=FOUR_OPEN_FINDINGS + 1),
            estimate=Estimate(
                amount=Money.from_minor(A_ONE_PAYMENT_ESTIMATE),
                period=EstimatePeriod.ONE_PAYMENT,
            ),
        )
    )
    await store_findings(database, household.household_id, findings)
    return household, findings


@pytest.mark.anyio
async def test_INS_S32_the_total_is_the_monthly_estimates_of_the_state_being_read(
    database: TestDatabase,
) -> None:
    """`INS-S32`, `INS-R29`: 10899 over the open findings, with the period named beside it.

    Two readings of one list, because `INS-R29`'s total is "the insights in the state the viewer is
    looking at": the whole list holds the dismissed finding's 2500 and the `OPEN` reading does not,
    and the one-off is in neither — so the two numbers together hold every clause of the
    requirement. The dismissal is the real act, so what is hidden is hidden the way a member hides
    it.
    """
    household, findings = await a_household_of_estimates(database)
    viewer = the_viewer(household, household.member_id)

    async with our_database(database) as (mine, clock):
        await DismissTheInsight(database=mine, clock=clock)(
            viewer=viewer, insight_id=findings[3].id
        )
        whole = await ReadTheList(database=mine, clock=clock)(
            viewer=viewer, limit=FOUR_OPEN_FINDINGS, offset=0
        )
        opened = await ReadTheList(database=mine, clock=clock)(
            viewer=viewer,
            limit=FOUR_OPEN_FINDINGS,
            offset=0,
            filters=InsightFilters(state=State.OPEN),
        )

    assert opened.savings.amount == Money.from_minor(THE_TOTAL_OF_THE_THREE)
    assert opened.savings.period is EstimatePeriod.MONTH
    assert opened.savings.in_words == THE_TOTAL_IN_WORDS
    assert whole.savings.amount == Money.from_minor(THE_TOTAL_OF_EVERYTHING_MONTHLY)
    assert len(opened.page.items) == FOUR_OPEN_FINDINGS, "a finding is missing from the open page"


@pytest.mark.anyio
async def test_INS_S33_an_insight_names_the_last_successful_sync(database: TestDatabase) -> None:
    """`INS-S33`, `INS-R30`: the sync the data behind the finding came from, and nothing invented.

    Both reads answer with it — the one finding 7.4a reads, and the rows of 7.4c's list — because
    `INS-R30` is a fact about every insight rather than about the list. Every row names the one
    instant the household's connection holds, and the list holds the dismissed finding too, so a
    hidden row names it as well.
    """
    household, findings = await a_household_of_estimates(database)
    viewer = the_viewer(household, household.member_id)

    async with our_database(database) as (mine, clock):
        one = await ReadOneInsight(database=mine, clock=clock)(
            viewer=viewer, insight_id=findings[0].id
        )
        the_list = await ReadTheList(database=mine, clock=clock)(
            viewer=viewer, limit=len(findings), offset=0
        )

    assert one.synced.last_successful_sync_at == LAST_SYNC
    named = [row.synced.last_successful_sync_at for row in the_list.page.items]
    assert named == [LAST_SYNC] * len(findings)


@pytest.mark.anyio
async def test_INS_R30_a_household_that_has_never_synced_names_no_sync(
    database: TestDatabase,
) -> None:
    """`INS-R30`, `SYN-R07`: naming nothing is the answer while nothing has ever succeeded.

    `INS-R30` has every insight name "the last successful sync", and a household with no connection
    has none: the answer says so rather than naming an instant that happens to be old, which is
    `FCT-R25`'s reading and `spendle.shared.domain.syncing`'s own.
    """
    household = await a_household_with_fees(database)
    finding = a_finding(household.household_id, reference="the only finding")
    await store_findings(database, household.household_id, [finding])
    viewer = the_viewer(household, household.member_id)

    async with our_database(database) as (mine, clock):
        one = await ReadOneInsight(database=mine, clock=clock)(viewer=viewer, insight_id=finding.id)

    assert one.synced.last_successful_sync_at is None
