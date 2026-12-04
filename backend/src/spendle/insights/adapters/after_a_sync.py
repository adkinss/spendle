"""This area's side of the sync's port: `INS-R09`.

`spendle.sync.application.ports.TheInsightsRun` is the sync area's demand — after a successful sync
the engine runs — and the run is this area's, so this is where the two are joined. It is the same
shape as `spendle.sync.adapters.insights`, which joins the two areas the other way round: a small
adapter in the area that owns what answers, so neither area reaches into the other's layers
(`PLAN.md` section 3, and `tests/unit/test_layering.py` fails the build over it).


It adds nothing to the run it stands in front of and answers nothing: `RunTheInsights` answers its
own area's `RunOutcome | None`, which the sync area may not name, and the sync's own answer is its
`SyncRun` rather than anything a run found. Which moment is whose is the sync act's business — it
asks this once its rows are committed, and only for a run that succeeded.
"""

from __future__ import annotations

from spendle.insights.application.run import RunTheInsights


class TheInsightsRunAfterASync:
    """`INS-R09`: the findings, recomputed from the rows a successful sync just stored."""

    def __init__(self, *, insights: RunTheInsights) -> None:
        self._insights = insights

    async def __call__(self) -> None:
        """`INS-R09`: one run, which the sync act asks for and reads nothing of."""
        await self._insights()
