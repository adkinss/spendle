"""A member's own state: dismissing a finding, and what that member sees afterwards (7.4a).

Slice 7.4's first task. `INS-R22` makes a state one member's own — `OPEN`, `DISMISSED` or
`SNOOZED` — and the table has been there since `0015`; what this file proves is the act that sets
it and the read that answers for one member rather than for the household.

**What the four acts come to, and why each is here.** `INS-S25` has a dismissal name the member,
the instant and the reason. `INS-S26` is both halves of the finding's return: it stays dismissed
while its evidence is unchanged, and it is `OPEN` again when the evidence moves, because the finding
is then a new one (`INS-R11`) — the second half is what makes the stored fingerprint worth keeping.
`INS-S28` is `INS-R25`'s reason for existing: a `VIEWER` may act, because a state is a preference
about their own view and not a change to money data, and their act is theirs alone — so the same
finding read by another member is still open, which one dismissal row for two members is what
proves.

**Why the evidence moves by one charge.** `INS-R20`'s window is the ninety days back from the read
day, so one more charge inside it changes the finding's figures and its fingerprint while leaving it
one household's one insight (`INS-R11`). Nothing is edited or deleted to make it move: the household
is simply charged again, as it would be in life.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date

import pytest
import sqlalchemy as sa

from spendle.categories.adapters.defaults import SqlSetupCategories
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.insights.adapters import tables
from spendle.insights.adapters.database import create_database as insights_database
from spendle.insights.application.states import (
    INSIGHT_DISMISSED_KIND,
    DismissTheInsight,
    ReadOneInsight,
)
from spendle.insights.domain.errors import InsightNotFound
from spendle.insights.domain.states import State
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.insights import (
    NOW,
    TheHousehold,
    a_finding_to_act_on,
    add_fee_charge,
    add_member,
    committed,
    new_id,
    stored_rows,
    the_acts_of_kind,
    the_run,
)

#: `INS-R11`: the day the household is charged again, inside `INS-R20`'s ninety days and not on a
#: day it was already charged, so the evidence behind the finding moves by one row and no more.
THE_MOVED_DAY = date(2026, 11, 20)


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


async def add_another_member(database: TestDatabase, household: TheHousehold) -> str:
    """A second member of the same household, whose view of one finding is their own."""
    async with committed(database) as connection:
        return await add_member(connection, household.household_id, role="MEMBER", name="Alex")


async def one_more_charge(database: TestDatabase, household: TheHousehold) -> str:
    """`INS-R20`, `INS-R11`: the household charged again inside the ninety days."""
    async with committed(database) as connection:
        return await add_fee_charge(
            connection,
            household.household_id,
            household.account_id,
            on=THE_MOVED_DAY,
            category_id=household.fees_id,
        )


async def the_state_rows(database: TestDatabase) -> list[dict[str, object]]:
    """`INS-R22`: this area's `insight_states` rows, as the database holds them."""
    async with database.connect() as connection:
        found = await connection.execute(sa.select(tables.insight_states))
        return [dict(row) for row in found.mappings()]


@asynccontextmanager
async def the_acts(
    database: TestDatabase,
) -> AsyncIterator[tuple[DismissTheInsight, ReadOneInsight]]:
    """This area's own database, and the two services the acts and the read are made of.

    The trail is handed in exactly as the composition root hands it (`IDN-R51`), so an act here is
    recorded where the application records it rather than in a table only this test knows about.
    """
    mine = insights_database(
        database.url,
        trail=SqlAuditTrail,
        fees_categories=SqlSetupCategories,
        clock=FixedClock(NOW),
    )
    try:
        yield (
            DismissTheInsight(database=mine, clock=FixedClock(NOW)),
            ReadOneInsight(database=mine, clock=FixedClock(NOW)),
        )
    finally:
        await mine.dispose()


@pytest.mark.anyio
async def test_INS_S25_a_dismissal_names_the_member_the_time_and_the_reason(
    database: TestDatabase,
) -> None:
    """`INS-S25`, `INS-R22`, `IDN-R51`: the act, as the row and the trail keep it.

    The reason is the words the member gave, the instant is the one it was made at, and the
    fingerprint is the evidence they acted against — which is the fact `INS-R23` reads to bring the
    finding back, so an act that did not record it would be one the finding could never return from.
    """
    household, finding = await a_finding_to_act_on(database)
    viewer = a_member_of(household, household.member_id)

    async with the_acts(database) as (dismiss, _read):
        seen = await dismiss(viewer=viewer, insight_id=finding.id, reason="not worth chasing")

    assert seen.state is State.DISMISSED
    assert seen.reason == "not worth chasing"
    assert seen.set_at == NOW

    rows = await the_state_rows(database)
    assert len(rows) == 1
    assert rows[0]["member_id"] == household.member_id
    assert rows[0]["state"] == "DISMISSED"
    assert rows[0]["reason"] == "not worth chasing"
    assert rows[0]["set_at"] == NOW
    assert rows[0]["evidence_fingerprint"] == finding.evidence_fingerprint

    acts = await the_acts_of_kind(database, INSIGHT_DISMISSED_KIND)
    assert [act["acting_member_id"] for act in acts] == [household.member_id]


