"""The insights area's own rows: what a run reads as `known`, and what it writes back.

Slice 7.2 of `PLAN.md`, continued. The engine of slice 7.1 is a function of records — it reads no
row and writes no row — so this is where a run becomes a fact about the database.
`known_of_household` is `INS-R11`'s input: every insight the household holds, the withdrawn ones
included, each with the rows it rests on. `save` is `INS-R12`'s output: the run's answer, written as
the three tables of `0015_insights.py` should now hold it.

**The three groups the engine answers with are three different writes.** A `raised` insight is a row
the household has never held, so it is an insert with its evidence. An `updated` one is *that* row
with the rule's new sentence and figures, so it is an update by id that leaves the id, the key and
the instant it was raised where they are (`INS-R11`) and replaces the rows it rests on. A
`withdrawn` one is the same row with the instant it was withdrawn written on it (`INS-R12`,
`SPD-R28`). Nothing is written for `unchanged`, which is what two runs that found the same things
leave behind. `SPD-R26` is the caller's: every statement here runs on the connection it was handed,
so a run's writes commit together or not at all.

**A row that was withdrawn and has come back is one write.** `INS-R23` makes a finding whose
evidence has changed a new finding to a member who dismissed it, and the engine answers with such a
row in `updated`: the update sets `withdrawn_at` back to nothing as well, so the row is open again
rather than withdrawn with fresh figures in it.

**Evidence has no position column, so the read settles its order.** A row of `insight_evidence` is
identified by the insight it belongs to, its kind and its reference (`INS-R02`), and the schema
gives it no order of its own; the read therefore answers with them by kind and then by reference,
which is one order for one set of rows (`INS-R08`). The fingerprint the run compares does not depend
on the order a rule handed them over in (`INS-R11`).

**The ids a write mints come from the clock**, as every id does (`SPD-R05`): an evidence row is not
named by the domain, so this adapter mints its id from the `Clock` it was built with, exactly as
`spendle.categories.adapters.starting` mints the ids of the categories setup writes.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.insights.adapters import tables
from spendle.insights.domain.engine import RunOutcome
from spendle.insights.domain.insight import (
    Confidence,
    Estimate,
    EstimatePeriod,
    Evidence,
    EvidenceKind,
    Insight,
    RuleName,
    Severity,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.money import Money


class SqlInsights:
    """`INS-R01`, `INS-R11`, `INS-R12`: the household's insights, as the three tables hold them."""

    def __init__(self, connection: AsyncConnection, *, clock: Clock) -> None:
        self._connection = connection
        self._clock = clock

    async def known_of_household(self, household_id: str) -> list[Insight]:
        """`INS-R11`, `INS-R12`: every insight the household holds, each with its evidence.

        The withdrawn ones come back with the others and carry the instant they were withdrawn, so
        the engine can tell a finding that is simply not found this run from one already recorded as
        gone. Oldest first, by the instant it was raised and then by id, so two reads of one
        household answer in one order (`INS-R08`).
        """
        found = await self._connection.execute(
            sa.select(tables.insights)
            .where(tables.insights.c.household_id == household_id)
            .order_by(tables.insights.c.raised_at, tables.insights.c.id)
        )
        evidence = await self._evidence_of_household(household_id)
        return [_insight(row, evidence.get(str(row["id"]), ())) for row in found.mappings()]

    async def save(self, outcome: RunOutcome) -> None:
        """`INS-R11`, `INS-R12`: one run's answer, as the three tables should now hold it.

        The engine has already decided which row each finding is (`INS-R07`, `SPD-R19`), so nothing
        here compares keys: a raised insight is written, an updated one is written over, and a
        withdrawn one has its withdrawal put on it. Whether a finding is new to *this* household is
        the schema's own answer — its unique key refuses a second row under a key the household
        already holds — so a store that disagreed with the engine would be refused rather than
        quietly storing a duplicate.
        """
        for insight in outcome.raised:
            await self._add(insight)
        for insight in outcome.updated:
            await self._write_over(insight)
        for insight in outcome.withdrawn:
            await self._record_the_withdrawal(insight)

    async def _evidence_of_household(self, household_id: str) -> dict[str, tuple[Evidence, ...]]:
        """`INS-R02`: the rows every insight of one household rests on, grouped by its insight.

        One read for the whole household rather than one per insight, because `INS-R11` compares
        every finding with the rows behind it: they all arrive together, and a run costs the same
        number of reads whether the household holds two insights or two hundred.
        """
        found = await self._connection.execute(
            sa.select(tables.insight_evidence)
            .join(tables.insights, tables.insights.c.id == tables.insight_evidence.c.insight_id)
            .where(tables.insights.c.household_id == household_id)
            .order_by(tables.insight_evidence.c.kind, tables.insight_evidence.c.reference)
        )
        grouped: dict[str, list[Evidence]] = {}
        for row in found.mappings():
            grouped.setdefault(str(row["insight_id"]), []).append(_evidence(row))
        return {insight_id: tuple(rows) for insight_id, rows in grouped.items()}

    async def _add(self, insight: Insight) -> None:
        """`INS-R01`, `INS-R02`: a finding the household has never held, with its own evidence."""
        await self._connection.execute(sa.insert(tables.insights).values(**_the_columns(insight)))
        await self._add_the_evidence(insight)

    async def _add_the_evidence(self, insight: Insight) -> None:
        """`INS-R02`: one row per thing the finding rests on, resolvable and readable."""
        rows = [
            {
                "id": new_id(self._clock),
                "insight_id": insight.id,
                "kind": one.kind.value,
                "reference": one.reference,
                "label": one.label,
                "amount_minor": one.amount.minor_units,
                "on_date": one.on,
            }
            for one in insight.evidence
        ]
        if rows:
            await self._connection.execute(sa.insert(tables.insight_evidence).values(rows))

    async def _write_over(self, insight: Insight) -> None:
        """`INS-R11`: the same row with the rule's new sentence, figures and evidence.

        Its id, its deduplication key and the instant it was raised are the row's identity and are
        not in the update, which is what "keeps its identity" comes to at the table. `withdrawn_at`
        goes back to nothing with it: a finding found again is one a member reads again (`INS-R23`).
        """
        await self._connection.execute(
            sa.update(tables.insights)
            .where(tables.insights.c.id == insight.id)
            .values(**_the_facts_that_move(insight))
        )
        await self._connection.execute(
            sa.delete(tables.insight_evidence).where(
                tables.insight_evidence.c.insight_id == insight.id
            )
        )
        await self._add_the_evidence(insight)

    async def _record_the_withdrawal(self, insight: Insight) -> None:
        """`INS-R12` with `SPD-R28`: the instant, written on the row that stays where it is."""
        await self._connection.execute(
            sa.update(tables.insights)
            .where(tables.insights.c.id == insight.id)
            .values(withdrawn_at=insight.withdrawn_at)
        )


