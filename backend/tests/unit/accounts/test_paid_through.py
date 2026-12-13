"""A purchase paid through a wallet, and the pair that suggests one: `ACC-R72`-`R77`.

`ACC-R72` makes a paid-through link a link between two rows, and the two ends of *this* link are not
equal halves as a transfer's are: the row in the `WALLET` account is the **purchase** and the other
is the **funding**, so everything here names them. `require_a_pair` holds the three conditions, each
with a refusal of its own, because `ACC-R72` asks the refusal to name the condition it fails, and
`are_a_paid_through_pair` is the same three read as a question by the finder.

`ACC-R73` — a row is an end of one link at most, of either kind — is not stated here: it is one rule
for both kinds and it lives with the transfer's own (`spendle.accounts.domain.transfers`), widened
by this amendment to read the paid-through end as well. What is here is `ACC-R76`'s window and its
exclusions and `ACC-R77`'s order, which is what `suggestions` is.

`ACC-R74` is not here either: whether the funding counts toward a figure is a figure's question, and
`reporting.py` is where a figure reads it.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from spendle.accounts.domain.accounts import AccountType
from spendle.accounts.domain.errors import (
    PaidThroughAmountsDiffer,
    PaidThroughNeedsAWallet,
    PaidThroughNeedsTwoAccounts,
    TransactionAlreadyLinked,
)
from spendle.accounts.domain.paid_through import (
    PAGE_SIZES,
    PAID_THROUGH_SUGGESTION_DAYS,
    PER_PAGE,
    PaidThroughEnd,
    a_page_of,
    are_a_paid_through_pair,
    new_dismissal,
    new_link,
    parse_page,
    parse_per_page,
    require_a_pair,
    suggestions,
    the_purchase_and_the_funding,
)
from spendle.accounts.domain.transactions import Transaction
from spendle.accounts.domain.transfers import require_no_existing_link
from spendle.shared.domain.errors import InvalidPageNumber, UnknownPageSize
from spendle.shared.domain.money import Money
from tests.support.accounts import CREATED_AT, transaction

WALLET = "account-paypal"
CHECKING = "account-checking"
CARD = "account-card"
#: `ACC-S81`'s two days: the purchase in the wallet on the fourth, the funding on the second.
BOUGHT_ON = date(2026, 11, 4)
FUNDED_ON = date(2026, 11, 2)
#: `ACC-S81`'s amount, and the type of each account as the pair's own rule reads it.
A_PURCHASE = -4299
TYPES = {
    WALLET: AccountType.WALLET,
    CHECKING: AccountType.CHECKING,
    CARD: AccountType.CREDIT_CARD,
}


def a_row(
    *,
    id: str,
    account_id: str,
    amount_minor: int,
    posted_date: date = BOUGHT_ON,
    description: str = "PAYPAL *COFFEE CO",
    transfer_link_id: str | None = None,
    paid_through: PaidThroughEnd | None = None,
    deleted_at: datetime | None = None,
) -> Transaction:
    """One row of a pair: an amount in minor units, its account, its day, and its links."""
    return transaction(
        id=id,
        account_id=account_id,
        amount=Money.from_minor(amount_minor),
        posted_date=posted_date,
        description=description,
        transfer_link_id=transfer_link_id,
        paid_through=paid_through,
        deleted_at=deleted_at,
    )


def the_pair(
    *, days_apart: int = 2, amount_minor: int = A_PURCHASE
) -> tuple[Transaction, Transaction]:
    """`ACC-S81`'s pair: a purchase in the wallet and the card row that paid for it."""
    return (
        a_row(id="transaction-purchase", account_id=WALLET, amount_minor=amount_minor),
        a_row(
            id="transaction-funding",
            account_id=CARD,
            amount_minor=amount_minor,
            posted_date=BOUGHT_ON - timedelta(days=days_apart),
            description="PAYPAL *INST XFER",
        ),
    )


