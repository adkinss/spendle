"""The bills area's side of the dashboard's port: `DSH-R19`, `BIL-R33`.

The dashboard declares a port for the next thirty days (`spendle.dashboard.application.ports`) and
the
dates are this area's own read, so this is where the two are joined — the same arrangement
`spendle.bills.adapters.forecast` has for the forecast's committed figures, and for the same reason:
no
area reaches into another's layers (`PLAN.md` section 3), so a crossing is a small adapter in the
area
that owns the reading and a record both areas can name (`spendle.shared.domain.upcoming`).

It adds nothing to the read it stands in front of: `ReadUpcoming` is this area's own use case over
this
area's own database, with `BIL-R36`'s scope already applied — a date of a bill the member may not
read
never reaches this crossing at all, which is why nothing here filters or counts what it left out
(`SPD-R12`). The state and its sentence are read off the entry rather than derived again, so the
dashboard's panel and the Bills screen can never disagree about whether a date is due soon.
"""

from __future__ import annotations

from spendle.bills.application.states import ReadUpcoming
from spendle.shared.domain.money import Money
from spendle.shared.domain.upcoming import UpcomingBill
from spendle.shared.domain.viewer import Viewer


class TheUpcomingForTheDashboard:
    """`BIL-R33`, `DSH-R19`: the next thirty days, each date as the five facts `R33` names."""

    def __init__(self, *, upcoming: ReadUpcoming) -> None:
        self._upcoming = upcoming

    async def upcoming(self, *, viewer: Viewer) -> tuple[UpcomingBill, ...]:
        """`BIL-R33`: the dates nobody has settled that fall in the next thirty days, by date."""
        return tuple(
            UpcomingBill(
                bill_id=one.bill.id,
                description=one.bill.description,
                occurrence_id=one.shown.occurrence.id,
                due_date=one.due_date,
                amount=Money.from_minor(one.amount_minor),
                state=one.state.value,
                state_text=one.text,
                account_id=one.account_id,
            )
            for one in await self._upcoming(viewer=viewer)
        )