def _the_columns(insight: Insight) -> dict[str, Any]:
    """Every column `INS-R01` names, from the record the engine answered with."""
    return {
        "id": insight.id,
        "household_id": insight.household_id,
        "rule": insight.rule.value,
        "severity": insight.severity.value,
        "confidence": insight.confidence.value,
        "confidence_measure": insight.confidence_measure,
        "explanation": insight.explanation,
        "estimate_minor": None if insight.estimate is None else insight.estimate.amount.minor_units,
        "estimate_period": None if insight.estimate is None else insight.estimate.period.value,
        "dedup_key": insight.dedup_key,
        "evidence_fingerprint": insight.evidence_fingerprint,
        "raised_at": insight.raised_at,
        "updated_at": insight.updated_at,
        "withdrawn_at": insight.withdrawn_at,
    }


def _the_facts_that_move(insight: Insight) -> dict[str, Any]:
    """What `INS-R11` replaces about a row it already holds, and nothing that is its identity.

    The same facts `_the_updated_insight` of the engine replaces, so a store and an engine that
    disagreed about what an update is would be a failure of the round trip rather than a silent
    difference in the columns.
    """
    moved = _the_columns(insight)
    return {
        name: moved[name]
        for name in (
            "severity",
            "confidence",
            "confidence_measure",
            "explanation",
            "estimate_minor",
            "estimate_period",
            "evidence_fingerprint",
            "updated_at",
            "withdrawn_at",
        )
    }


def _insight(row: RowMapping, evidence: Sequence[Evidence]) -> Insight:
    """One insight as the domain holds it, from the row the database keeps (`INS-R01`)."""
    minor = row["estimate_minor"]
    return Insight(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        rule=RuleName(str(row["rule"])),
        severity=Severity(str(row["severity"])),
        confidence=Confidence(str(row["confidence"])),
        confidence_measure=str(row["confidence_measure"]),
        explanation=str(row["explanation"]),
        evidence=tuple(evidence),
        estimate=(
            None
            if minor is None
            else Estimate(
                amount=Money.from_minor(int(minor)),
                period=EstimatePeriod(str(row["estimate_period"])),
            )
        ),
        dedup_key=str(row["dedup_key"]),
        evidence_fingerprint=str(row["evidence_fingerprint"]),
        raised_at=row["raised_at"],
        updated_at=row["updated_at"],
        withdrawn_at=row["withdrawn_at"],
    )


def _evidence(row: RowMapping) -> Evidence:
    """One row a finding rests on, from the row the database keeps (`INS-R02`)."""
    return Evidence(
        kind=EvidenceKind(str(row["kind"])),
        reference=str(row["reference"]),
        label=str(row["label"]),
        amount=Money.from_minor(int(row["amount_minor"])),
        on=None if row["on_date"] is None else row["on_date"],
    )
