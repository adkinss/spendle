"""The accounts area's side of the insights read: `INS-R17`, `INS-R20`, `INS-R21`.

The insights area declares the port
(`spendle.insights.application.ports.SiftedTransactionsReader`) and the rows are this area's,
so this is where the two are joined — the same arrangement as
`spendle.accounts.adapters.totals`, and for the same reason: no area reaches into another's
layers (`PLAN.md` section 3), so a crossing is a small adapter in the area that owns the
reading, and what passes between them is a record both can name
(`spendle.shared.domain.categorisation`).

This adds nothing to the read it stands in front of: `ReadSiftedTransactions` is this area's
own use case over this area's own database. It is a named class and not a bare callable
because the composition root hands over one thing with one name, which is what `PLAN.md`
section 3 asks an adapter to be.
"""

from __future__ import annotations

from datetime import date

from spendle.accounts.application.insights import ReadSiftedTransactions
from spendle.shared.domain.categorisation import SiftedTransaction


class SiftedTransactionsForTheInsights:
    """`INS-R17`, `INS-R20`: the household's rows a figure is made of, over a span of days."""

    def __init__(self, *, sifted: ReadSiftedTransactions) -> None:
        self._sifted = sifted

    async def __call__(
        self, *, household_id: str, since: date, until: date
    ) -> list[SiftedTransaction]:
        """`INS-R17`, `INS-R21`: every row posted inside these two days a rule may count."""
        return await self._sifted(household_id=household_id, since=since, until=until)
