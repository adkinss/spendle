"""The forecast area's ports: what its reads need from outside itself (`PLAN.md` section 3).

A forecast is made of four kinds of figure and three of their inputs are other areas' rows: the
transactions a month's actual figures are made of and the categories they are grouped by (`004`),
the bills whose occurrences are the committed part (`005`), and the history a projection is
modelled from, which is those same transactions again. None of them is this area's to read, so each
crosses a port declared here and satisfied by the area that owns it — the arrangement every area of
this application uses, and the thing `tests/unit/test_layering.py` fails the build over.

**The actual figures are the categories area's own answer, read rather than rebuilt.** `FCT-R06`
makes a forecast's actual spending and income *the category totals* of `CAT-R29` and `CAT-R31`, and
`CAT-R34` and `SPD-R36` make them the same figures the categories endpoint and the dashboard's panel
return. So this area reads the one computation instead of writing a second arithmetic, and what
crosses the port is `spendle.shared.domain.totals.MonthTotals` — a record both areas can name, so
neither reaches into the other's layers for it. The two exclusions `FCT-R07` names are already made
by the time it arrives (`CAT-R30`), which is why no row crosses with a flag about it.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import MonthTotals
from spendle.shared.domain.viewer import Viewer


@runtime_checkable
class MonthTotalsReader(Protocol):
    """`FCT-R06`: the month's category totals, which the categories area computes.

    `spendle.categories.adapters.forecast.MonthTotalsForTheForecast` is what the composition root
    hands in: this area's port, satisfied by the area that owns the arithmetic, over that area's own
    transaction. The viewer is part of the question rather than something a caller passes ids for,
    because which accounts a figure covers is `ACC-R09`'s and `ACC-R11`'s rule and is made where
    those rules live (`FCT-R14`).
    """

    async def for_month(self, *, viewer: Viewer, month: YearMonth) -> MonthTotals:
        """`CAT-R29` to `CAT-R31`: one month's spending and income, in one viewer's own scope."""
        ...
