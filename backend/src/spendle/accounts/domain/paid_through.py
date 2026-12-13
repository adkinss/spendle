"""A purchase in a wallet and the row that funded it: `ACC-R72` to `ACC-R77`.

`ACC-R72` makes a paid-through link a link between two transactions of two accounts, exactly one of
which is a `WALLET`, with equal amounts — and the two ends of *this* link are not equal halves as a
transfer's are: the row in the `WALLET` account is the **purchase** and the other the **funding**.
The three conditions are `require_a_pair`, each with a refusal of its own because `ACC-R72` asks the
refusal to name the condition it fails, and `are_a_paid_through_pair` is the same three read as a
question by the finder. Which of the two a pair names as its purchase is a fact about the two
*accounts*, so the rules here are handed the type of each account by whoever read the rows — the
accounts are the accounts area's own, and a transaction carries only the account it is in.

`ACC-R73` — a row is an end of one link at most, of either kind — is one rule for both kinds, so it
lives with the transfer's own (`spendle.accounts.domain.transfers`) and is widened there rather than
stated twice. `ACC-R74` is a figure's question and `reporting.py` is where a figure reads it; what
this module hands over for it is `PaidThroughEnd`, which says which of the two ends a row is.

`ACC-R76` is the suggestion: the window of `PAID_THROUGH_SUGGESTION_DAYS` days, the rows never
offered, the dismissal that stops a pair coming back — and `suggestions` is the finder over them,
a read and never a write, which is what "never linked on its own" means. `ACC-R77` is the read's
shape, which is `ACC-R57`'s said of these pairs: one stable order with the most recent pair first,
the same five page sizes, twenty when none is named, and a page that is only ever a slice of it.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from spendle.accounts.domain.accounts import AccountType
from spendle.accounts.domain.errors import (
    PaidThroughAmountsDiffer,
    PaidThroughNeedsAWallet,
    PaidThroughNeedsTwoAccounts,
)
from spendle.accounts.domain.transactions import Transaction
from spendle.shared.domain.errors import InvalidPageNumber
from spendle.shared.domain.pagination import parse_page_size

#: `ACC-R76`: the two dates are within three days of each other, which is `ACC-R30`'s own window.
PAID_THROUGH_SUGGESTION_DAYS = 3


@dataclass(frozen=True)
class PaidThroughEnd:
    """`ACC-R72`, `ACC-R74`: the paid-through link a row is an end of, and which end it is.

    The two ends of this link are not equal halves as a transfer's are — one is the purchase and the
    other the funding (`ACC-R72`) — so a link id on its own would not say what a reader needs: which
    of the two a figure leaves out (`ACC-R74`). One value holds both facts, so neither can be read
    without the other, and a row is handed it by the read that fetched it.
    """

    link_id: str
    is_funding: bool


@dataclass(frozen=True)
class PaidThroughLink:
    """`ACC-R72`: one link, as the schema holds one — the purchase, the funding and the instant."""

    id: str
    purchase_transaction_id: str
    funding_transaction_id: str
    created_at: datetime

    @property
    def transaction_ids(self) -> frozenset[str]:
        """The pair, the two ends of one link whichever way a request wrote it down."""
        return frozenset({self.purchase_transaction_id, self.funding_transaction_id})

    def touches(self, transaction_id: str) -> bool:
        """Whether this link is an end of that row, by either end (`ACC-R08`)."""
        return transaction_id in self.transaction_ids

    def other_end(self, transaction_id: str) -> str | None:
        """The row at the other end of this link, or nothing when this link does not hold one."""
        if transaction_id == self.purchase_transaction_id:
            return self.funding_transaction_id
        if transaction_id == self.funding_transaction_id:
            return self.purchase_transaction_id
        return None

    def end_of(self, transaction_id: str) -> PaidThroughEnd | None:
        """`ACC-R74`: the end this row is — the purchase or the funding — or nothing.

        This is the fact a read hands a row over with (`spendle.accounts.adapters.transactions`),
        because a figure leaves the funding out (`ACC-R74`) and a list marks both ends (`ACC-S79`),
        and neither can tell which is which from the link's id alone.
        """
        if transaction_id == self.purchase_transaction_id:
            return PaidThroughEnd(link_id=self.id, is_funding=False)
        if transaction_id == self.funding_transaction_id:
            return PaidThroughEnd(link_id=self.id, is_funding=True)
        return None


@dataclass(frozen=True)
class PaidThroughPair:
    """`ACC-R79`: one link with both of its ends, as a read of the pair hands them over.

    The two rows travel with the link rather than as a pair of equal halves, because `ACC-R72` makes
    one of them the purchase and the other the funding: a screen says *Paid with Everyday Checking*
    of one and *Paid through PayPal* of the other, and `ACC-R74` leaves only one of the two out of a
    figure. The link travels with them so a read says the instant it was made without a second read.
    """

    link: PaidThroughLink
    purchase: Transaction
    funding: Transaction


@dataclass(frozen=True)
class PaidThroughDismissal:
    """`ACC-R76`: the pair a member judged not to be a purchase paid through a wallet, and who."""

    id: str
    transaction_a_id: str
    transaction_b_id: str
    dismissed_by_member_id: str
    dismissed_at: datetime

    @property
    def transaction_ids(self) -> frozenset[str]:
        """The pair this dismissal is about, either way round.

        A dismissal is about a pair rather than about a purchase and a funding: a member who says
        "not these two" says it about the two rows, and which of them a later read would call the
        purchase is not their answer's business.
        """
        return frozenset({self.transaction_a_id, self.transaction_b_id})


@dataclass(frozen=True)
class PaidThroughSuggestion:
    """`ACC-R76`: one pair to offer a member, with the purchase and the funding each named.

    Not two equal halves as a transfer suggestion's pair are: a screen says *Paid with Everyday
    Checking* of one and *Paid through PayPal* of the other (`ACC-R72`), so which is which travels
    with the suggestion rather than being worked out again by whoever draws it.
    """

    purchase: Transaction
    funding: Transaction

    @property
    def transactions(self) -> tuple[Transaction, Transaction]:
        """Both rows, the purchase first."""
        return (self.purchase, self.funding)

    @property
    def transaction_ids(self) -> frozenset[str]:
        """The pair, either way round."""
        return frozenset({self.purchase.id, self.funding.id})


def require_two_accounts(first: Transaction, second: Transaction) -> None:
    """`ACC-R72`: two transactions of two different accounts, and no other pair.

    Two rows of one account are not a purchase and its funding, whatever their amounts: the wallet
    paid somebody else, and a row beside itself says nothing about that.
    """
    if first.account_id == second.account_id:
        raise PaidThroughNeedsTwoAccounts()


def require_one_wallet(
    first: Transaction, second: Transaction, *, types: Mapping[str, AccountType]
) -> None:
    """`ACC-R72`: exactly one of the two accounts is a wallet — one, and not none or two.

    The types are handed in rather than read from the rows: a transaction carries the account it is
    in and not the account's type, and the type belongs to the accounts area's own record.
    """
    wallets = sum(1 for row in (first, second) if types[row.account_id] is AccountType.WALLET)
    if wallets != 1:
        raise PaidThroughNeedsAWallet()


def require_equal_amounts(first: Transaction, second: Transaction) -> None:
    """`ACC-R72`: the two amounts are equal, sign included, so a refund pair links as a purchase."""
    if first.amount.minor_units != second.amount.minor_units:
        raise PaidThroughAmountsDiffer()


def require_a_pair(
    first: Transaction, second: Transaction, *, types: Mapping[str, AccountType]
) -> None:
    """`ACC-R72`: the three conditions, in the order the requirement names them.

    The order is what makes a refusal readable: a pair of two rows of one account is told about the
    accounts, and only a pair that *is* two accounts is asked about the wallet and the amounts.
    """
    require_two_accounts(first, second)
    require_one_wallet(first, second, types=types)
    require_equal_amounts(first, second)


def the_purchase_and_the_funding(
    first: Transaction, second: Transaction, *, types: Mapping[str, AccountType]
) -> tuple[Transaction, Transaction]:
    """`ACC-R72`: which of these two rows is the purchase, and which is the funding.

    The wallet's row is the purchase, whatever order a request or a read handed the two over in.
    The pair is assumed to have passed `require_a_pair`, which is what makes the question
    answerable: exactly one of the two accounts is a wallet.
    """
    if types[first.account_id] is AccountType.WALLET:
        return first, second
    return second, first


def new_link(
    *,
    id: str,
    purchase: Transaction,
    funding: Transaction,
    now: datetime,
) -> PaidThroughLink:
    """`ACC-R72`: the link over two rows that have passed the pair's rules."""
    return PaidThroughLink(
        id=id,
        purchase_transaction_id=purchase.id,
        funding_transaction_id=funding.id,
        created_at=now,
    )


