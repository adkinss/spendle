"""Two rows of two accounts as one transfer: `ACC-R27` to `ACC-R30`.

`ACC-R27` makes a transfer a link between two transactions of two different accounts of the
household, and makes the link one-to-one: neither row may take part in a second link. The rule has
two halves here, and the difference between them is what a caller already knows.
`require_two_accounts` is the pair's own fact — two accounts, so the money moved between them rather
than inside one — and `require_no_existing_link` is the row's: a row that is an end of a link takes
no second one, which the row itself says through `Transaction.transfer_link_id`, the fact every read
hands over with the row. `new_link` builds the link once both pass, and holds the two ids and the
instant and nothing else.

`ACC-R30`'s suggestion is a read and never a write, which is what "never linked on its own" means.
`are_a_transfer_pair` is the three conditions — the amounts are exact opposites, the accounts
differ, the dates are within `TRANSFER_SUGGESTION_DAYS` of each other — and `suggestions` is the
pair finder over the rows a viewer may read, with the pairs a member has dismissed left out. A row
already in a transfer is offered nothing, and a row whose delete is in force is not offered at all:
the read that hands these rows over leaves deleted rows out already, and the filter here states the
same rule where the arithmetic is.

`ACC-R29`'s removal needs nothing of its own, because what a link is, is a row. Reaching the right
row is what `Transaction.transfer_link_id` is for: a reader of a linked row is told which link it is
an end of, and that is what a member removes.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime

from spendle.accounts.domain.errors import (
    TransactionAlreadyLinked,
    TransactionInTransfer,
    TransferNeedsTwoAccounts,
)
from spendle.accounts.domain.transactions import Transaction
from spendle.shared.domain.errors import InvalidPageNumber
from spendle.shared.domain.pagination import parse_page_size

#: `ACC-R30`: the amounts are exact opposites and the two dates are within three days of each other.
TRANSFER_SUGGESTION_DAYS = 3


@dataclass(frozen=True)
class TransferLink:
    """`ACC-R27`: one link, as the schema holds one — two transaction ids and the instant."""

    id: str
    transaction_a_id: str
    transaction_b_id: str
    created_at: datetime

    @property
    def transaction_ids(self) -> frozenset[str]:
        """The pair, whose two ends are equal halves of one link however it was written down."""
        return frozenset({self.transaction_a_id, self.transaction_b_id})

    def touches(self, transaction_id: str) -> bool:
        """Whether this link is an end of that row, by either end (`ACC-R08`)."""
        return transaction_id in self.transaction_ids

    def other_end(self, transaction_id: str) -> str | None:
        """The row at the other end of this link, or nothing when this link does not hold one."""
        if transaction_id == self.transaction_a_id:
            return self.transaction_b_id
        if transaction_id == self.transaction_b_id:
            return self.transaction_a_id
        return None


@dataclass(frozen=True)
class TransferDismissal:
    """`ACC-R30`: the pair a member judged not to be a transfer, and who judged it and when."""

    id: str
    transaction_a_id: str
    transaction_b_id: str
    dismissed_by_member_id: str
    dismissed_at: datetime

    @property
    def transaction_ids(self) -> frozenset[str]:
        """The pair this dismissal is about, either way round."""
        return frozenset({self.transaction_a_id, self.transaction_b_id})


@dataclass(frozen=True)
class TransferSuggestion:
    """`ACC-R30`: one pair to offer a member, with the earlier row named first.

    The order is a fact about the suggestion rather than about the two rows: a read that hands the
    same pair over twice names it the same way both times, so nothing downstream has to guess which
    of two equal halves is "a" and which is "b".
    """

    transaction_a: Transaction
    transaction_b: Transaction

    @property
    def transactions(self) -> tuple[Transaction, Transaction]:
        """Both rows, in the order this suggestion names them."""
        return (self.transaction_a, self.transaction_b)

    @property
    def transaction_ids(self) -> frozenset[str]:
        """The pair, either way round."""
        return frozenset({self.transaction_a.id, self.transaction_b.id})


def require_two_accounts(first: Transaction, second: Transaction) -> None:
    """`ACC-R27`: two transactions of two different accounts, and no other pair.

    Two rows of one account are not a transfer, whatever their amounts: the money did not move
    between two accounts, it is in one place twice. The refusal names the second field because a
    request carries two and a form has to know which one to put a member back to.
    """
    if first.account_id == second.account_id:
        raise TransferNeedsTwoAccounts()


def require_no_existing_link(first: Transaction, second: Transaction) -> None:
    """`ACC-R27`, `ACC-R73`, `ACC-S26`, `ACC-S78`: the one-to-one half of a link's rules.

    Neither row may already be an end of a link — and since 2026-12-12 that is a link of *either*
    kind (`ACC-R73`, `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, D67),
    so a row that is the funding of a paid-through pair is refused a transfer and the other way
    round.
    The row says this itself: `transfer_link_id` and `paid_through` are the links a read handed over
    with the row, so a row read straight out of the table carries them and no second lookup is
    needed. The schema holds the same rule as a deferred constraint trigger over both link tables,
    which is what answers a race this read cannot see (`spendle.accounts.adapters.transfers`).
    """
    for row in (first, second):
        if row.is_in_transfer:
            raise TransactionAlreadyLinked("transfer")
        if row.is_in_paid_through_pair:
            raise TransactionAlreadyLinked("paid-through pair")


def require_not_linked(row: Transaction) -> Transaction:
    """`ACC-R29`, `ACC-R75`, `ACC-R08`'s shape: a row that is an end of a link is not deleted yet.

    The link is the thing that holds the two rows together, and it is removed by its own act. A row
    whose delete went through first would leave a link that no list shows and no balance counts,
    while `ACC-R08` still refused the account's archive because of it — a link a member could then
    neither see nor remove. So the order is the link's removal and then the delete.

    One rule for both kinds, which is what `ACC-R75` says: a transfer's link (`ACC-R29`) and a
    paid-through pair (`ACC-R72`) both stand until a member removes them. The name says *linked*
    rather than *in a transfer* since 2026-12-12 for that reason
    (`docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, D67).
    """
    if row.is_in_transfer:
        raise TransactionInTransfer("transfer")
    if row.is_in_paid_through_pair:
        raise TransactionInTransfer("paid-through pair")
    return row


def new_link(*, id: str, first: Transaction, second: Transaction, now: datetime) -> TransferLink:
    """`ACC-R27`: the link over two rows that have passed the pair's rules."""
    return TransferLink(
        id=id,
        transaction_a_id=first.id,
        transaction_b_id=second.id,
        created_at=now,
    )


