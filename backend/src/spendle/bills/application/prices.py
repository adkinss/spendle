"""The price a bill moved to, and the acts that make one: `BIL-R26`, `BIL-R34` and `BIL-R35`.

`spendle.bills.domain.prices` is what an entry *is* and what accepting one does; what is here is the
order and the transaction — which row is read first, what is judged, and what is written together
(`SPD-R26`).

**A link is one act and three writes.** `BIL-R26`'s act ties a transaction to a date, and it is the
moment `BIL-R34` records a price change at: the date keeps the transaction that pays it, an entry
is written when the amount is outside `BIL-R23`'s room (`is_within_the_tolerance`, the function
the rule reads too, so the two cannot disagree about what is outside), and the trail gets the
record `BIL-R38` asks for. All three are one transaction, so a link that failed to record would
not have paid the date either — and the bill's expectation is untouched, which is `BIL-R34`'s
"Spendle SHALL NOT change the expected amount on its own".

**What a link does not consult.** `BIL-R22`'s other five conditions are the rule's, and a hand link
is the exception that requirement names ("a member may link it by hand"), so the account, the
amount, the text and the window are not asked here: the member is saying what happened. What *is*
asked is what the row is. A date a transaction has paid is not one a link reaches — one payment is
one row, and `BIL-R26`'s unlink is the way back from it — and a date a member has skipped is not
either: a skip settles a date the way a payment does (`BIL-R20`), and `BIL-R29` has no state for a
row that is both. The transaction has to be one the member may read (`ACC-R12`), which is the
accounts area's own answer through the port, because a row is as visible as the account it sits in.

**Neither act runs matching.** `BIL-R25` matches when a transaction arrives or when a bill's dates
are recomputed; a link names the date itself, and an acceptance moves amounts and no dates, so
neither leaves the rule anything to decide.
"""

from __future__ import annotations

