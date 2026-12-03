"""The month's category totals, handed to the forecast area: `FCT-R06`.

The forecast area declares the port (`spendle.forecast.application.ports.MonthTotalsReader`) and
the one arithmetic is this area's (`CAT-R34`, `SPD-R36`), so this area is where the two are
joined — the same arrangement as `spendle.accounts.adapters.totals`, which joins the categories
area's own port to the accounts area's rows. A forecast may not reach into this area's layers and
this area may not reach into the forecast's, so what passes between them is the record both can
name (`spendle.shared.domain.totals.MonthTotals`) and nothing else.

It is not a SQL adapter: the read it answers is this area's own use case over this area's own
database, and what this class adds is the narrowing — the whole answer a categories screen is drawn
from, reduced to the facts `FCT-R06` turns on. That is why the composition root builds it once,
around a database, rather than handing in a connection: there is no statement here to run.
"""

from __future__ import annotations

from spendle.categories.application.totals import ReadMonthlyTotals
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import MonthTotals
from spendle.shared.domain.viewer import Viewer


class MonthTotalsForTheForecast:
    """`FCT-R06`: the month's category totals, read from the one computation that computes them."""

    def __init__(self, *, totals: ReadMonthlyTotals) -> None:
        self._totals = totals

    async def for_month(self, *, viewer: Viewer, month: YearMonth) -> MonthTotals:
        """`CAT-R29`, `CAT-R31`: one month's figures over exactly the accounts the viewer may read.

        The scope is `FCT-R14`'s, and it is made once — by the use case this delegates to, where
        `ACC-R09` and `ACC-R11` are read — so two readers of one month cannot be answered over two
        different sets of accounts, and a figure is never short because of an account its reader may
        not see.
        """
        return (await self._totals(viewer=viewer, month=month)).as_month_totals()