def new_dismissal(
    *,
    id: str,
    first: Transaction,
    second: Transaction,
    by_member_id: str,
    now: datetime,
) -> TransferDismissal:
    """`ACC-R30`: one member's answer about one pair, and the instant they gave it."""
    return TransferDismissal(
        id=id,
        transaction_a_id=first.id,
        transaction_b_id=second.id,
        dismissed_by_member_id=by_member_id,
        dismissed_at=now,
    )


def are_a_transfer_pair(first: Transaction, second: Transaction) -> bool:
    """`ACC-R30`: whether these two rows are what a transfer suggestion is made of.

    Three conditions, all of them the spec's own words: the amounts are the exact opposite of each
    other, the two rows are in different accounts, and their dates are within
    `TRANSFER_SUGGESTION_DAYS` days of each other, either way round. Nothing else is read — not the
    description, not the origin — because `ACC-R30` names these three and a fourth would be a rule
    the spec does not have.
    """
    if first.account_id == second.account_id:
        return False
    if first.amount.minor_units != -second.amount.minor_units:
        return False
    return abs((first.posted_date - second.posted_date).days) <= TRANSFER_SUGGESTION_DAYS


def suggestions(
    rows: Iterable[Transaction], *, dismissed: Collection[frozenset[str]]
) -> list[TransferSuggestion]:
    """`ACC-R30`: every pair of these rows worth offering a member, in one order every read.

    A row already in a transfer is out, because the link is one-to-one and the member has answered
    for it already; a pair a member has dismissed is out, because a dismissal is their answer too.
    The list is ordered with the most recent pair first — the pair's earlier day, then the two ids —
    which is `ACC-R57`'s order: two reads of the same rows are the same list, a page is only ever a
    slice of that list, and the pair a suggestion names is the same pair both times.
    """
    offered = [row for row in rows if not row.is_deleted and not row.is_in_transfer]
    found = [
        _suggestion_over(first, second)
        for position, first in enumerate(offered)
        for second in offered[position + 1 :]
        if are_a_transfer_pair(first, second) and frozenset({first.id, second.id}) not in dismissed
    ]
    return sorted(
        found,
        key=lambda one: (
            one.transaction_a.posted_date,
            one.transaction_a.id,
            one.transaction_b.posted_date,
            one.transaction_b.id,
        ),
        reverse=True,
    )