def test_ACC_R72_the_purchase_is_the_wallet_row_and_the_funding_is_the_other() -> None:
    """`ACC-R72`, `ACC-S81`: the three conditions hold, and each end is named for what it is."""
    purchase, funding = the_pair()

    require_a_pair(purchase, funding, types=TYPES)
    named = the_purchase_and_the_funding(purchase, funding, types=TYPES)

    assert named == (purchase, funding)
    assert named[0].account_id == WALLET
    # Whichever of the two a request or a read hands over first, the purchase is the wallet's row.
    assert the_purchase_and_the_funding(funding, purchase, types=TYPES) == (purchase, funding)
    assert are_a_paid_through_pair(funding, purchase, types=TYPES) is True


def test_ACC_R72_the_link_holds_the_purchase_the_funding_and_says_which_end_a_row_is() -> None:
    """`ACC-R72`, `ACC-R73`: the link's own row, and the end a read hands a row over with."""
    purchase, funding = the_pair()
    link = new_link(id="link-1", purchase=purchase, funding=funding, now=CREATED_AT)

    assert link.id == "link-1"
    assert link.created_at == CREATED_AT
    assert link.purchase_transaction_id == "transaction-purchase"
    assert link.funding_transaction_id == "transaction-funding"
    assert link.transaction_ids == {"transaction-purchase", "transaction-funding"}
    assert link.touches("transaction-funding") is True
    assert link.touches("transaction-elsewhere") is False
    assert link.other_end("transaction-purchase") == "transaction-funding"
    assert link.other_end("transaction-elsewhere") is None

    # The purchase is the wallet's row and the funding is the other, as a read hands them over.
    assert link.end_of("transaction-purchase") == PaidThroughEnd(link_id="link-1", is_funding=False)
    assert link.end_of("transaction-funding") == PaidThroughEnd(link_id="link-1", is_funding=True)
    assert link.end_of("transaction-elsewhere") is None
    assert purchase.is_the_funding is False
    assert funding.is_the_funding is False, "a row nobody asked about funds nothing"


def test_ACC_R72_two_rows_of_one_account_are_not_a_pair() -> None:
    """`ACC-R72`: the two are in different accounts, so one account's two rows are not a pair."""
    mine = a_row(id="transaction-1", account_id=WALLET, amount_minor=-500)
    also_mine = a_row(id="transaction-2", account_id=WALLET, amount_minor=-500)

    with pytest.raises(PaidThroughNeedsTwoAccounts) as refused:
        require_a_pair(mine, also_mine, types=TYPES)

    assert refused.value.code == "paid_through_needs_two_accounts"
    assert refused.value.field == "transaction_b_id"
    assert are_a_paid_through_pair(mine, also_mine, types=TYPES) is False


def test_ACC_S77_two_rows_of_two_plain_accounts_are_refused_naming_the_wallet_condition() -> None:
    """`ACC-S77`, `ACC-R72`: neither is a wallet, so the refusal is the wallet's own condition.

    Two wallets are the same refusal: `ACC-R72` asks for *exactly* one of the two accounts to be a
    wallet, and a pair of two wallets breaks that as plainly as a pair of none.
    """
    checking = a_row(id="transaction-1", account_id=CHECKING, amount_minor=-2500)
    card = a_row(id="transaction-2", account_id=CARD, amount_minor=-2500)
    another_wallet = a_row(
        id="transaction-3", account_id="account-venmo", amount_minor=-2500, posted_date=FUNDED_ON
    )
    the_wallet = a_row(id="transaction-4", account_id=WALLET, amount_minor=-2500)
    types = {**TYPES, "account-venmo": AccountType.WALLET}

    for first, second in ((checking, card), (another_wallet, the_wallet)):
        with pytest.raises(PaidThroughNeedsAWallet) as refused:
            require_a_pair(first, second, types=types)

        assert refused.value.code == "paid_through_needs_a_wallet"
        assert are_a_paid_through_pair(first, second, types=types) is False


