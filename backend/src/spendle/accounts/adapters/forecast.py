"""The accounts area's side of the forecast's two projection ports: `FCT-R32` and `FCT-R34`.

The forecast declares the ports (`spendle.forecast.application.ports`) and the rows and the balances
are this area's, so this is where the two are joined — the same arrangement as
`spendle.accounts.adapters.insights` and `spendle.bills.adapters.forecast`, and for the same reason:
no area reaches into another's layers (`PLAN.md` §3), so a crossing is a small adapter in the area
that owns the reading and a record both areas can name.

Neither adds anything to the read it stands in front of: `ReadDepositRows` and
`ReadStartingBalances` are this area's own use cases over this area's own database, and each is
scoped to the accounts the viewer may read before an answer leaves this area (`FCT-R37`). They are
named classes and not bare callables because the composition root hands over one thing with one
name, which is what `PLAN.md` §3 asks an adapter to be.
"""

from __future__ import annotations

from spendle.accounts.application.forecast import ReadDepositRows, ReadStartingBalances
from spendle.shared.domain.accounts import StartingBalance
from spendle.shared.domain.recurrence import RecurringRow
from spendle.shared.domain.viewer import Viewer


class DepositRowsForTheForecast:
    """`FCT-R32`: the rows a pay schedule is read from, read in the viewer's own scope."""

    def __init__(self, *, deposits: ReadDepositRows) -> None:
        self._deposits = deposits

    async def deposit_rows(self, *, viewer: Viewer) -> list[RecurringRow]:
        """The household's live rows of money arriving, on the accounts this viewer may read.

        Whether one of them is on an `INCOME` category is not decided here: the ids are the
        categories area's own answer (`CAT-R01`) and the mark is the forecast's to make from them
        (`FCT-R19`, `spendle.forecast.domain.schedule`), so what crosses is every deposit and never
        a decision about it.
        """
        return await self._deposits(viewer=viewer)


class StartingBalancesForTheForecast:
    """`FCT-R34`: the balance each account the viewer may read starts from."""

    def __init__(self, *, starting_balances: ReadStartingBalances) -> None:
        self._starting_balances = starting_balances

    async def starting_balances(self, *, viewer: Viewer) -> list[StartingBalance]:
        """`ACC-R14`, `ACC-R15`: one record per account the viewer may read, balance and all.

        The scope is `FCT-R37`'s and it is made once, by the use case this delegates to, where
        `ACC-R09` and `ACC-R11` are read — so two readers of one household cannot be answered over
        two different sets of accounts, and how many accounts a line covers is never a fact about an
        account its reader may not see.
        """
        return await self._starting_balances(viewer=viewer)
