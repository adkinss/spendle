"""The narration's port, satisfied by this area's own read: `LLM-R12`, `INS-R12` (slice 10.3).

The narration area declares `spendle.narration.application.ports.TheOpenInsights`, and the insights
a payload carries are this area's own rows — so this is where the two are joined, as
`spendle.insights.adapters.above_usual` joins this area's rule to the dashboard's port. A named
class rather than a bare callable, because the composition root hands over one thing with one name
(`PLAN.md` section 3).

What crosses is `spendle.shared.domain.summary`'s record and nothing else, so the narration names no
rule of this area's and this area names no payload's (`tests/unit/test_layering.py`). Three things
are decided here, and each is a reading of `LLM-R12` rather than a new rule:

- **The rule and the severity cross as their words**, which is what the body carries.
- **The figures are the amounts the insight's own sentence prints**, read by
  `spendle.insights.domain.insight.the_amounts_a_sentence_prints` — the area that rendered the
  sentence is the area that reads it back, so a narration may name every amount the sentence on the
  Insights screen names and none that it does not (`LLM-R19`).
- **The sentence itself does not cross at all.** A bill's name and two rules' subjects are
merchants,
  which `LLM-R13` forbids in the body (`D30`), so only the amounts travel.
"""

from __future__ import annotations

from spendle.insights.application.the_list import ReadTheOpenOnes
from spendle.insights.domain.insight import the_amounts_a_sentence_prints
from spendle.shared.domain.summary import InsightForASummary
from spendle.shared.domain.viewer import Viewer


class TheOpenInsightsForTheNarration:
    """`LLM-R12`, `INS-R12`: every open finding of this member's, as a payload carries one."""

    def __init__(self, *, open_ones: ReadTheOpenOnes) -> None:
        self._open_ones = open_ones

    async def open_ones(self, *, viewer: Viewer) -> tuple[InsightForASummary, ...]:
        """`INS-R22`: the rule, the severity and the figures its sentence prints, per finding."""
        return tuple(
            InsightForASummary(
                rule=one.rule.value,
                severity=one.severity.value,
                figures=the_amounts_a_sentence_prints(one.explanation),
            )
            for one in await self._open_ones(viewer=viewer)
        )