def _suggestion_over(first: Transaction, second: Transaction) -> TransferSuggestion:
    """`ACC-R30`: the pair with the earlier row named first, the two dates deciding."""
    if (first.posted_date, first.id) > (second.posted_date, second.id):
        first, second = second, first
    return TransferSuggestion(transaction_a=first, transaction_b=second)


#: `ACC-R57` with `ACC-S58` — the amendments
#: `docs/amendments/002-accounts-transactions-transfer-suggestions-page-size-20.md` (D38) and
#: `docs/amendments/002-accounts-transactions-transfer-suggestions-default-page-size-20.md` (D40):
#: the sizes a suggestions read may ask for (a member's choice of how many pairs to judge at once,
#: now the same five the transaction list offers) and the size it is answered at when it asks for
#: none, which is twenty — D40's "every table that pages opens at twenty", where fifty was.
PAGE_SIZES = (10, 20, 50, 100, 500)
PER_PAGE = 20


@dataclass(frozen=True)
class SuggestionPage:
    """`ACC-R57`: one window of the suggestions, with the total it was cut from.

    `rows` is what this page holds and `pages` is what the total makes of the whole list, which are
    the two a pager shows without reading anything else — the shape `ACC-R35` gives the transaction
    list's own page, said of the pairs instead.
    """

    suggestions: tuple[TransferSuggestion, ...]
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
    """`ACC-R57` with `ACC-R35`: the page a request asked for, counted from one.

    Asking for no page at all is asking for the first, which is what a screen's first load sends; a
    page below the first is refused rather than answered, since it is not a page this read holds.
    """
    if page is None:
        return 1
    if page < 1:
        raise InvalidPageNumber(page)
    return page


def parse_per_page(per_page: int | None) -> int:
    """`ACC-R57`: the size a request asked for, which is one of five, or the read's own default.

    Which five, and which one a request that names none gets, are the suggestions' own numbers — the
    twenty among them since `ACC-S58`
    (`docs/amendments/002-accounts-transactions-transfer-suggestions-page-size-20.md`, D38) — and
    the default is twenty since D40
    (`docs/amendments/002-accounts-transactions-transfer-suggestions-default-page-size-20.md`), the
    member's "every table that pages opens at twenty". The shape of the refusal is the shared one
    (`spendle.shared.domain.pagination`).
    """
    return parse_page_size(per_page, offered=PAGE_SIZES, default=PER_PAGE)


def a_page_of(found: Sequence[TransferSuggestion], *, page: int, per_page: int) -> SuggestionPage:
    """`ACC-R57`: the window `page` of `found` at `per_page`, with the total.

    The window is a slice of the list `suggestions` already ordered, so a page can never repeat a
    pair or skip one: the order is the read's own and a page is only ever part of it.
    """
    start = (page - 1) * per_page
    return SuggestionPage(
        suggestions=tuple(found[start : start + per_page]),
        total=len(found),
        number=page,
        per_page=per_page,
    )
