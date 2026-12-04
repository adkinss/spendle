"""The bills area's side of the insights read: `INS-R07`, `INS-R15`, `INS-R21`.

The insights area declares the port (`spendle.insights.application.ports.BillsReader`) and the
rows are this area's, so this is where the two are joined — the same arrangement as
`spendle.bills.adapters.forecast` and `spendle.accounts.adapters.insights`, and for the same
reason: no area reaches into another's layers (`PLAN.md` section 3), so a crossing is a small
adapter in the area that owns the reading, and what passes between them is a record both can
name (`spendle.shared.domain.billing`).

This adds nothing to the read it stands in front of: `ReadTheBillsForTheInsights` is this
area's own use case over this area's own database. It is a named class and not a bare callable
because the composition root hands over one thing with one name, which is what `PLAN.md`
section 3 asks an adapter to be.
"""

from __future__ import annotations

from spendle.bills.application.insights import ReadTheBillsForTheInsights
from spendle.shared.domain.billing import BillsAsRead
from spendle.shared.domain.timezone import Zone


class BillsForTheInsights:
    """`INS-R07`, `INS-R15`, `INS-R19`: this area's rows, as a rule reads them."""

    def __init__(self, *, read: ReadTheBillsForTheInsights) -> None:
        self._read = read

    async def all_for_the_insights(self, *, household_id: str, zone: Zone) -> BillsAsRead:
        """`INS-R07`, `INS-R15`, `INS-R18`, `INS-R19`: the rows a rule may read, and the rest."""
        return await self._read(household_id=household_id, zone=zone)
