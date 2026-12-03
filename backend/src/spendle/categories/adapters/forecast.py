"""Two views of a month's category totals, handed to the forecast area: `FCT-R06`, `FCT-R15`.

The forecast area declares the ports (`spendle.forecast.application.ports`) and the one arithmetic
is this area's (`CAT-R34`, `SPD-R36`), so this area is where the two are joined — the same
arrangement as `spendle.accounts.adapters.totals`, which joins the categories area's own port to the
accounts area's rows. A forecast may not reach into this area's layers and this area may not reach
into the forecast's, so what passes between them are the two records both can name
(`spendle.shared.domain.totals`): `MonthTotals` for a month's two sides and `MonthCategories` for
the same month taken apart, category by category.

Neither is a SQL adapter: the read they answer is this area's own use case over this area's own
database, and what these classes add is the narrowing — the whole answer a categories screen is
drawn from, reduced to the facts `FCT-R06` and `FCT-R15` turn on. That is why the composition root
builds them once, around a database, rather than handing in a connection: there is no statement here
to run.
"""

from __future__ import annotations

from spendle.categories.application.totals import ReadMonthlyTotals
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import MonthCategories, MonthTotals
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


class CategoryMonthTotalsForTheForecast:
    """`FCT-R15`: one month taken apart, read from the one computation that computed the figures."""

    def __init__(self, *, totals: ReadMonthlyTotals) -> None:
        self._totals = totals

    async def per_category_for_month(self, *, viewer: Viewer, month: YearMonth) -> MonthCategories:
        """`CAT-R29`, `FCT-R18`: one month's figures category by category, in the viewer's scope.

        The same read as `for_month` and the same scope: a projection and the committed figure
        beside it are answered over one set of accounts, and a month of which the viewer may read
        nothing is a month with nothing counted in it — which is what `FCT-R18` reads a month of
        history by — rather than a month made of another member's money.
        """
        return (await self._totals(viewer=viewer, month=month)).as_month_categories()
