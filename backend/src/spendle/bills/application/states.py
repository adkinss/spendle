"""The state of a bill's dates, and the skip a member makes: `BIL-R29` to `BIL-R33`.

Every rule lives in `spendle.bills.domain.states`; what is here is the order and the read — which
day the states are asked about, what is read from the store, and what is written together
(`SPD-R26`).

**The day is the member's own.** `SPD-R06` reads "this month" where the household is, and the viewer
carries the zone `IDN-R13` gives a member, so `the_day_it_is` asks a `Clock` for the instant and
reads it where the member reading is — the same choice `accounts/application/listing.py` makes for
the month a list is about. (The sync area reads the household's zone instead because the dates it
*stores* are the household's, `SYN-R35`; a state is read for the member asking for it.)

**The skip is the one act here, and it is recorded.** `BIL-R30` keeps the fact on the date itself —
the instant and the member — because that is what the derivation reads (`BIL-R29`), and the act is
appended to the trail like every other act of this area (`IDN-R51`). `BIL-R38` lists the acts on a
*bill*; a skip is an act on one of its dates, and the trail is where this area keeps its acts.

**Nothing else is written.** A state is derived, so both reads write nothing at all, and a skip
moves no date and recomputes nothing: `BIL-R20` keeps what a member has dealt with, and the rest of
the schedule is the same rows it was.
"""

from __future__ import annotations

from datetime import date

from spendle.bills.application.ports import Database
from spendle.bills.application.readable import (
    readable_bill,
    the_accounts_the_member_may_read,
    the_date_and_its_bill,
)
from spendle.bills.domain.errors import OccurrenceAlreadyPaid, OccurrenceAlreadySkipped
from spendle.bills.domain.occurrences import Occurrence, skipped_by
from spendle.bills.domain.states import (
    BillWithItsNextDate,
    ShownOccurrence,
    UpcomingEntry,
    as_shown,
    the_bills_and_their_next_dates,
    the_upcoming_list,
)
from spendle.bills.domain.visibility import the_bills_a_member_may_read
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.timezone import to_local
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51`: the one act this slice adds to the trail, under its own name.
BILL_OCCURRENCE_SKIPPED_KIND = "bill_occurrence_skipped"


def the_day_it_is(viewer: Viewer, *, clock: Clock) -> date:
    """`SPD-R06`, `IDN-R13`: the day the member asking is in, which the states are read against."""
    return to_local(clock.now(), viewer.time_zone).date()


class ReadOccurrenceStates:
    """`BIL-R29`, `BIL-R31`: the dates of one bill, each with the state it is in and its text.

    Every date comes back, including the ones already past — `BIL-R16` marks those rather than
    trimming them away, and a member entering a bill they have had for months must see those months.
    The bill is read in the viewer's own household and their own scope (`BIL-R36`, `ACC-R12`), which
    is `spendle.bills.application.readable.readable_bill`: a bill on an account the member may not
    read is refused exactly as a bill that is not there.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, bill_id: str) -> list[ShownOccurrence]:
        """This bill's dates, by date, each as it is shown on the day the member is in."""
        on = the_day_it_is(viewer, clock=self._clock)
        async with self._database.repositories() as repositories:
            bill = await readable_bill(repositories, viewer=viewer, bill_id=bill_id)
            return [
                as_shown(one, bill=bill, on=on)
                for one in await repositories.occurrences.all_of_bill(bill.id)
            ]


class ReadUpcoming:
    """`BIL-R33`: the household's next thirty days, by date, with the bill behind each entry.

    `BIL-R36`'s scope is the same one `ReadBills` applies: the household's bills are filtered to the
    ones the member may read, and a date of a bill they may not read drops out with it — the list
    holds a bill only for a member who can see it, and what it says nothing about is what it left
    out (`SPD-R12`). Every fact `R33` names is on the entry, so a screen shows what is stored
    (`SPD-R21`).
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer) -> list[UpcomingEntry]:
        """The dates nobody has settled that fall in the next thirty days, in date order."""
        on = the_day_it_is(viewer, clock=self._clock)
        async with self._database.repositories() as repositories:
            return the_upcoming_list(
                bills=the_bills_a_member_may_read(
                    await repositories.bills.all_of_household(viewer.household_id),
                    readable_account_ids=await the_accounts_the_member_may_read(
                        repositories, viewer=viewer
                    ),
                ),
                occurrences=await repositories.occurrences.all_of_household(viewer.household_id),
                on=on,
            )


class ReadBillsWithNextDates:
    """`BIL-R29`, `BIL-R36`: the bill list, each bill with the state of the date it falls due on
    next.

    The one read this slice adds, and the only one the approved `bills.html` needed that the API did
    not answer: a list of bills says nothing about which of them is urgent, and the figure that does
    is the state of the next date — derived per bill by the same `BIL-R29` `ReadOccurrenceStates`
    derives every date with (`spendle.bills.domain.states`). The day is the member's own, the scope
    is `BIL-R36`'s, and the order is the domain's, so a screen draws the list rather than sorting
    one.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer) -> list[BillWithItsNextDate]:
        """The bills the viewer may read, soonest due first, each with its next date's state."""
        on = the_day_it_is(viewer, clock=self._clock)
        async with self._database.repositories() as repositories:
            return the_bills_and_their_next_dates(
                bills=the_bills_a_member_may_read(
                    await repositories.bills.all_of_household(viewer.household_id),
                    readable_account_ids=await the_accounts_the_member_may_read(
                        repositories, viewer=viewer
                    ),
                ),
                occurrences=await repositories.occurrences.all_of_household(viewer.household_id),
                on=on,
            )


class SkipOccurrence:
    """`BIL-R30`: a member marks one of a bill's dates as one not to expect or count.

    Two writes, and they are one act (`SPD-R26`): the date keeps who skipped it and when, and the
    trail gets its record. Everything else the row holds stays — the amount it expects, the date
    itself — and no other date of the bill is touched.

    The three refusals are this act's own, in the shape `UnlinkTransaction`'s are: a date that is
    not there, one a transaction has already paid (`BIL-R26`'s unlink is the way back from that),
    and one a member has skipped already.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, occurrence_id: str) -> Occurrence:
        """The date as it now stands, skipped, or the refusal that stopped the act."""
        viewer.require_can_write()
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held, bill = await the_date_and_its_bill(
                repositories, viewer=viewer, occurrence_id=occurrence_id
            )
            if held.is_paid:
                raise OccurrenceAlreadyPaid()
            if held.is_skipped:
                raise OccurrenceAlreadySkipped()
            skipped = skipped_by(held, member_id=viewer.member_id, now=now)
            await repositories.occurrences.save(skipped)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=BILL_OCCURRENCE_SKIPPED_KIND,
                at=now,
                details={
                    "occurrence_id": skipped.id,
                    "bill_id": bill.id,
                    "due_date": skipped.due_date.isoformat(),
                },
            )
        return skipped
