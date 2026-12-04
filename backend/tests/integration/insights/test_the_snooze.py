"""A snooze and its window: hidden from one member, and back on its own (7.4b).

Slice 7.4's second task. `INS-R24` makes a snooze a member's own window — at most ninety days — and
`INS-S27` has both halves of what it means: the member who set it does not see the finding while the
window stands, and sees it again once the window has passed **even though nothing about the finding
changed**. That second half is why the expiry is a reading rather than a job: no run, no write and
no row moves when the window ends, because `the_state_a_member_sees` compares the window with the
instant the member is reading at.

**Nothing is written to make the window pass.** The same database is read through a clock that has
moved — `tests/support/insights.py`'s `our_database` takes the instant for exactly this — so a
snooze that has expired is the same rows as one that has not, and the only difference is what the
member sees.

**The limit is the domain's.** Ninety days is `INS-R24`'s own number, so it lives beside the rule
that uses it and the table's check takes its seconds from there; what this file proves is that the
rule refuses a window outside it, and that the longest window it allows is the one it stores.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta

import pytest
import sqlalchemy as sa

from spendle.insights.adapters import tables
from spendle.insights.application.states import (
    INSIGHT_SNOOZED_KIND,
    ReadOneInsight,
    SnoozeTheInsight,
)
from spendle.insights.domain.errors import InvalidSnoozeWindow
from spendle.insights.domain.states import THE_MOST_DAYS_OF_A_SNOOZE, State
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.insights import (
    NOW,
    TheHousehold,
    a_finding_to_act_on,
    add_member,
    committed,
    our_database,
    stored_rows,
    the_acts_of_kind,
)

#: `INS-S27`: the window the scenario's own member asks for, which is thirty days.
THIRTY_DAYS = 30
#: `INS-S27`: the day after the snooze was set, when the scenario reads the list.
THE_NEXT_DAY = NOW + timedelta(days=1)
#: `INS-S27`: the day the window has passed, when the scenario reads the list again.
AFTER_THIRTY_ONE_DAYS = NOW + timedelta(days=31)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


def a_member_of(household: TheHousehold, member_id: str, role: Role = Role.OWNER) -> Viewer:
    """`IDN-R13`, `INS-R25`: who is asking, as a request scopes them."""
    return Viewer(
        household_id=household.household_id,
        member_id=member_id,
        role=role,
        time_zone="America/New_York",
    )


async def the_state_rows(database: TestDatabase) -> list[dict[str, object]]:
    """`INS-R22`: this area's `insight_states` rows, as the database holds them."""
    async with database.connect() as connection:
        found = await connection.execute(sa.select(tables.insight_states))
        return [dict(row) for row in found.mappings()]


@pytest.mark.anyio
async def test_INS_S27_a_snooze_for_thirty_days_is_stored_with_its_window(
    database: TestDatabase,
) -> None:
    """`INS-S27`, `INS-R22`, `INS-R24`: the act, with the window it was set for.

    The window is the instant the member set it plus the days they asked for, and it is the one
    fact a snooze has that a dismissal does not — the table refuses a snooze without it, so what is
    stored here is the member's own answer and no more.
    """
    household, finding = await a_finding_to_act_on(database)
    viewer = a_member_of(household, household.member_id)

    async with our_database(database) as (mine, clock):
        snooze = SnoozeTheInsight(database=mine, clock=clock)
        seen = await snooze(
            viewer=viewer, insight_id=finding.id, days=THIRTY_DAYS, reason="busy month"
        )

    assert seen.state is State.SNOOZED
    assert seen.snoozed_until == NOW + timedelta(days=THIRTY_DAYS)
    assert seen.reason == "busy month"

    rows = await the_state_rows(database)
    assert len(rows) == 1
    assert rows[0]["state"] == "SNOOZED"
    assert rows[0]["snoozed_until"] == NOW + timedelta(days=THIRTY_DAYS)
    assert rows[0]["set_at"] == NOW
    assert rows[0]["evidence_fingerprint"] == finding.evidence_fingerprint

    acts = await the_acts_of_kind(database, INSIGHT_SNOOZED_KIND)
    assert [act["acting_member_id"] for act in acts] == [household.member_id]
    assert acts[0]["details"]["days"] == THIRTY_DAYS