from spendle.bills.application.ports import Database
from spendle.bills.application.readable import readable_bill, the_date_and_its_bill
from spendle.bills.domain.bills import Bill
from spendle.bills.domain.errors import (
    OccurrenceAlreadyPaid,
    OccurrenceIsSkipped,
    PriceChangeNotFound,
    TransactionNotFound,
)
from spendle.bills.domain.matching import is_within_the_tolerance
from spendle.bills.domain.occurrences import Occurrence, paid_by, the_open_ones
from spendle.bills.domain.prices import (
    PriceChange,
    a_price_change_of,
    an_accepted_price,
    priced_at,
    the_bill_priced_at,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51`, `BIL-R38`: the two acts this slice adds to the trail, each under its own name.
BILL_OCCURRENCE_LINKED_KIND = "bill_occurrence_linked"
BILL_PRICE_ACCEPTED_KIND = "bill_price_accepted"


def price_change_details(change: PriceChange) -> dict[str, object]:
    """`BIL-R34`, `SPD-R28`: the entry's whole record, as the trail keeps it.

    Every fact of the requirement is here — the old amount, the new one, the day and the transaction
    — with the bill and the entry's own id, because the trail is what `SPD-R28` reads to reconstruct
    an act; the acceptance adds the member and the moment (`BIL-R35`), which the second act's record
    holds rather than a second copy of the entry.
    """
    return {
        "price_change_id": change.id,
        "bill_id": change.bill_id,
        "previous_amount_minor": change.previous_amount_minor,
        "new_amount_minor": change.new_amount_minor,
        "changed_on": change.changed_on.isoformat(),
        "transaction_id": change.transaction_id,
        "accepted_by_member_id": change.accepted_by_member_id,
        "accepted_at": None if change.accepted_at is None else change.accepted_at.isoformat(),
    }


class LinkTransaction:
    """`BIL-S33`, `BIL-R26`, `BIL-R34`: a member ties a transaction to one of a bill's dates.

    The date, the entry and the record are one transaction (`SPD-R26`), and the entry is written
    only when `BIL-R23`'s room refused the amount: a link of a payment the rule could have found is
    a payment and not a price change.

    The three refusals are this act's own: a date that is not there, a date a transaction has paid,
    and a date a member has skipped. The fourth is the transaction's: an id nobody holds, an id of
    another household's row and a row on an account the member may not read are one answer, because
    `ACC-R12` refuses all three the same way.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, occurrence_id: str, transaction_id: str
    ) -> Occurrence:
        """The date as it now stands, paid by that transaction, or the refusal that stopped it."""
        viewer.require_can_write()
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held, bill = await the_date_and_its_bill(
                repositories, viewer=viewer, occurrence_id=occurrence_id
            )
            if held.is_paid:
                raise OccurrenceAlreadyPaid()
            if held.is_skipped:
                raise OccurrenceIsSkipped()
            row = await repositories.matchable_transactions.find_readable_by_id(
                transaction_id, household_id=viewer.household_id, member_id=viewer.member_id
            )
            if row is None:
                raise TransactionNotFound()
            paid = paid_by(held, transaction_id=row.transaction_id)
            await repositories.occurrences.save(paid)
            entry = (
                None
                if is_within_the_tolerance(
                    row.amount_minor,
                    expected_amount_minor=held.expected_amount_minor,
                    tolerance_percent=bill.amount_tolerance_percent,
                )
                else a_price_change_of(
                    bill,
                    id=new_id(self._clock),
                    transaction_id=row.transaction_id,
                    new_amount_minor=row.amount_minor,
                    changed_on=row.posted_date,
                    now=now,
                )
            )
            if entry is not None:
                await repositories.prices.record(entry)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=BILL_OCCURRENCE_LINKED_KIND,
                at=now,
                details={
                    "occurrence_id": paid.id,
                    "bill_id": bill.id,
                    "due_date": paid.due_date.isoformat(),
                    "transaction_id": row.transaction_id,
                    "price_change_id": None if entry is None else entry.id,
                },
            )
        return paid


class AcceptPriceChange:
    """`BIL-S34`, `BIL-R35`: a member makes a recorded price the bill's expectation.

    Four writes and they are one act (`SPD-R26`): the entry keeps the member and the moment, the
    bill expects the new amount, the dates nobody has settled expect it too, and the trail gets the
    record `BIL-R38` asks for. The dates a member has settled keep what was expected of them
    (`S34`'s own "the occurrence that was paid is unchanged", and a skip is settled the same way),
    and no date moves — so nothing is recomputed and `BIL-R25`'s match is not run.

    The two refusals are this act's own: an entry that is not there, and one a member has accepted
    already.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, price_change_id: str) -> Bill:
        """The bill as it stands now, expecting the accepted amount, or the refusal."""
        viewer.require_can_write()
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            change = await repositories.prices.find_by_id(
                price_change_id, household_id=viewer.household_id
            )
            if change is None:
                raise PriceChangeNotFound()
            # `BIL-R36`: an entry is this area's own row, and the bill it is about is read in the
            # viewer's own scope, so a price of a bill the member may not read is refused as an id
            # that names nothing.
            bill = await readable_bill(repositories, viewer=viewer, bill_id=change.bill_id)
            accepted = an_accepted_price(change, member_id=viewer.member_id, now=now)
            priced = the_bill_priced_at(bill, accepted)
            open_ones = the_open_ones(await repositories.occurrences.all_of_bill(bill.id))
            await repositories.prices.save(accepted)
            await repositories.bills.save(priced)
            await repositories.occurrences.write_what_they_expect(
                [priced_at(one, amount_minor=accepted.new_amount_minor) for one in open_ones]
            )
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=BILL_PRICE_ACCEPTED_KIND,
                at=now,
                details=price_change_details(accepted),
            )
        return priced


class ReadPriceHistory:
    """`BIL-R34`: one bill's prices, which a Viewer reads like any other read (`BIL-R15`).

    The bill is read in the viewer's own household and their own scope (`BIL-R36`), so another
    household's bill, another member's private one and an id that names nothing are one refusal. The
    entries come back oldest first, which is the order of the story they tell: what the bill cost,
    what it costs now, and which of the two a member has accepted.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, bill_id: str) -> list[PriceChange]:
        """This bill's price history, oldest first, each as the table holds it."""
        async with self._database.repositories() as repositories:
            bill = await readable_bill(repositories, viewer=viewer, bill_id=bill_id)
            return await repositories.prices.all_of_bill(bill.id)
