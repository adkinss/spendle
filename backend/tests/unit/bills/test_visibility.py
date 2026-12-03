"""Which bills a member may read: `BIL-R36` and `BIL-R37`, slice 5.6 of `PLAN.md`.

The rule is one line and its edges are the whole of it: a bill whose account a member may not read
is not a bill they may see, and a bill with no account — which `BIL-R10` allows — sits in no private
account and is therefore every member's. Nothing here reads a database: the bills and the ids the
member may read are passed in.

**What is not here is which accounts those ids are.** That is `ACC-R09` with `ACC-R11`, the accounts
area's own rule (`spendle.accounts.domain.visibility`), and this area reads its answer through the
port `spendle.bills.application.ports.ReadableAccounts` rather than deciding it — two copies of a
visibility rule are two chances to disagree about who may see what (`accounts/adapters/scope.py`).
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from spendle.bills.domain.bills import DEFAULT_AMOUNT_TOLERANCE_PERCENT, Bill, bill_added_by_hand
from spendle.bills.domain.visibility import is_readable, the_bills_a_member_may_read

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
HOUSEHOLD = "household-smiths"
MEMBER = "member-alex"
CHECKING = "account-checking"
SAMS_OWN = "account-sams-own"
NO_ACCOUNTS: frozenset[str] = frozenset()


def a_bill(
    *, id: str = "bill-1", description: str = "GYM", account_id: str | None = CHECKING
) -> Bill:
    """A bill made by hand, on one account or on none at all (`BIL-R13`)."""
    return bill_added_by_hand(
        id=id,
        household_id=HOUSEHOLD,
        member_id=MEMBER,
        now=NOW,
        description=description,
        expected_amount_minor=-1599,
        cadence=None,
        next_due_date=date(2026, 12, 5),
        account_id=account_id,
        amount_tolerance_percent=DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    )


def test_BIL_R36_a_bill_on_an_account_the_member_may_not_read_is_not_readable() -> None:
    """`BIL-R36`: the bill's account is what decides, and an account they may not read hides it.

    `BIL-R36` names the `PRIVATE` case and `ACC-R09` with `ACC-R11` is what makes an account one a
    member may not read, so the whole of the rule on this side is membership of the set the accounts
    area answers with: the same bill is readable with its account among them and not readable
    without it, and another member's private account is not among them however senior the reader is.
    """
    bill = a_bill(account_id=SAMS_OWN)
    assert not is_readable(bill, readable_account_ids=NO_ACCOUNTS)
    assert not is_readable(bill, readable_account_ids=frozenset({CHECKING}))
    assert is_readable(bill, readable_account_ids=frozenset({CHECKING, SAMS_OWN}))


def test_BIL_R36_a_bill_with_no_account_is_readable_by_every_member() -> None:
    """`BIL-R10` with `BIL-R36`: a bill without an account belongs to no private account.

    `BIL-R10` makes the account optional — a bill a member tracks without one — and `BIL-R36` scopes
    a bill *whose account is `PRIVATE`*, so a bill with no account is not one any member is kept
    from. This is the reading this slice takes, and it is written where it is decided.
    """
    assert is_readable(a_bill(account_id=None), readable_account_ids=NO_ACCOUNTS)


def test_BIL_R37_the_list_keeps_the_bills_the_member_may_read_in_the_order_they_came_in() -> None:
    """`BIL-R36`, `BIL-R37`: a list is filtered in the order it was read, and says nothing else.

    A shared account is every member's (`ACC-R09`), which is a bill whose account is among the ids;
    another member's private account is not, and it is simply absent — no placeholder, no count of
    what was left out (`SPD-R12`), which is what makes the absence silent rather than informative.
    """
    mine = a_bill(id="bill-1", account_id=CHECKING)
    theirs = a_bill(id="bill-2", description="THEIR GYM", account_id=SAMS_OWN)
    no_account = a_bill(id="bill-3", description="ZOO", account_id=None)

    assert [
        bill.id
        for bill in the_bills_a_member_may_read(
            [mine, theirs, no_account], readable_account_ids=frozenset({CHECKING})
        )
    ] == ["bill-1", "bill-3"]
