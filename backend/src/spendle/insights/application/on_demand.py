"""The recomputation a member may ask for: `INS-R09`'s fourth moment, and the only act of the four.

`INS-R09` has the engine recomputable on demand, and neither a scenario, a screen nor a requirement
names a role for the ask — so it is a write, and a write no requirement opens is a writer's
(`SPD-R10`, `IDN-R50`). The role check belongs in the application layer, where every other area
makes it and where `spendle.insights.application.states` records the same division for the two acts
`INS-R25` *does* open to a `VIEWER`; a route that asked instead would be the second place a role is
decided.


Nothing is handed to the run and nothing comes back from it. A run resolves the household itself
(`TheHouseholdOfTheRun`, `IDN-R04`), and a run's own answers — its reports and its failures — are
served nowhere yet, so this act's answer is the fact that it happened: `204`, which is what this
application answers an act with when it has nothing to hand back.
"""

from __future__ import annotations

from spendle.insights.application.run import RunTheInsights
from spendle.shared.domain.viewer import Viewer


class RunTheInsightsOnDemand:
    """`INS-R09`: one run of the engine, asked for by a member who may write."""

    def __init__(self, *, insights: RunTheInsights) -> None:
        self._insights = insights

    async def __call__(self, *, viewer: Viewer) -> None:
        """`SPD-R10`, `IDN-R50`: a writer's ask, and then the run the ask is for.

        The refusal comes first, which is what a refusal is for: a `VIEWER` who asked is answered
        `403` and the household holds the findings it already had (`INS-R14` — an ask runs the
        engine, so an ask that was refused changed nothing).
        """
        viewer.require_can_write()
        await self._insights()
