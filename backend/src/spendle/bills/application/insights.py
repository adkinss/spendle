"""The bills area's rows a rule of `007` reads, handed to the insights area: `INS-R07`,
`INS-R15`.

The insights area declares the port (`spendle.insights.application.ports.BillsReader`) and the
rows are this area's, so this is where the two are joined — the same arrangement as
`spendle.bills.adapters.forecast`, which joins the forecast area's own port to these rows, and
for the same reason: no area reaches into another's layers (`PLAN.md` section 3), so a
crossing is a read in the area that owns the rows and a record both areas can name
(`spendle.shared.domain.billing`).

**The three facts `007` does not name this area's way are converted here, once.** A bill's
cadence becomes `times_a_year` through `times_a_year_of` and its kind and state become
`is_a_subscription` and `is_confirmed` — so the rules read plain values, and this module is
the one place the two vocabularies meet.

**`INS-R21`'s paused bill is left out here, with the prices of it.** A paused bill is
`BIL-R21`'s state and the rule excluding it is the same whichever of the six would have read
it, so a read that answered with one would make every rule filter the same row again — while a
price of a bill nothing else in the answer holds is a row no rule could name. A mere
`DISMISSED` bill is not left out: nothing in `005` moves a bill to that state, and a rule that
refuses an unconfirmed bill does so from `is_confirmed` rather than from a row's absence.

**The merchant of a price is read from the adapter detection reads the same rows through.** A
payment is the accounts area's row (`ACC-R18`) and its merchant is `ACC-R24`'s form of its
description, which `spendle.accounts.adapters.recurring` already answers — so the two readings
of one column are one reading, and this module holds no second copy of the normalization.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from spendle.bills.application.ports import Database
from spendle.bills.domain.bills import Bill, BillKind, BillState
from spendle.bills.domain.detection import times_a_year_of
from spendle.bills.domain.occurrences import Occurrence, the_window_of
from spendle.bills.domain.prices import PriceChange
from spendle.shared.domain.billing import (
    BillAsRead,
    BillsAsRead,
    DueDateAsRead,
    PaymentAsRead,
    PriceAsRecorded,
)
from spendle.shared.domain.recurrence import RecurringRow


class ReadTheBillsForTheInsights:
    """`INS-R07`, `INS-R15`: the household's bills and their price history, as the rules read
    them."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, household_id: str) -> BillsAsRead:
        """`INS-R07`, `INS-R15`, `INS-R21`: every bill a rule may read, and every price of one.

        The household is part of the read rather than a filter afterwards, so another
        household's bill cannot be named; the order is the repository's own — the bills oldest
        first and each bill's prices oldest first — so one household answers in one order
        whoever asks (`SPD-R36`).
        """
        async with self._database.repositories() as repositories:
            bills = await repositories.bills.all_of_household(household_id)
            read = [one for one in bills if one.state is not BillState.PAUSED]
            rows = await repositories.recurring.rows_of_household(household_id)
            merchants = {row.transaction_id: row.merchant for row in rows}
            payments = {row.transaction_id: row for row in rows}
            history = [
                price for bill in read for price in await repositories.prices.all_of_bill(bill.id)
            ]
            due_dates = [
                one
                for bill in read
                for one in _the_due_dates_of(
                    bill,
                    held=await repositories.occurrences.all_of_bill(bill.id),
                    payments=payments,
                )
            ]
        return BillsAsRead(
            bills=tuple(_as_read(bill) for bill in read),
            prices=tuple(
                _as_a_price(price, merchant=merchants.get(price.transaction_id, ""))
                for price in history
            ),
            due_dates=tuple(due_dates),
        )


def _the_due_dates_of(
    bill: Bill, *, held: Sequence[Occurrence], payments: Mapping[str, RecurringRow]
) -> list[DueDateAsRead]:
    """`INS-R18`, `INS-R21`, `BIL-R18`: one bill's dates, each with its window and its payments.

    Two readings are made here, both of them where the row is. **A skipped date is left out**:
    `INS-R21` excludes it and `BIL-R30` is the member's own answer about that row, so the rule has
    nothing left to decide. **A payment is one the bill's own dates name**: the paying transaction
    is on the date (`BIL-R22`, `BIL-R26`), so the bill's payments are its dates' own rows — and a
    row that has since been deleted (`ACC-R20`) leaves its date with nothing to show, which is a
    fact about the evidence rather than a failure. What is attached to a window is every one of
    those payments that falls inside it, because `INS-R18` counts two payments of one bill in one
    window.
    """
    read = [one for one in held if not one.is_skipped]
    paid = [
        payments[paid_id]
        for one in read
        if (paid_id := one.paid_transaction_id) is not None and paid_id in payments
    ]
    windows: list[DueDateAsRead] = []
    for one in read:
        window = the_window_of(one, cadence=bill.cadence)
        inside = sorted(
            (row for row in paid if window.holds(row.posted_date)),
            key=lambda row: (row.posted_date, row.transaction_id),
        )
        windows.append(
            DueDateAsRead(
                bill_id=bill.id,
                label=bill.description,
                due_date=one.due_date,
                starts_on=window.starts_on,
                ends_on=window.ends_on,
                payments=tuple(_as_a_payment(row) for row in inside),
            )
        )
    return windows


def _as_a_payment(row: RecurringRow) -> PaymentAsRead:
    """`INS-R18`: one payment, named by the merchant `ACC-R24` gives the row that paid it."""
    return PaymentAsRead(
        transaction_id=row.transaction_id,
        amount_minor=row.amount_minor,
        posted_date=row.posted_date,
        merchant=row.merchant,
    )


def _as_read(bill: Bill) -> BillAsRead:
    """`INS-R15`, `INS-R16`: one bill in the vocabulary the insights area names."""
    return BillAsRead(
        bill_id=bill.id,
        label=bill.description,
        expected_amount_minor=bill.expected_amount_minor,
        is_confirmed=bill.state is BillState.CONFIRMED,
        times_a_year=times_a_year_of(bill.cadence),
        category_id=bill.category_id,
        is_a_subscription=bill.kind is BillKind.SUBSCRIPTION,
    )


def _as_a_price(price: PriceChange, *, merchant: str) -> PriceAsRecorded:
    """`INS-R15`, `BIL-R34`: one entry, with the merchant of the row it was recorded from.

    The merchant is a plain text rather than a lookup a rule could fail on: the read resolves
    it, and a paying row that is no longer there — deleted after the entry was recorded
    (`ACC-R20`) — leaves the entry with nothing to be called, which is a fact about the
    evidence rather than a refusal.
    """
    return PriceAsRecorded(
        bill_id=price.bill_id,
        previous_amount_minor=price.previous_amount_minor,
        new_amount_minor=price.new_amount_minor,
        changed_on=price.changed_on,
        transaction_id=price.transaction_id,
        is_accepted=price.is_accepted,
        merchant=merchant,
    )