def test_ACC_S77_amounts_that_are_not_equal_are_refused_naming_the_amount_condition() -> None:
    """`ACC-S77`, `ACC-R72`: the amounts are equal sign included, so a cent out is not a pair."""
    purchase = a_row(id="transaction-purchase", account_id=WALLET, amount_minor=-2500)
    opposite = a_row(id="transaction-funding", account_id=CHECKING, amount_minor=2500)
    a_cent_out = a_row(
        id="transaction-funding", account_id=CHECKING, amount_minor=-2499, posted_date=FUNDED_ON
    )

    for funding in (opposite, a_cent_out):
        with pytest.raises(PaidThroughAmountsDiffer) as refused:
            require_a_pair(purchase, funding, types=TYPES)

        assert refused.value.code == "paid_through_amounts_differ"
        assert are_a_paid_through_pair(purchase, funding, types=TYPES) is False


def test_ACC_R72_a_refund_pair_links_the_same_way_as_a_purchase() -> None:
    """`ACC-R72`: "the same amount with the same sign", so two credits pair as two debits do."""
    refunded = a_row(id="transaction-refund", account_id=WALLET, amount_minor=4299)
    returned = a_row(
        id="transaction-returned", account_id=CHECKING, amount_minor=4299, posted_date=FUNDED_ON
    )

    require_a_pair(refunded, returned, types=TYPES)

    assert are_a_paid_through_pair(refunded, returned, types=TYPES) is True


def test_ACC_S78_a_row_that_is_an_end_of_a_transfer_takes_no_paid_through_link() -> None:
    """`ACC-S78`, `ACC-R73`: the one-link rule, read from the transfer's end of the pair."""
    purchase = a_row(
        id="transaction-purchase",
        account_id=WALLET,
        amount_minor=-2500,
        transfer_link_id="link-1",
    )
    funding = a_row(id="transaction-funding", account_id=CHECKING, amount_minor=-2500)

    with pytest.raises(TransactionAlreadyLinked) as refused:
        require_no_existing_link(purchase, funding)

    assert refused.value.code == "transaction_already_linked"
    assert purchase.is_linked is True


def test_ACC_S78_a_row_that_is_the_funding_of_a_pair_takes_no_transfer_link() -> None:
    """`ACC-S78`, `ACC-R73`: the same rule from the other end — a funding is not free either."""
    funding = a_row(
        id="transaction-funding",
        account_id=CHECKING,
        amount_minor=-2500,
        paid_through=PaidThroughEnd(link_id="link-1", is_funding=True),
    )
    purchase = a_row(id="transaction-purchase", account_id=WALLET, amount_minor=-2500)

    with pytest.raises(TransactionAlreadyLinked):
        require_no_existing_link(funding, purchase)

    assert funding.is_in_paid_through_pair is True
    assert funding.is_the_funding is True


def test_ACC_R76_a_pair_within_three_days_is_offered_and_the_fourth_day_is_out() -> None:
    """`ACC-R76`: "within 3 days of each other", either way round, and the fourth day is out."""
    on_the_third = suggestions(list(the_pair(days_apart=3)), types=TYPES, dismissed=set())
    on_the_fourth = suggestions(list(the_pair(days_apart=4)), types=TYPES, dismissed=set())
    backwards = the_pair(days_apart=3)
    swapped = suggestions(list(reversed(backwards)), types=TYPES, dismissed=set())

    assert PAID_THROUGH_SUGGESTION_DAYS == 3
    assert len(on_the_third) == 1
    assert on_the_fourth == []
    assert len(swapped) == 1, "the pair is one pair whichever of the two comes first"


def test_ACC_S81_a_pair_five_days_apart_is_not_offered() -> None:
    """`ACC-S81`: the same two rows five days apart are no suggestion at all."""
    assert suggestions(list(the_pair(days_apart=5)), types=TYPES, dismissed=set()) == []


def test_ACC_S81_a_suggested_pair_names_the_purchase_and_the_funding_and_links_nothing() -> None:
    """`ACC-S81`, `ACC-R76`: one pair, each end said for what it is, nothing linked by the read."""
    purchase, funding = the_pair()

    found = suggestions([purchase, funding], types=TYPES, dismissed=set())

    assert len(found) == 1
    assert found[0].purchase.id == "transaction-purchase"
    assert found[0].purchase.account_id == WALLET
    assert found[0].funding.id == "transaction-funding"
    assert found[0].funding.account_id == CARD
    assert found[0].transaction_ids == {"transaction-purchase", "transaction-funding"}
    assert purchase.is_linked is False, "a suggestion is a read, and it links nothing (`ACC-R30`)"
    assert funding.is_linked is False


