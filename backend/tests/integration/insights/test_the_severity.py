"""A severity named in words on every row a member reads: `INS-R31`'s rendering half, 7.4f.

Slice 7.4's sixth task. 7.4c settled the order the three severities come in (`INS-S30`) and nothing
about how one is told from another; that half is `INS-R31` — an insight "SHALL be readable as text,
with its severity named in words and not shown by color alone" (`SPD-R34`) — and `INS-S34` asks it
of the list when it is rendered.

**What a backend can and cannot assert about a colour.** It cannot see one, so the assertion with
teeth is the one the approved folder makes possible: `docs/mocks/phase-07-insights/insights.css`
gives `ALERT` and `WARNING` the *same* `--alert` colour and tells those two apart by the pill's
glyph and the card's edge, so the two severities that share a colour must not share a word. A row
reading "Alert" for both would tell a member the same thing about two different situations, and
that is `INS-S34`'s "the rows differ", on the one channel this layer owns. That the client draws
the glyph and the dashed edge the folder draws is the frontend's half of the scenario, proven where
the screens are.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta

import pytest

from spendle.insights.application.states import ReadOneInsight
from spendle.insights.application.the_list import ReadTheList
from spendle.insights.domain.insight import Insight, Severity
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.insights import (
    NOW,
    TheHousehold,
    a_finding,
    a_household_with_fees,
    our_database,
    store_findings,
    the_viewer,
)

#: `INS-S34`: the severities the scenario gives the household one finding of each, in `INS-R27`'s
#: own order, so the page's order is a fact this test reads rather than one it wrote.
THE_SEVERITIES = (Severity.ALERT, Severity.WARNING, Severity.INFO)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


async def a_household_of_each_severity(
    database: TestDatabase,
) -> tuple[TheHousehold, list[Insight]]:
    """`INS-S34`: one finding of each severity, raised a minute apart so their order is settled."""
    household = await a_household_with_fees(database)
    findings = [
        a_finding(
            household.household_id,
            severity=severity,
            reference=f"the {severity.value} one",
            raised_at=NOW + timedelta(minutes=number),
        )
        for number, severity in enumerate(THE_SEVERITIES)
    ]
    await store_findings(database, household.household_id, findings)
    return household, findings


@pytest.mark.anyio
async def test_INS_S34_each_severity_reads_as_text_and_the_two_sharing_a_colour_do_not(
    database: TestDatabase,
) -> None:
    """`INS-S34`, `INS-R31`, `SPD-R34`: the list's rows, and one finding, each naming its severity.

    Three findings, one of each severity, read twice: as the member's own list, and one at a time.
    Each row carries the words for its severity, the three words are pairwise distinct — which is
    the difference `ALERT` and `WARNING` cannot make with the colour they share — and none of them
    is the enum's own name, because a screen printing `ALERT` would be printing a code rather than
    the word `INS-R31` asks for.
    """
    household, findings = await a_household_of_each_severity(database)
    viewer = the_viewer(household, household.member_id)

    async with our_database(database) as (mine, clock):
        the_list = await ReadTheList(database=mine, clock=clock)(
            viewer=viewer, limit=len(THE_SEVERITIES), offset=0
        )
        read = ReadOneInsight(database=mine, clock=clock)
        one_at_a_time = [await read(viewer=viewer, insight_id=one.id) for one in findings]

    rows = list(the_list.page.items)
    assert [one.insight.severity for one in rows] == list(THE_SEVERITIES)

    said = {one.insight.severity: one.severity_text for one in rows}
    assert said == {
        Severity.ALERT: "Alert",
        Severity.WARNING: "Warning",
        Severity.INFO: "Info",
    }
    assert all(words.strip() for words in said.values()), said
    assert len(set(said.values())) == len(THE_SEVERITIES), said
    assert said[Severity.ALERT] != said[Severity.WARNING], (
        "the two severities the sheet draws in one colour must not read as one word"
    )
    assert [one.severity_text for one in one_at_a_time] == ["Alert", "Warning", "Info"]