@pytest.mark.anyio
async def test_INS_S27_the_member_who_snoozed_does_not_see_it_the_next_day(
    database: TestDatabase,
) -> None:
    """`INS-S27`, `INS-R24`: hidden while the window stands, and open for everyone else.

    The next day the member who snoozed reads a finding they have said they do not want to see, and
    another member of the same household reads the same finding as open — one state row, two
    members, which is what `INS-R22`'s "for each member separately" comes to.
    """
    household, finding = await a_finding_to_act_on(database)
    other_member = await another_member(database, household)
    snoozer = a_member_of(household, household.member_id)
    other = a_member_of(household, other_member, role=Role.MEMBER)

    async with our_database(database) as (mine, clock):
        await SnoozeTheInsight(database=mine, clock=clock)(
            viewer=snoozer, insight_id=finding.id, days=THIRTY_DAYS, reason=None
        )

    async with our_database(database, now=THE_NEXT_DAY) as (mine, clock):
        read = ReadOneInsight(database=mine, clock=clock)
        theirs = await read(viewer=snoozer, insight_id=finding.id)
        others = await read(viewer=other, insight_id=finding.id)

    assert theirs.state is State.SNOOZED
    assert theirs.snoozed_until == NOW + timedelta(days=THIRTY_DAYS)
    assert others.state is State.OPEN
    assert await stored_rows(database, tables.insight_states) == 1


@pytest.mark.anyio
async def test_INS_S27_it_is_open_again_once_the_window_has_passed(
    database: TestDatabase,
) -> None:
    """`INS-S27`, `INS-R24`: the return, with no run and no evidence changing at all.

    Thirty-one days after the snooze the member reads an open finding, and the rest of the
    household's data is untouched: one insight, the same fingerprint of evidence, one state row
    and the same window written on it. Nothing expired the snooze; the member's read is after it.
    """
    household, finding = await a_finding_to_act_on(database)
    viewer = a_member_of(household, household.member_id)

    async with our_database(database) as (mine, clock):
        await SnoozeTheInsight(database=mine, clock=clock)(
            viewer=viewer, insight_id=finding.id, days=THIRTY_DAYS, reason="busy month"
        )

    async with our_database(database, now=AFTER_THIRTY_ONE_DAYS) as (mine, clock):
        again = await ReadOneInsight(database=mine, clock=clock)(
            viewer=viewer, insight_id=finding.id
        )

    assert again.state is State.OPEN
    assert again.insight.evidence_fingerprint == finding.evidence_fingerprint
    assert await stored_rows(database, tables.insights) == 1
    assert await stored_rows(database, tables.insight_states) == 1
    assert await stored_rows(database, tables.insight_evidence) == len(finding.evidence)


@pytest.mark.anyio
async def test_INS_R24_a_window_longer_than_ninety_days_is_refused(
    database: TestDatabase,
) -> None:
    """`INS-R24`: the longest window is the rule's, and a longer one cannot mean anything.

    Ninety days is the limit, so ninety-one is refused where the act is made rather than at the
    row, and a refusal leaves nothing behind it: no state row, and no record in the trail of an act
    that did not happen.
    """
    household, finding = await a_finding_to_act_on(database)
    viewer = a_member_of(household, household.member_id)

    async with our_database(database) as (mine, clock):
        snooze = SnoozeTheInsight(database=mine, clock=clock)
        with pytest.raises(InvalidSnoozeWindow):
            await snooze(
                viewer=viewer,
                insight_id=finding.id,
                days=THE_MOST_DAYS_OF_A_SNOOZE + 1,
                reason=None,
            )

    assert await stored_rows(database, tables.insight_states) == 0
    assert await the_acts_of_kind(database, INSIGHT_SNOOZED_KIND) == []


@pytest.mark.anyio
async def test_INS_R24_ninety_days_is_the_longest_window_that_is_kept(
    database: TestDatabase,
) -> None:
    """`INS-R24`: the boundary is allowed, and it is the table's limit as well as the rule's.

    The window's own checks in `0015` refuse more than ninety days, so an act the domain allowed
    and the table refused would be a failure written into the database rather than a refusal a
    member reads — which is why the two numbers are one number, and this test is what says so.
    """
    household, finding = await a_finding_to_act_on(database)
    viewer = a_member_of(household, household.member_id)

    async with our_database(database) as (mine, clock):
        seen = await SnoozeTheInsight(database=mine, clock=clock)(
            viewer=viewer,
            insight_id=finding.id,
            days=THE_MOST_DAYS_OF_A_SNOOZE,
            reason=None,
        )

    assert seen.state is State.SNOOZED
    assert seen.snoozed_until == NOW + timedelta(days=THE_MOST_DAYS_OF_A_SNOOZE)
    assert await stored_rows(database, tables.insight_states) == 1


async def another_member(database: TestDatabase, household: TheHousehold) -> str:
    """A second member of the same household, whose view of one finding is their own."""
    async with committed(database) as connection:
        return await add_member(connection, household.household_id, role="MEMBER", name="Alex")
