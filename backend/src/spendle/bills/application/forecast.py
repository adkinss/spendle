"""The dates that count as committed money, answered for the forecast: `FCT-R08`.

The forecast area declares the port
(`spendle.forecast.application.ports.CommittedOccurrencesReader`) and the rows are this area's, so
this area is where the two are joined — the same arrangement as
`spendle.categories.adapters.forecast`, which joins the categories area's own computation to that
area's port. A forecast may not reach into this area's layers and this area may not reach into the
forecast's, so what crosses is the record both can name
(`spendle.shared.domain.commitments.CommittedOccurrence`).

**Two readings of one household's dates, one condition apart.** The committed figure of a period
counts the dates nobody has settled (`FCT-R08`, `FCT-R09`, `FCT-R10`), and the monthly committed
amount a projection takes out of a category's average counts the dates a bill expected in that month
whatever became of them (`FCT-R15`) — a payment among them, because it is the money the average is
made of. Both readings are this area's own, decided by `spendle.bills.domain.states`, and neither is
written again here: what this module does is read the household's bills and their dates once and
hand each reading the same rows.

**Which bills a member may read is `BIL-R36`'s, applied as every read of this area applies it.** The
scope is the one the upcoming list and the bill list are filtered by — the same ids, read once per
read — so a date of a bill on an account the member may not read is silent rather than named
(`SPD-R12`).

**What is left over is the forecast's.** Which period a date falls in, and the overdue rule of
`FCT-R11`, are rules of `006` and not of this area: this read answers with the dates that count, and
says nothing about where they go.
"""

from __future__ import annotations

from collections.abc import Callable

from spendle.bills.application.ports import Database
from spendle.bills.application.readable import the_accounts_the_member_may_read
from spendle.bills.domain.bills import Bill
from spendle.bills.domain.occurrences import Occurrence
from spendle.bills.domain.states import counted_as_committed, expected_by_the_bill
from spendle.bills.domain.visibility import the_bills_a_member_may_read
from spendle.shared.domain.commitments import CommittedOccurrence
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Viewer

#: `FCT-R08`, `FCT-R15`: what one date counts as. The two readings below are the two of them, and
#: each is a function of a date and the bill it belongs to rather than a clause written in a query.
Counts = Callable[[Occurrence, Bill], bool]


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
        return await _the_dates_that_count(
            self._database,
            viewer=viewer,
            counts=lambda one, bill: counted_as_committed(one, bill=bill),
        )


class ReadExpectedOccurrences:
    """`FCT-R15`: the dates a bill expected, whatever has become of each of them.

    The read above, one condition apart: a date a member has paid is not counted again as money the
    household still owes (`FCT-R08`, `FCT-R10`), and it *is* counted here — because what a
    projection takes out of a category's average is what the bill cost that month, and the payment
    is the money that average was made of.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> list[CommittedOccurrence]:
        """Every date a confirmed bill expected, paid or not, in the viewer's own scope."""
        return await _the_dates_that_count(
            self._database,
            viewer=viewer,
            counts=lambda one, bill: expected_by_the_bill(one, bill=bill),
        )


async def _the_dates_that_count(
    database: Database, *, viewer: Viewer, counts: Counts
) -> list[CommittedOccurrence]:
    """`FCT-R08`, `FCT-R15`: the household's dates one reading counts, in the viewer's own scope.

    Both readings read the same rows the same way — one transaction, the household's bills, then
    every date they hold — and differ only in the predicate, so the scope and the mapping are
    written once and a date the forecast is handed is one this area really holds.
    """
    async with database.repositories() as repositories:
        readable = the_bills_a_member_may_read(
            await repositories.bills.all_of_household(viewer.household_id),
            readable_account_ids=await the_accounts_the_member_may_read(
                repositories, viewer=viewer
            ),
        )
        by_id = {bill.id: bill for bill in readable}
        return [
            _as_a_date_that_crosses(one, bill=by_id[one.bill_id])
            for one in await repositories.occurrences.all_of_household(viewer.household_id)
            if one.bill_id in by_id and counts(one, by_id[one.bill_id])
        ]


def _as_a_date_that_crosses(occurrence: Occurrence, *, bill: Bill) -> CommittedOccurrence:
    """One date as the record both areas name (`FCT-R13`), carrying the bill's own facts with it.

    The account crosses with the date because `FCT-R34` places a bill in *its own* account's daily
    line, and it may be nothing at all (`BIL-R01`): `FCT-R36` says such a bill is in no line and is
    counted instead, so an absent account is carried rather than filled in with somebody else's.
    """
    return CommittedOccurrence(
        bill_id=occurrence.bill_id,
        description=bill.description,
        category_id=bill.category_id,
        occurrence_id=occurrence.id,
        due_date=occurrence.due_date,
        amount=Money.from_minor(occurrence.expected_amount_minor),
        account_id=bill.account_id,
    )