def new_dismissal(
    *,
    id: str,
    first: Transaction,
    second: Transaction,
    by_member_id: str,
    now: datetime,
) -> PaidThroughDismissal:
    """`ACC-R76`: one member's answer about one pair, and the instant they gave it."""
    return PaidThroughDismissal(
        id=id,
        transaction_a_id=first.id,
        transaction_b_id=second.id,
        dismissed_by_member_id=by_member_id,
        dismissed_at=now,
    )


def are_a_paid_through_pair(
    first: Transaction, second: Transaction, *, types: Mapping[str, AccountType]
) -> bool:
    """`ACC-R72`, `ACC-R76`: whether these two rows are what a suggestion is made of.

    The same three conditions `require_a_pair` refuses on, read as a question by the finder. The
    window of `ACC-R76` is not one of them: two rows that are a pair are a pair whenever they are
    linked, and the three days decide only whether Spendle offers them.
    """
    if first.account_id == second.account_id:
        return False
    wallets = sum(1 for row in (first, second) if types[row.account_id] is AccountType.WALLET)
    if wallets != 1:
        return False
    return first.amount.minor_units == second.amount.minor_units


def are_within_the_window(first: Transaction, second: Transaction) -> bool:
    """`ACC-R76`: whether the two dates are within `PAID_THROUGH_SUGGESTION_DAYS` days, either way.

    A condition of the *suggestion* rather than of the pair: two rows meet `ACC-R72` whenever they
    are linked, and the three days decide only whether Spendle offers them — the same window a
    transfer suggestion has (`ACC-R30`), because a wallet often records a purchase on the day it is
    made and the bank a day or two later.
    """
    return abs((first.posted_date - second.posted_date).days) <= PAID_THROUGH_SUGGESTION_DAYS