def test_ACC_R76_a_pair_a_member_dismissed_is_not_offered_again() -> None:
    """`ACC-R76`: a dismissal is stored, so the pair is not offered a second time."""
    purchase, funding = the_pair()
    dismissal = new_dismissal(
        id="dismissal-1",
        first=funding,
        second=purchase,
        by_member_id="member-sam",
        now=CREATED_AT,
    )

    assert dismissal.transaction_ids == {"transaction-purchase", "transaction-funding"}
    assert dismissal.dismissed_by_member_id == "member-sam"
    assert dismissal.dismissed_at == CREATED_AT
    dismissed = {dismissal.transaction_ids}
    assert suggestions([purchase, funding], types=TYPES, dismissed=dismissed) == []


def test_ACC_R76_a_row_in_a_link_of_either_kind_and_a_deleted_row_are_not_offered() -> None:
    """`ACC-R76`: a row in a link of either kind, and a deleted row, are not offered a pair."""
    _purchase, funding = the_pair()
    in_a_transfer = a_row(
        id="transaction-in-a-transfer",
        account_id=WALLET,
        amount_minor=A_PURCHASE,
        transfer_link_id="link-1",
    )
    in_a_pair = a_row(
        id="transaction-in-a-pair",
        account_id=WALLET,
        amount_minor=A_PURCHASE,
        paid_through=PaidThroughEnd(link_id="link-2", is_funding=False),
    )
    deleted = a_row(
        id="transaction-deleted",
        account_id=WALLET,
        amount_minor=A_PURCHASE,
        deleted_at=CREATED_AT,
    )

    for row in (in_a_transfer, in_a_pair, deleted):
        offered = suggestions([row, funding], types=TYPES, dismissed=set())
        assert offered == [], f"{row.id} was offered a pair, and it is not one to offer"


def test_ACC_R77_the_suggestions_page_like_the_transfers_do() -> None:
    """`ACC-R77`: the five sizes, twenty when none is named, and a page counted from one."""
    assert PAGE_SIZES == (10, 20, 50, 100, 500)
    assert PER_PAGE == 20
    assert parse_per_page(None) == 20
    assert parse_per_page(50) == 50
    assert parse_page(None) == 1
    assert parse_page(3) == 3

    with pytest.raises(UnknownPageSize) as refused:
        parse_per_page(25)
    assert refused.value.code == "unknown_page_size"
    with pytest.raises(InvalidPageNumber):
        parse_page(0)


def test_ACC_R77_the_most_recent_pair_is_first_and_a_page_is_a_slice_of_that_one_order() -> None:
    """`ACC-R77`: one stable order, most recent first, and a page is only ever part of it."""
    oldest = a_row(
        id="transaction-oldest",
        account_id=WALLET,
        amount_minor=-1000,
        posted_date=date(2026, 10, 1),
    )
    oldest_funding = a_row(
        id="transaction-oldest-funding",
        account_id=CARD,
        amount_minor=-1000,
        posted_date=date(2026, 10, 1),
    )
    newest = a_row(
        id="transaction-newest",
        account_id=WALLET,
        amount_minor=-2000,
        posted_date=date(2026, 11, 4),
    )
    newest_funding = a_row(
        id="transaction-newest-funding",
        account_id=CARD,
        amount_minor=-2000,
        posted_date=date(2026, 11, 2),
    )

    found = suggestions(
        [oldest, oldest_funding, newest, newest_funding], types=TYPES, dismissed=set()
    )

    assert [one.purchase.id for one in found] == ["transaction-newest", "transaction-oldest"]

    first = a_page_of(found, page=1, per_page=1)
    second = a_page_of(found, page=2, per_page=1)
    assert first.total == 2
    assert first.pages == 2
    assert first.rows == 1
    assert [one.purchase.id for one in first.suggestions] == ["transaction-newest"]
    assert [one.purchase.id for one in second.suggestions] == ["transaction-oldest"]
    assert a_page_of(found, page=3, per_page=1).suggestions == ()
    assert a_page_of([], page=1, per_page=20).pages == 0
