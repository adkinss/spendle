"""The price a bill moved to: `BIL-R34` and `BIL-R35`, slice 5.6 of `PLAN.md`.

Two records and three moves, as arithmetic over what a member's act hands in: the entry holds the
old amount, the new one, the day the price changed and the transaction (`BIL-R34`); accepting one
the member and the instant on it and is refused a second time; the bill then expects the new amount
(`BIL-R35`), and the rows an accepted price reaches are the open ones, which is why a paid date's
amount is untouched (`BIL-R20`'s settled set, and `BIL-S34`'s own word for it).

**What is not here is the reading that an amount has to be outside the tolerance before an entry is
written.** That is `BIL-R23`'s room, which `spendle.bills.domain.matching` already holds
(`is_within_the_tolerance`), and it is read by the act that ties a payment by hand — so the test
holding "only when an amount outside the bill's tolerance is tied to that bill" is where that act is
driven (`tests/integration/bills/test_prices.py`).
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from spendle.bills.domain.bills import (
    DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    Bill,
    bill_added_by_hand,
)
from spendle.bills.domain.errors import PriceAlreadyAccepted
from spendle.bills.domain.occurrences import Occurrence
from spendle.bills.domain.prices import (
    PriceChange,
    a_price_change_of,
    an_accepted_price,
    priced_at,
    the_bill_priced_at,
)

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
LATER = datetime(2026, 12, 2, 9, 30, tzinfo=UTC)
HOUSEHOLD = "household-smiths"
MEMBER = "member-alex"
SAM = "member-sam"
CHECKING = "account-checking"
TRANSACTION = "transaction-1"


def a_bill(*, id: str = "bill-1", expected_amount_minor: int = -1599) -> Bill:
    """A bill made by hand, expecting what a member told it to expect (`BIL-R13`)."""
    return bill_added_by_hand(
        id=id,
        household_id=HOUSEHOLD,
        member_id=MEMBER,
        now=NOW,
        description="GYM",
        expected_amount_minor=expected_amount_minor,
        cadence=None,
        next_due_date=date(2026, 12, 6),
        account_id=CHECKING,
        amount_tolerance_percent=DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    )


def an_entry(*, new_amount_minor: int = -1800) -> PriceChange:
    """The entry `BIL-S33` records: a bill of -1599 and a payment of -1800 tied to it by hand."""
    return a_price_change_of(
        a_bill(),
        id="price-1",
        transaction_id=TRANSACTION,
        new_amount_minor=new_amount_minor,
        changed_on=date(2026, 12, 6),
        now=NOW,
    )


def an_occurrence(*, due_date: date = date(2026, 12, 6), paid: str | None = None) -> Occurrence:
    """One date of the bill, as the table holds it."""
    return Occurrence(
        id=f"occurrence-{due_date.isoformat()}",
        bill_id="bill-1",
        due_date=due_date,
        expected_amount_minor=-1599,
        paid_transaction_id=paid,
        skipped_at=None,
        skipped_by_member_id=None,
        created_at=NOW,
    )


def test_BIL_R34_an_entry_holds_the_old_amount_the_new_one_the_day_and_the_transaction() -> None:
    """`BIL-R34`: the four facts the requirement names, and the bill they are about.

    The old amount is the bill's own expected amount rather than a reading of anything else: the
    entry is a record of a *price*, and `BIL-R35` is what makes the new one the bill's. The day is
    the transaction's posted date — the day the new price was paid — and the entry arrives
    unaccepted, because accepting it is a member's second act (`BIL-R35`).
    """
    entry = an_entry()
    assert entry.bill_id == "bill-1"
    assert entry.household_id == HOUSEHOLD
    assert (entry.previous_amount_minor, entry.new_amount_minor) == (-1599, -1800)
    assert entry.changed_on == date(2026, 12, 6)
    assert entry.transaction_id == TRANSACTION
    assert entry.recorded_at == NOW
    assert not entry.is_accepted
    assert (entry.accepted_at, entry.accepted_by_member_id) == (None, None)


def test_BIL_R35_accepting_an_entry_writes_the_member_and_the_instant_on_it() -> None:
    """`BIL-R35`: "which SHALL be recorded" is the member and the moment, on the entry itself.

    Nothing else about the entry moves: the amounts, the day and the transaction are the record of
    what happened, and the acceptance is the record of what a member did about it.
    """
    accepted = an_accepted_price(an_entry(), member_id=SAM, now=LATER)
    assert accepted.is_accepted
    assert (accepted.accepted_at, accepted.accepted_by_member_id) == (LATER, SAM)
    assert (accepted.previous_amount_minor, accepted.new_amount_minor) == (-1599, -1800)
    assert (accepted.changed_on, accepted.transaction_id) == (date(2026, 12, 6), TRANSACTION)


def test_BIL_R35_a_price_is_accepted_once() -> None:
    """`BIL-R35`: accepting an entry that is accepted already is refused rather than repeated.

    Slice 5.2's own refusal, in the shape `DismissalAlreadyRestored` and `BillAlreadyPaused` have:
    accepting is one act, and a second would either move the instant of one a member already made or
    record an act that changed nothing (`BIL-R38`).
    """
    accepted = an_accepted_price(an_entry(), member_id=SAM, now=LATER)
    with pytest.raises(PriceAlreadyAccepted):
        an_accepted_price(accepted, member_id=MEMBER, now=NOW)


def test_BIL_R35_the_bill_expects_the_accepted_amount_and_nothing_else_moves() -> None:
    """`BIL-R35`: "the bill's new expected amount", and every other fact of `BIL-R10` stays.

    `BIL-R34`'s "Spendle SHALL NOT change the expected amount on its own" is the other side of this:
    the only act that moves a bill's expectation is a member accepting an entry, and the bill's
    description, cadence, next due date, account, tolerance and state are not a price's business.
    """
    bill = a_bill()
    held = an_accepted_price(an_entry(), member_id=SAM, now=LATER)
    priced = the_bill_priced_at(bill, held)
    assert priced.expected_amount_minor == -1800
    assert (
        priced.id,
        priced.household_id,
        priced.description,
        priced.kind,
        priced.cadence,
        priced.next_due_date,
        priced.account_id,
        priced.category_id,
        priced.match_text,
        priced.amount_tolerance_percent,
        priced.state,
        priced.candidate_id,
        priced.created_at,
        priced.created_by_member_id,
    ) == (
        bill.id,
        bill.household_id,
        bill.description,
        bill.kind,
        bill.cadence,
        bill.next_due_date,
        bill.account_id,
        bill.category_id,
        bill.match_text,
        bill.amount_tolerance_percent,
        bill.state,
        bill.candidate_id,
        bill.created_at,
        bill.created_by_member_id,
    )


def test_BIL_R35_a_row_the_accepted_price_reaches_expects_it_and_nothing_else_moves() -> None:
    """`BIL-R35`: one row of the bill, expecting the new amount — the amount is the only fact.

    The row's date, the instant it was written and the marks a member has put on it — a payment, a
    skip — are the row's; what a price changes is what the bill expects of it, which is the write
    `BIL-R28`'s "matching SHALL NEVER change ... amount" leaves to a member's act like this one.
    """
    paid = an_occurrence(paid=TRANSACTION)
    priced = priced_at(paid, amount_minor=-1800)
    assert priced.expected_amount_minor == -1800
    assert priced == Occurrence(
        id=paid.id,
        bill_id=paid.bill_id,
        due_date=paid.due_date,
        expected_amount_minor=-1800,
        paid_transaction_id=TRANSACTION,
        skipped_at=None,
        skipped_by_member_id=None,
        created_at=paid.created_at,
    )