def suggestions(
    rows: Iterable[Transaction],
    *,
    types: Mapping[str, AccountType],
    dismissed: Collection[frozenset[str]],
) -> list[PaidThroughSuggestion]:
    """`ACC-R76`: every pair of these rows worth offering a member, in one order every read.

    A row already an end of a link of either kind is out, because the link is one-to-one and the
    member has answered for it already (`ACC-R73`); a row whose delete is in force is out, and so is
    a pair a member has dismissed, because a dismissal is their answer too. The list is ordered with
    the most recent pair first — the purchase's day, then its id, then the funding's — which is
    `ACC-R77`'s order: two reads of the same rows are the same list, a page is only ever a slice of
    it, and the pair a suggestion names is the same pair both times.
    """
    offered = [row for row in rows if not row.is_deleted and not row.is_linked]
    found = [
        _suggestion_over(first, second, types=types)
        for position, first in enumerate(offered)
        for second in offered[position + 1 :]
        if are_a_paid_through_pair(first, second, types=types)
        and are_within_the_window(first, second)
        and frozenset({first.id, second.id}) not in dismissed
    ]
    return sorted(
        found,
        key=lambda one: (
            one.purchase.posted_date,
            one.purchase.id,
            one.funding.posted_date,
            one.funding.id,
        ),
        reverse=True,
    )


def _suggestion_over(
    first: Transaction, second: Transaction, *, types: Mapping[str, AccountType]
) -> PaidThroughSuggestion:
    """`ACC-R72`: the pair with the wallet's row named as the purchase."""
    purchase, funding = the_purchase_and_the_funding(first, second, types=types)
    return PaidThroughSuggestion(purchase=purchase, funding=funding)


#: `ACC-R77` with `ACC-R57`: the sizes a suggestions read may ask for, and the size it is answered
#: at when it asks for none. The requirement states both for these pairs as it states them for the
#: transfers', so they are stated here rather than imported: a change to the transfer's own numbers
#: would otherwise move these without `ACC-R77` being restated, which is a change no amendment made.
PAGE_SIZES = (10, 20, 50, 100, 500)
PER_PAGE = 20


@dataclass(frozen=True)
class PaidThroughPage:
    """`ACC-R77`: one window of the suggestions, with the total it was cut from.

    `suggestions` is what this page holds and `pages` is what the total makes of the whole list,
    which are the two a pager shows without reading anything else — the shape `ACC-R35` gives the
    transaction list's own page, said of the pairs instead.
    """

    suggestions: tuple[PaidThroughSuggestion, ...]
    total: int
    number: int
    per_page: int

    @property
    def rows(self) -> int:
        """How many pairs this page actually holds (`ACC-R35`'s fact for the last page)."""
        return len(self.suggestions)

    @property
    def pages(self) -> int:
        """How many pages the whole list takes, which is none when nothing is offered."""
        if self.total <= 0:
            return 0
        return (self.total + self.per_page - 1) // self.per_page


def parse_page(page: int | None) -> int:
    """`ACC-R77` with `ACC-R35`: the page a request asked for, counted from one.

    Asking for no page at all is asking for the first, which is what a screen's first load sends; a
    page below the first is refused rather than answered, since it is not a page this read holds.
    """
    if page is None:
        return 1
    if page < 1:
        raise InvalidPageNumber(page)
    return page


def parse_per_page(per_page: int | None) -> int:
    """`ACC-R77`: the size a request asked for, which is one of five, or the read's own default."""
    return parse_page_size(per_page, offered=PAGE_SIZES, default=PER_PAGE)


def a_page_of(
    found: Sequence[PaidThroughSuggestion], *, page: int, per_page: int
) -> PaidThroughPage:
    """`ACC-R77`: the window `page` of `found` at `per_page`, with the total.

    The window is a slice of the list `suggestions` already ordered, so a page can never repeat a
    pair or skip one: the order is the read's own and a page is only ever part of it.
    """
    start = (page - 1) * per_page
    return PaidThroughPage(
        suggestions=tuple(found[start : start + per_page]),
        total=len(found),
        number=page,
        per_page=per_page,
    )
