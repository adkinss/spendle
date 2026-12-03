"""The dates that count as committed money, answered for the forecast: `FCT-R08`.

The forecast area declares the port
(`spendle.forecast.application.ports.CommittedOccurrencesReader`) and the rows are this area's, so
this area is where the two are joined — the same arrangement as
`spendle.categories.adapters.forecast`, which joins the categories area's own computation to that
area's port. A forecast may not reach into this area's layers and this area may not reach into the
forecast's, so what crosses is the record both can name
(`spendle.shared.domain.commitments.CommittedOccurrence`).

**Which dates count is this area's own reading, made once.** A settled date contributes nothing and
no date of a paused bill does — `BIL-R20`, `BIL-R21` and `BIL-R30` — and that reading is
`spendle.bills.domain.states.counted_as_committed`, whose own docstring names `FCT-R08`. It is read
here rather than written again, so the bills screen and the forecast cannot come to two answers
about which of a bill's dates are still owed.

**Which bills a member may read is `BIL-R36`'s, applied as every read of this area applies it.** The
scope is the one the upcoming list and the bill list are filtered by — the same ids, read once per
read — so a date of a bill on an account the member may not read is silent rather than named
(`SPD-R12`).

**What is left over is the forecast's.** Which period a date falls in, and the overdue rule of
`FCT-R11`, are rules of `006` and not of this area: this read answers with the dates that count, and
says nothing about where they go.
"""

from __future__ import annotations

from spendle.bills.application.ports import Database
from spendle.bills.application.readable import the_accounts_the_member_may_read
from spendle.bills.domain.states import counted_as_committed
from spendle.bills.domain.visibility import the_bills_a_member_may_read
from spendle.shared.domain.commitments import CommittedOccurrence
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Viewer


class ReadCommittedOccurrences:
    """`FCT-R08`, `FCT-R13`: the dates of the household's bills that count as committed money.

    A read like any other of this area: it opens one transaction, reads the household's bills and
    their dates once each, and writes nothing at all (`FCT-R24` — a forecast reads stored data and
    changes none of it).
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> list[CommittedOccurrence]:
        """Every date the household still owes, by bill and then by date, in the viewer's scope."""
        async with self._database.repositories() as repositories:
            readable = the_bills_a_member_may_read(
                await repositories.bills.all_of_household(viewer.household_id),
                readable_account_ids=await the_accounts_the_member_may_read(
                    repositories, viewer=viewer
                ),
            )
            by_id = {bill.id: bill for bill in readable}
            return [
                CommittedOccurrence(
                    bill_id=one.bill_id,
                    description=by_id[one.bill_id].description,
                    occurrence_id=one.id,
                    due_date=one.due_date,
                    amount=Money.from_minor(one.expected_amount_minor),
                )
                for one in await repositories.occurrences.all_of_household(viewer.household_id)
                if one.bill_id in by_id and counted_as_committed(one, bill=by_id[one.bill_id])
            ]
