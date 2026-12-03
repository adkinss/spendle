"""Matching a payment to a due date: `BIL-R22` to `BIL-R28`, behind `BIL-S19` to `S26`.

Two ways in, and one implementation of the rule. A transaction **arrives** — a member's own entry,
an import, a sync (`BIL-R25`) — and the area that stored it hands the rows over
(`match_the_payments`); a bill's due dates are **recomputed** (`BIL-R16`, `BIL-R19`), and the act
that recomputed them reads the household's rows for itself (`match_the_household`). Both read the
household's open dates, ask `spendle.bills.domain.matching` what the rows pay, and write those
payments — so the order is written once and neither way can decide a match the other would not.

**What matching writes, and what it does not.** A payment is one column of one occurrence
(`paid_by`), and matching writes no record of its own: `BIL-R38` lists the acts on a bill, and a
match the rule finds is nobody's act — the member's own acts are `BIL-R26`'s link and unlink. It
touches no transaction at all (`BIL-R28`), so a row that arrives is only ever read, and `BIL-S26`
reads it back to hold that.

**The unlink is a member's act**, and `UnlinkTransaction` is it: the date opens, the refusal is
recorded so the rule leaves that pair alone from then on (`BIL-R27`), and the trail gets its
record (`BIL-R38`). `BIL-R26`'s other half — linking a transaction by hand — arrives with the
price history in slice 5.6, because what such a link records when the amount was outside the
tolerance is `BIL-R34`'s entry.
"""

from __future__ import annotations

from collections.abc import Sequence

