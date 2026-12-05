"""The dashboard's port, satisfied by this area's own read: `INS-R17`, `DSH-R20`, `DSH-S11`.

The dashboard declares `spendle.dashboard.application.ports.AboveUsualReader`, and the fact behind
the mark a panel draws is this area's — `INS-R17`'s rule and the read of it that
`spendle.insights.application.above_usual` is — so this is where the two are joined, as
`spendle.accounts.adapters.insights` joins that area's rows to the port above it. A named class
rather than a bare callable, because the composition root hands over one thing with one name
(`PLAN.md` section 3).

What crosses is `spendle.shared.domain.above_usual`'s record and nothing else, so the dashboard
names no rule of this area's and this area names no panel's (`tests/unit/test_layering.py`). The
scope is the read's own rather than something narrowed here: what a member may see is decided
where `ACC-R09`'s rule lives, not in adapter code.
"""

from __future__ import annotations

from spendle.insights.application.above_usual import ReadTheCategoriesAboveTheirUsual
from spendle.shared.domain.above_usual import AboveItsUsual
from spendle.shared.domain.viewer import Viewer


class AboveUsualForTheDashboard:
    """`DSH-R20`, `DSH-S11`: this month's categories past the household's own usual, for a panel."""

    def __init__(self, *, above_usual: ReadTheCategoriesAboveTheirUsual) -> None:
        self._above_usual = above_usual

    async def __call__(self, *, viewer: Viewer) -> tuple[AboveItsUsual, ...]:
        """`INS-R17`: every category of this month past the usual, in the viewer's own scope."""
        return await self._above_usual(viewer=viewer)
