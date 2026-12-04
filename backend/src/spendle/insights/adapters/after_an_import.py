"""This area's side of the accounts area's port: `INS-R09`.

`spendle.accounts.application.ports.TheInsightsRun` is the accounts area's demand — after an import
the engine runs — and the run is this area's, so this is where the two are joined. It is the
arrangement `spendle.insights.adapters.after_a_sync` has for the sync area, and the one
`spendle.sync.adapters.insights` has the other way round: a small adapter in the area that owns what
answers, so neither area reaches into the other's layers (`PLAN.md` section 3).


Two imports ask it rather than one, because the accounts area has two archive routes reading two
formats (`ACC-R45`, `ACC-R49`) and both are an import the requirement names. It adds nothing to the
run it stands in front of and answers nothing with: the run's own answer is `RunOutcome | None`,
which the accounts area may not name, and the import's answer is its `ImportedFile`.
"""

from __future__ import annotations

from spendle.insights.application.run import RunTheInsights


class TheInsightsRunAfterAnImport:
    """`INS-R09`: the household's findings, recomputed from the rows an import just stored."""

    def __init__(self, *, insights: RunTheInsights) -> None:
        self._insights = insights

    async def __call__(self) -> None:
        """`INS-R09`: one run, which the import asks for and reads nothing of."""
        await self._insights()
