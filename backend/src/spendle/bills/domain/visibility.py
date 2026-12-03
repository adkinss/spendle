"""Which bills a member may read: `BIL-R36` and `BIL-R37`.

`BIL-R36` says a bill whose account is `PRIVATE` is readable only by the members who may read that
account, and `BIL-R37` says a bill on a shared account is every member's. Which accounts a member
may read is not decided here: that is `ACC-R09` with `ACC-R11`
(`spendle.accounts.domain.visibility`), and this area is handed the ids of the accounts the member
may read (`spendle.bills.application.ports.ReadableAccounts`) rather than deciding it. Two copies of
a visibility rule are two chances to disagree about who may see what, which is why
`spendle.accounts.adapters.scope` is one function, not three.

**A bill with no account is every member's.** `BIL-R10` makes the account optional — a bill a member
tracks without one — and `R36` scopes a bill *whose account is `PRIVATE`*: a bill that sits in no
account sits in no private account, so there is nothing it can be kept from a member by.

**A list says nothing about what it left out.** Another member's private account is simply absent:
no placeholder, no count of what was dropped (`SPD-R12`), which makes the absence silent rather than
informative — and the refusal a named request gets is the one absence gets (`ACC-R12`,
`IDN-R49`), which the acts that read one bill raise rather than this module.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable

from spendle.bills.domain.bills import Bill
from spendle.bills.domain.candidates import StoredCandidate
from spendle.bills.domain.dismissals import Dismissal


def is_readable(bill: Bill, *, readable_account_ids: Collection[str]) -> bool:
    """`BIL-R36`, `BIL-R37`: whether a member who may read these accounts may read this bill.

    The membership is the whole of it: an account among the ids is an account the member may read —
    a shared one, their own private one, or one somebody granted them (`ACC-R09`, `ACC-R11`) — and a
    bill with no account is in no private one to be kept from them.
    """
    return bill.account_id is None or bill.account_id in readable_account_ids


def the_bills_a_member_may_read(
    bills: Iterable[Bill], *, readable_account_ids: Collection[str]
) -> list[Bill]:
    """`BIL-R36`: the bills of a household a member may read, in the order they came in.

    The order is the caller's, because a list of bills is already in the order its read put it in
    (oldest first: `spendle.bills.adapters.bills.all_of_household`), and a filter that sorted would
    be a second opinion about the order of a screen.

    A proposal and a dismissal are scoped by the same two functions below, and by the same ids: this
    is one rule read three times rather than three rules that agree by hand.
    """
    return [bill for bill in bills if is_readable(bill, readable_account_ids=readable_account_ids)]


def is_candidate_readable(
    candidate: StoredCandidate, *, readable_account_ids: Collection[str]
) -> bool:
    """`BIL-R36`: whether a member who may read these accounts may read this proposal.

    A candidate is a bill-to-be (`BIL-R11` makes one into a bill), and `BIL-R01` groups only rows of
    one account — so there is no "no account" case here, which is the one difference from
    `is_readable` for a bill (`BIL-R10` makes a bill's account optional). The membership is the
    whole of it.
    """
    return candidate.account_id in readable_account_ids


def the_candidates_a_member_may_read(
    candidates: Iterable[StoredCandidate], *, readable_account_ids: Collection[str]
) -> list[StoredCandidate]:
    """`BIL-R36`: the proposals of a household a member may read, in the order they came in."""
    return [
        one
        for one in candidates
        if is_candidate_readable(one, readable_account_ids=readable_account_ids)
    ]


def is_dismissal_readable(dismissal: Dismissal, *, readable_account_ids: Collection[str]) -> bool:
    """`BIL-R36`: whether a member may read this dismissal, which names an account like a candidate.

    `BIL-R11` records a dismissal against the merchant, the account and the cadence, so the account
    is the rule's own key and the same membership decides it: a member who may not read the account
    may not read that the household said no to a group on it.
    """
    return dismissal.account_id in readable_account_ids


def the_dismissals_a_member_may_read(
    dismissals: Iterable[Dismissal], *, readable_account_ids: Collection[str]
) -> list[Dismissal]:
    """`BIL-R36`: the dismissals of a household a member may read, in the order they came in."""
    return [
        one
        for one in dismissals
        if is_dismissal_readable(one, readable_account_ids=readable_account_ids)
    ]