@pytest.mark.anyio
async def test_INS_S26_a_dismissal_outlasts_a_run_that_finds_the_same_evidence(
    database: TestDatabase,
) -> None:
    """`INS-S26`, `INS-R23`: a run that finds the same thing does not undo a member's act.

    The second run reads the same charges and arrives at the same finding, so its fingerprint does
    not move and the member still sees the dismissal — and no run writes a state row of its own,
    because a run is not a member and `INS-R22` has states belong to members.
    """
    household, finding = await a_finding_to_act_on(database)
    viewer = a_member_of(household, household.member_id)

    async with the_acts(database) as (dismiss, read):
        await dismiss(viewer=viewer, insight_id=finding.id, reason=None)
        async with the_run(database) as run:
            await run()
        again = await read(viewer=viewer, insight_id=finding.id)

    assert again.state is State.DISMISSED
    assert await stored_rows(database, tables.insight_states) == 1
    assert await stored_rows(database, tables.insights) == 1


@pytest.mark.anyio
async def test_INS_S26_a_finding_whose_evidence_moves_is_open_again(
    database: TestDatabase,
) -> None:
    """`INS-S26`, `INS-R11`, `INS-R23`: the finding is a new one, so the member sees it again.

    One more charge inside the ninety days changes the finding's figures and the fingerprint of its
    evidence; the stored act still carries the fingerprint it was made against, so the two no longer
    agree and the state the member sees is `OPEN`. The row is the same row throughout (`INS-R11`),
    which is why one insight and one act are what the tables hold at the end.
    """
    household, finding = await a_finding_to_act_on(database)
    viewer = a_member_of(household, household.member_id)

    async with the_acts(database) as (dismiss, read):
        await dismiss(viewer=viewer, insight_id=finding.id, reason="later")
        await one_more_charge(database, household)
        async with the_run(database) as run:
            await run()
        again = await read(viewer=viewer, insight_id=finding.id)

    assert again.state is State.OPEN
    assert again.insight.evidence_fingerprint != finding.evidence_fingerprint
    assert await stored_rows(database, tables.insights) == 1
    assert await stored_rows(database, tables.insight_states) == 1


@pytest.mark.anyio
async def test_INS_S28_a_viewers_dismissal_is_theirs_and_leaves_it_open_for_others(
    database: TestDatabase,
) -> None:
    """`INS-R25`, `INS-S28`, `INS-R22`: a `VIEWER` may act, and one member's act is only theirs.

    A `VIEWER` is refused a change to money data everywhere else (`IDN-R50`), and `INS-R25` says so
    explicitly: this act is not one of those, because it is a preference about their own view. The
    read then answers `DISMISSED` for the member who acted and `OPEN` for the other member of the
    same household, out of the one state row the table holds.
    """
    household, finding = await a_finding_to_act_on(database)
    other_member = await add_another_member(database, household)
    viewer = a_member_of(household, household.member_id, role=Role.VIEWER)
    other = a_member_of(household, other_member, role=Role.MEMBER)

    async with the_acts(database) as (dismiss, read):
        seen = await dismiss(viewer=viewer, insight_id=finding.id, reason="my own view")
        theirs = await read(viewer=viewer, insight_id=finding.id)
        others = await read(viewer=other, insight_id=finding.id)

    assert seen.state is State.DISMISSED
    assert theirs.state is State.DISMISSED
    assert others.state is State.OPEN
    assert others.reason is None
    assert await stored_rows(database, tables.insight_states) == 1


@pytest.mark.anyio
async def test_INS_S25_a_finding_that_is_not_the_households_is_refused(
    database: TestDatabase,
) -> None:
    """`INS-R22`, `IDN-R50`'s neighbour: an act is refused on what the member cannot see.

    The id is a well-formed one that no insight in this household carries, so the act is refused
    rather than stored against nothing, and the refusal leaves no state row behind it.
    """
    household, _finding = await a_finding_to_act_on(database)
    viewer = a_member_of(household, household.member_id)

    async with the_acts(database) as (dismiss, _read):
        with pytest.raises(InsightNotFound):
            await dismiss(viewer=viewer, insight_id=new_id(), reason="nothing to act on")

    assert await stored_rows(database, tables.insight_states) == 0
