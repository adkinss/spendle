"""What a response tells a client about a finding: `INS-R26` to `INS-R31`.

The conventions are the parent spec's, and the same ones `spendle.forecast.api.facts` follows: money
crosses the wire in minor units (`SPD-R01`, `SPD-R07`), every instant is written in the zone it was
stored in (`SPD-R05`), and nothing is formatted for a screen — the symbol, the separators and the
explicit sign are the screen's (`SPD-R08`). The one sentence that does cross is the finding's own
explanation, because the engine made it from the finding's own figures (`INS-R03`).


Three shapes are worth saying out loud.


**The severity crosses as its words as well as its name** (`INS-R31`, `SPD-R34`). `severity` is the
word the requirement itself uses and `severity_text` is what a card prints, taken from the severity
rather than written again by a screen — so "not shown by color alone" is a fact about the answer.
The glyph and the card's edge beside it are the approved sheet's own.


**Each row names the data behind it** (`INS-R30`). The freshness travels on every row rather than on
a list's answer, because the requirement is about *the insight* and the read of one finding answers
with the same record: a row is the finding, the member's state of it, and the last successful sync.


**A count of nought crosses as a nought.** Every state a row can hold appears in `hidden`
(`INS-R26`), because an answer that left a reason out would leave a client guessing whether nothing
was dismissed or nothing was counted (`SPD-R25`).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from spendle.insights.domain.insight import Estimate, Evidence, Insight
from spendle.insights.domain.states import SeenInsight
from spendle.insights.domain.the_list import TheList


class EvidenceFacts(BaseModel):
    """`INS-R02`: one row a finding rests on, resolvable to the thing it names."""

    kind: str
    reference: str
    label: str
    amount_minor: int
    on: str | None


class EstimateFacts(BaseModel):
    """`INS-R04`, `INS-R29`: what a finding is worth, labelled with the period it is for.

    `in_words` is the whole label — the amount, the period, and the word "estimate" — because
    `SPD-R23` forbids presenting one as money a member has already saved, and a screen that
    assembled its own sentence would be the second place that could get it wrong.
    """

    amount_minor: int
    period: str
    in_words: str


class InsightFacts(BaseModel):
    """`INS-R01`, `INS-R03`, `INS-R31`: the finding itself, as a row and a single read carry it."""

    id: str
    rule: str
    severity: str
    severity_text: str
    confidence: str
    confidence_measure: str
    explanation: str
    evidence: list[EvidenceFacts]
    estimate: EstimateFacts | None
    raised_at: str


class SeenInsightFacts(BaseModel):
    """`INS-R22`, `INS-R30`: one finding as this member sees it — its state, and the data behind it.

    The reason and the two instants are nothing for a member who has not acted or whose answer no
    longer stands (`INS-R23`, `INS-R24`), which is the same absence the state `OPEN` means: nothing
    is drawn as a nought that could be read as a time.
    """

    insight: InsightFacts
    state: str
    reason: str | None
    set_at: str | None
    snoozed_until: str | None
    last_successful_sync_at: str | None


class HiddenCountFacts(BaseModel):
    """`INS-R26`: how many findings are hidden under one state, and that state is why."""

    state: str
    count: int


class RuleCountFacts(BaseModel):
    """`INS-R28`: one rule's own line — what it raised for this member, and what it withheld."""

    rule: str
    raised: int
    withheld: int


class TheListFacts(BaseModel):
    """`INS-R26` to `INS-R31`: one page of the findings a member may read, and what they come to.

    The window and the total it was taken from travel beside the rows, so a client pages without
    counting what it holds (`INS-R27`); `open_total` and `hidden` are over the member's whole list
    (`INS-R26`), and `savings` follows the state the member is looking at and not the page
    (`INS-R29`).
    """

    insights: list[SeenInsightFacts]
    limit: int
    offset: int
    total: int
    has_more: bool
    open_total: int
    hidden: list[HiddenCountFacts]
    savings: EstimateFacts
    per_rule: list[RuleCountFacts]
    #: `INS-R30`: the sync the whole list rests on, named once rather than on every card.
    last_successful_sync_at: str | None


def _an_instant(one: datetime | None) -> str | None:
    """`SPD-R05`: an instant as a client reads it, or nothing where there is no instant."""
    return None if one is None else one.isoformat()


def evidence_facts(one: Evidence) -> EvidenceFacts:
    """`INS-R02`: one row of a finding's evidence, with the day it sits on where it has one."""
    return EvidenceFacts(
        kind=one.kind.value,
        reference=one.reference,
        label=one.label,
        amount_minor=one.amount.minor_units,
        on=None if one.on is None else one.on.isoformat(),
    )


def estimate_facts(one: Estimate) -> EstimateFacts:
    """`INS-R04`, `SPD-R23`: the amount, the period it is for, and the words a screen shows."""
    return EstimateFacts(
        amount_minor=one.amount.minor_units, period=one.period.value, in_words=one.in_words
    )


def insight_facts(one: Insight) -> InsightFacts:
    """`INS-R01`, `INS-R31`: the finding itself, with its severity named in words."""
    return InsightFacts(
        id=one.id,
        rule=one.rule.value,
        severity=one.severity.value,
        severity_text=one.severity.in_words,
        confidence=one.confidence.value,
        confidence_measure=one.confidence_measure,
        explanation=one.explanation,
        evidence=[evidence_facts(row) for row in one.evidence],
        estimate=None if one.estimate is None else estimate_facts(one.estimate),
        raised_at=one.raised_at.isoformat(),
    )


def seen_finding_facts(one: SeenInsight) -> SeenInsightFacts:
    """`INS-R22`, `INS-R30`: one finding as a member sees it.

    The list's rows and the read of one finding answer with the same record, so they are told to a
    client in the same shape: a screen that draws a card from a list and the same card from its own
    page reads one answer either way (`SPD-R36`).
    """
    return SeenInsightFacts(
        insight=insight_facts(one.insight),
        state=one.state.value,
        reason=one.reason,
        set_at=_an_instant(one.set_at),
        snoozed_until=_an_instant(one.snoozed_until),
        last_successful_sync_at=_an_instant(one.synced.last_successful_sync_at),
    )


def the_list_facts(held: TheList) -> TheListFacts:
    """`INS-R26` to `INS-R31`: one read of the list, as a client is told about it."""
    return TheListFacts(
        insights=[seen_finding_facts(one) for one in held.page.items],
        limit=held.page.limit,
        offset=held.page.offset,
        total=held.page.total,
        has_more=held.page.has_more,
        open_total=held.totals.open,
        hidden=[
            HiddenCountFacts(state=one.state.value, count=one.count) for one in held.totals.hidden
        ],
        savings=estimate_facts(held.savings),
        per_rule=[
            RuleCountFacts(rule=one.rule.value, raised=one.raised, withheld=one.withheld)
            for one in held.per_rule
        ],
        last_successful_sync_at=_an_instant(held.last_successful_sync_at),
    )