from spendle.bills.application.ports import (
    Bills,
    Database,
    MatchableTransactions,
    Occurrences,
    Repositories,
    Unmatches,
)
from spendle.bills.domain.errors import OccurrenceIsNotPaid, OccurrenceNotFound
from spendle.bills.domain.matching import (
    OpenDate,
    Payment,
    RefusedPair,
    the_days_a_payment_may_fall_in,
    the_payments_of,
)
from spendle.bills.domain.occurrences import Occurrence, opened_again, paid_by
from spendle.bills.domain.unmatches import an_unmatch_of, refused_pairs
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.matching import MatchableRow
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51`, `BIL-R38`: the one act this slice adds to the trail, under its own name.
BILL_OCCURRENCE_UNLINKED_KIND = "bill_occurrence_unlinked"


async def the_household_to_match(
    *, bills: Bills, occurrences: Occurrences, unmatches: Unmatches, household_id: str
) -> tuple[list[OpenDate], frozenset[RefusedPair]]:
    """`BIL-R22`, `BIL-R27`: the household's open dates, and the pairs a member has refused.

    The dates a member has settled are left out here rather than by the rule, because "not yet
    paid" is asked of a household rather than of one row: a date that is paid or skipped is no
    candidate for any transaction. A date whose bill cannot be read is left out too, which cannot
    happen while the schema's key holds — both reads are of one transaction's own stores.
    """
    by_id = {bill.id: bill for bill in await bills.all_of_household(household_id)}
    open_dates = [
        OpenDate(bill=by_id[one.bill_id], occurrence=one)
        for one in await occurrences.all_of_household(household_id)
        if not one.is_settled and one.bill_id in by_id
    ]
    return open_dates, refused_pairs(await unmatches.all_of_household(household_id))


async def _the_payments_made(
    *,
    occurrences: Occurrences,
    open_dates: Sequence[OpenDate],
    refused: frozenset[RefusedPair],
    rows: Sequence[MatchableRow],
) -> list[Payment]:
    """`BIL-R22`: decide in the domain, then write the one column each payment is.

    One write per payment rather than one for the lot, because each is a different row and names a
    different transaction; they all commit with the act that called this (`SPD-R26`).
    """
    payments = the_payments_of(open_dates=open_dates, rows=rows, unmatched=refused)
    for payment in payments:
        await occurrences.save(paid_by(payment.occurrence, transaction_id=payment.transaction_id))
    return payments


async def match_the_payments(
    *,
    bills: Bills,
    occurrences: Occurrences,
    unmatches: Unmatches,
    rows: Sequence[MatchableRow],
    household_id: str,
) -> list[Payment]:
    """`BIL-R25`: match rows that have just been stored, over the household's open dates.

    Called by the area that stored them — a member's entry, an import, a sync — inside that act's
    own transaction, so a transaction and the date it paid commit together or not at all
    (`SPD-R26`).
    """
    if not rows:
        return []
    open_dates, refused = await the_household_to_match(
        bills=bills, occurrences=occurrences, unmatches=unmatches, household_id=household_id
    )
    return await _the_payments_made(
        occurrences=occurrences, open_dates=open_dates, refused=refused, rows=rows
    )


async def match_the_household(
    *,
    bills: Bills,
    occurrences: Occurrences,
    unmatches: Unmatches,
    matchable_transactions: MatchableTransactions,
    household_id: str,
) -> list[Payment]:
    """`BIL-R25`: match the household's own rows, for an act that has recomputed some dates.

    The rows read are the ones the household's open dates could be paid on and no others — the
    span of their windows (`the_days_a_payment_may_fall_in`) — so a bill that moved does not read
    a household's whole history to find out that nothing in it can pay.
    """
    open_dates, refused = await the_household_to_match(
        bills=bills, occurrences=occurrences, unmatches=unmatches, household_id=household_id
    )
    span = the_days_a_payment_may_fall_in(open_dates)
    if span is None:
        return []
    rows = await matchable_transactions.rows_of_household(
        household_id, since=span[0], until=span[1]
    )
    return await _the_payments_made(
        occurrences=occurrences, open_dates=open_dates, refused=refused, rows=rows
    )


async def match_the_dates_written(
    repositories: Repositories, *, household_id: str
) -> list[Payment]:
    """`BIL-R25`: the call an act makes after it has written a bill's dates.

    The shape `spendle.bills.application.bills.give_the_bill_its_dates` has and for the same
    reason: an act that has just made a schedule — a confirmation, a bill a member added, a change
    — runs this with the repositories it already holds, inside its own transaction, and the rows
    the match is made of are read from there.
    """
    return await match_the_household(
        bills=repositories.bills,
        occurrences=repositories.occurrences,
        unmatches=repositories.unmatches,
        matchable_transactions=repositories.matchable_transactions,
        household_id=household_id,
    )


class UnlinkTransaction:
    """`BIL-S24`, `BIL-R26`, `BIL-R27`: a member takes a payment off a date by hand.

    Three writes, and they are one act (`SPD-R26`): the date opens, the refusal is recorded so the
    rule leaves that pair alone from then on, and the trail gets the record `BIL-R38` asks for.
    The transaction is not touched at all — `BIL-R26` says an unlink leaves it unchanged in every
    other way, and `BIL-S24` reads it back to hold that.

    The two refusals are this act's own: a date that is not there, and a date no transaction has
    paid.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, occurrence_id: str) -> Occurrence:
        """The date as it now stands, open again, or the refusal that stopped the act."""
        viewer.require_can_write()
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held = await repositories.occurrences.find_by_id(occurrence_id)
            # `IDN-R49`: the household is the bill's own, so another household's date and an id
            # that names nothing are one refusal rather than two answers.
            bill = (
                None
                if held is None
                else await repositories.bills.find_by_id(
                    held.bill_id, household_id=viewer.household_id
                )
            )
            if held is None or bill is None:
                raise OccurrenceNotFound()
            paying = held.paid_transaction_id
            if paying is None:
                raise OccurrenceIsNotPaid()
            opened = opened_again(held)
            await repositories.occurrences.save(opened)
            await repositories.unmatches.record(
                an_unmatch_of(
                    bill.id,
                    paying,
                    id=new_id(self._clock),
                    household_id=viewer.household_id,
                    member_id=viewer.member_id,
                    now=now,
                )
            )
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=BILL_OCCURRENCE_UNLINKED_KIND,
                at=now,
                details={
                    "occurrence_id": opened.id,
                    "bill_id": bill.id,
                    "due_date": opened.due_date.isoformat(),
                    "transaction_id": paying,
                },
            )
        return opened
