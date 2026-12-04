"""The run's stored finding: a rule that finds something, and what the store keeps (`INS-S07`).

Slice 7.3's nineteenth task, and the other half of `test_the_run.py`. That file proved the chain is
reachable and that a run over a household with nothing to find writes nothing; this one gives the
household rows a rule looks at and watches what appears: the fees category charged what the drawn
reading shows (`INS-S20`, `INS-S23`), the insight stored under the key its own rule built, and a
second run raising no new row (`INS-S07`).

**The rows come from `tests/support/insights.py`.** That module was lifted out of this file when
7.4's first sub-slice needed the same household, so the four databases, the real accounts crossing
and the charges of the drawn reading are one arrangement rather than one per subject, and what is
left here is this subject's own assertions.
"""

from __future__ import annotations

import asyncio

import pytest

from spendle.insights.adapters import tables
from spendle.insights.domain.insight import Confidence, Severity, the_dedup_key
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.insights import (
    IN_THE_WINDOW,
    a_household_with_fees,
    stored_rows,
    the_charges,
    the_finding,
    the_run,
)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@pytest.mark.anyio
async def test_INS_S23_a_finding_a_rule_makes_is_stored_under_its_own_key(
    database: TestDatabase,
) -> None:
    """`INS-R20`, `INS-S23`, `INS-R02`: the drawn quarter of fees, and the row it becomes.

    The window holds three charges of one amount over three months, which is the drawn reading's
    `HIGH` beside its `$30.00` a month under the requirement's bar, so the severity is `INFO`; and
    the key the finding is stored under is built from the category's own id rather than its name,
    so renaming the category keeps the rule working (`INS-R20`).
    """
    household = await a_household_with_fees(database)
    await the_charges(database, household)

    async with the_run(database) as run:
        outcome = await run()

    assert outcome is not None
    finding = the_finding(outcome)
    assert len(finding.evidence) == IN_THE_WINDOW
    assert finding.dedup_key == the_dedup_key(rule=finding.rule, identifies=[household.fees_id])
    assert finding.severity is Severity.INFO
    assert finding.confidence is Confidence.HIGH
    assert await stored_rows(database, tables.insights) == 1
    assert await stored_rows(database, tables.insight_evidence) == IN_THE_WINDOW


@pytest.mark.anyio
async def test_INS_S07_a_second_run_raises_no_second_row(database: TestDatabase) -> None:
    """`INS-S07`, `INS-R12`: a run does not record again what the store already holds.

    The second run reads what the first one wrote back out of the store (`INS-R11`), and a row a
    run has already raised is not raised a second time -- so one household run twice still holds
    one insight, and the two runs answer with one finding rather than with two.
    """
    household = await a_household_with_fees(database)
    await the_charges(database, household)

    async with the_run(database) as run:
        first = await run()
        second = await run()

    assert first is not None
    assert second is not None
    assert [one.dedup_key for one in first.insights] == [one.dedup_key for one in second.insights]
    assert await stored_rows(database, tables.insights) == 1
    assert await stored_rows(database, tables.insight_evidence) == IN_THE_WINDOW


@pytest.mark.anyio
async def test_INS_R21_a_row_left_out_of_reports_is_no_finding_at_all(
    database: TestDatabase,
) -> None:
    """`INS-R21`, `ACC-R23`, `INS-R20`: the exclusion is made before a row reaches a rule.

    Four charges are arranged and every one of them is marked "leave out of reports", which is the
    state a member's own flag leaves. The fees category is still there and still named, so what
    makes this run silent is the read rather than the rule: the same charges unflagged are the
    finding the first two tests prove.
    """
    household = await a_household_with_fees(database)
    await the_charges(database, household, out_of_reports=True)

    async with the_run(database) as run:
        outcome = await run()

    assert outcome is not None
    assert outcome.insights == ()
    assert await stored_rows(database, tables.insights) == 0
    assert await stored_rows(database, tables.insight_evidence) == 0
