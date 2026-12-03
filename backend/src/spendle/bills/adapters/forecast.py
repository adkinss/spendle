"""The bills area's side of the forecast's two date ports: `FCT-R08` and `FCT-R15`.

The forecast declares the ports (`spendle.forecast.application.ports`) and the dates are this area's
rows, so this is where the two are joined — the same arrangement as
`spendle.categories.adapters.forecast`, and for the same reason: no area reaches into another's
layers (`PLAN.md` section 3), so a crossing is a small adapter in the area that owns the reading and
a record both areas can name (`spendle.shared.domain.commitments`).

Each adds nothing to the read it stands in front of: `ReadCommittedOccurrences` and
`ReadExpectedOccurrences` are this area's own use cases over this area's own database, and the two
differ by the one condition their readings do. They are named classes and not bare callables because
the composition root hands over one thing with one name, which is what `PLAN.md` section 3 asks an
adapter to be.
"""

from __future__ import annotations

from spendle.bills.application.forecast import (
    ReadCommittedOccurrences,
    ReadExpectedOccurrences,
)
from spendle.shared.domain.commitments import CommittedOccurrence
from spendle.shared.domain.viewer import Viewer


class CommittedOccurrencesForTheForecast:
    """`FCT-R08`: the dates that count as committed money, read in the viewer's own scope."""

    def __init__(self, *, committed: ReadCommittedOccurrences) -> None:
        self._committed = committed

    async def committed_occurrences(self, *, viewer: Viewer) -> list[CommittedOccurrence]:
        """`FCT-R08`: every date the household still owes, which is what a period is summed from.

        The scope is `FCT-R14`'s and it is made once, by the use case this delegates to, where
        `ACC-R09` and `ACC-R11` are read — so two readers of one month cannot be answered over two
        different sets of accounts.
        """
        return await self._committed(viewer=viewer)


class ExpectedOccurrencesForTheForecast:
    """`FCT-R15`: the dates a bill expected in a month, whatever has become of each of them."""

    def __init__(self, *, expected: ReadExpectedOccurrences) -> None:
        self._expected = expected

    async def expected_occurrences(self, *, viewer: Viewer) -> list[CommittedOccurrence]:
        """`FCT-R15`: what each of the household's bills expected, paid or not, in this scope.

        The scope is the same `FCT-R14`'s, made the same way — so the average a projection is
        modelled from covers exactly the accounts the committed figure beside it covers, and a bill
        a member may not read is silent in both.
        """
        return await self._expected(viewer=viewer)
