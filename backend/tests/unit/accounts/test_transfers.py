"""The rules that make a transfer and the pair that suggests one: `ACC-R27` to `ACC-R30`.

A transfer is not a row of its own. `ACC-R27` makes it a link between two rows, so everything here
is about a pair: `require_two_accounts` holds the half that says the pair is worth linking at all —
two accounts of the household, so money moved between them rather than inside one — and
`require_no_existing_link` holds the half that makes the link one-to-one, which is what `ACC-S26` is
about. `ACC-R28` is not in this file: whether a linked row is in a month's income and spending is a
figure's question, and `reporting.py` is where a figure reads it.

`ACC-R30` is three conditions and one exclusion, all of them in `are_a_transfer_pair` and
`suggestions`: the amounts are exact opposites, the accounts differ, the dates are within three
days, and a pair a member has already dismissed is not offered a second time. Nothing in this file
writes a link, which is `ACC-R30`'s "never linked on its own": a suggestion is read, and the write
is what a member's acceptance makes (`LinkTransfer`, and the test named after `ACC-S28`).

Two things here are the slice's decisions rather than the spec's, and both are in its note. A row
that is an end of a link is not deleted until the link goes (`require_not_in_transfer`, the shape
`ACC-R08` already gives an account), because otherwise the link would outlive every list that could
show it. And a dismissal is final: the pair is not offered again, which is what "dismissed" has to
mean to mean anything.
"""

from __future__ import annotations

from datetime import date

import pytest

from spendle.accounts.domain.errors import (
    TransactionAlreadyLinked,
    TransactionInTransfer,
    TransferNeedsTwoAccounts,
)
from spendle.accounts.domain.transactions import Transaction, deleted
from spendle.accounts.domain.transfers import (
    PAGE_SIZES,
    PER_PAGE,
    TRANSFER_SUGGESTION_DAYS,
    are_a_transfer_pair,
    new_dismissal,
    new_link,
    parse_per_page,
    require_no_existing_link,
    require_not_in_transfer,
    require_two_accounts,
    suggestions,
)
from spendle.shared.domain.errors import UnknownPageSize
from spendle.shared.domain.money import Money
from tests.support.accounts import CREATED_AT, OWNER_MEMBER_ID, transaction

CHECKING = "account-checking"
CARD = "account-card"
#: The day `ACC-S28`'s payment sits on, and the day its other half does, two days later.
PAID_ON = date(2026, 11, 3)
RETURNED_ON = date(2026, 11, 5)


def a_row(
    *,
    id: str,
    account_id: str,
    amount_minor: int,
    posted_date: date = PAID_ON,
    description: str = "NORTHFIELD ONLINE PMT",
    transfer_link_id: str | None = None,
) -> Transaction:
    """One row of a pair: an amount in minor units, its account, and the day it posted."""
    return transaction(
        id=id,
        account_id=account_id,
        amount=Money.from_minor(amount_minor),
        posted_date=posted_date,
        description=description,
        transfer_link_id=transfer_link_id,
    )


def the_pair(*, days_apart: int = 2, amount_minor: int = -12999) -> tuple[Transaction, Transaction]:
    """`ACC-S28`'s pair: a payment out of checking and the credit that came back to the card."""
    return (
        a_row(id="transaction-out", account_id=CHECKING, amount_minor=amount_minor),
        a_row(
            id="transaction-back",
            account_id=CARD,
            amount_minor=-amount_minor,
            posted_date=date(2026, 11, 3 + days_apart),
            description="Payment — Thank You",
        ),
    )


def test_ACC_R27_two_transactions_of_two_accounts_are_a_pair_to_link() -> None:
    """`ACC-R27`, `ACC-S25`: the two ids of two accounts, and the link that holds them."""
    out, back = the_pair()

    require_two_accounts(out, back)
    require_no_existing_link(out, back)
    link = new_link(id="link-1", first=out, second=back, now=CREATED_AT)

    assert link.id == "link-1"
    assert link.created_at == CREATED_AT
    assert link.transaction_ids == {"transaction-out", "transaction-back"}
    assert link.touches("transaction-out") is True
    assert link.touches("transaction-elsewhere") is False
    assert link.other_end("transaction-out") == "transaction-back"
    assert link.other_end("transaction-back") == "transaction-out"
    assert link.other_end("transaction-elsewhere") is None


def test_ACC_R27_two_transactions_of_one_account_are_not_a_transfer() -> None:
    """`ACC-R27`: the link is between two accounts, so one account's two rows are not a pair."""
    mine = a_row(id="transaction-1", account_id=CHECKING, amount_minor=-500)
    also_mine = a_row(id="transaction-2", account_id=CHECKING, amount_minor=500)

    with pytest.raises(TransferNeedsTwoAccounts) as refused:
        require_two_accounts(mine, also_mine)

    assert refused.value.code == "transfer_needs_two_accounts"
    assert refused.value.field == "transaction_b_id"
    assert are_a_transfer_pair(mine, also_mine) is False


def test_ACC_S26_a_transaction_already_linked_takes_no_second_link() -> None:
    """`ACC-S26`, `ACC-R27`: the existing link refuses the second, and nothing about it changes."""
    out, back = the_pair()
    linked = a_row(
        id="transaction-out",
        account_id=CHECKING,
        amount_minor=-12999,
        transfer_link_id="link-1",
    )
    third = a_row(
        id="transaction-third",
        account_id=CARD,
        amount_minor=-12999,
        posted_date=RETURNED_ON,
    )

    with pytest.raises(TransactionAlreadyLinked) as refused:
        require_no_existing_link(third, linked)

    assert refused.value.code == "transaction_already_linked"
    assert are_a_transfer_pair(linked, third) is False
    require_no_existing_link(out, back)


def test_ACC_R29_a_linked_row_is_not_deleted_until_the_link_goes() -> None:
    """`ACC-R08`'s shape for a row: a link stands until a member removes it (`ACC-R29`).

    A row whose delete went through while it was an end of a link would leave a link in no list, in
    no balance and in no screen — while `ACC-R08` still counted it against the account's archive.
    """
    linked = a_row(
        id="transaction-out",
        account_id=CHECKING,
        amount_minor=-5000,
        transfer_link_id="link-1",
    )
    ordinary = a_row(id="transaction-2", account_id=CARD, amount_minor=5000)

    with pytest.raises(TransactionInTransfer) as refused:
        require_not_in_transfer(linked)

    assert refused.value.code == "transaction_in_transfer"
    assert require_not_in_transfer(ordinary) is ordinary


def test_ACC_R30_opposite_amounts_two_accounts_and_two_days_are_one_suggestion() -> None:
    """`ACC-R30`, `ACC-S28`: the three conditions hold, and the pair is offered once."""
    out, back = the_pair()

    found = suggestions([out, back], dismissed=set())

    assert len(found) == 1
    assert [row.id for row in found[0].transactions] == ["transaction-out", "transaction-back"]
    assert found[0].transactions[0].posted_date == PAID_ON
    assert TRANSFER_SUGGESTION_DAYS == 3


def test_ACC_R30_the_window_is_three_days_either_way_and_the_fourth_day_is_out() -> None:
    """`ACC-R30`: "within 3 days" is three days, whichever of the two the read hands over first."""
    on_the_third = suggestions(list(the_pair(days_apart=3)), dismissed=set())
    on_the_fourth = suggestions(list(the_pair(days_apart=4)), dismissed=set())
    backwards = the_pair(days_apart=3)
    swapped = suggestions(list(reversed(backwards)), dismissed=set())

    assert len(on_the_third) == 1
    assert on_the_fourth == []
    assert len(swapped) == 1, "the pair is one pair whichever of the two comes first"


def test_ACC_R30_amounts_that_are_not_exact_opposites_are_not_a_pair() -> None:
    """`ACC-R30`: "the exact opposite", so a cent out is not a suggestion."""
    out = a_row(id="transaction-out", account_id=CHECKING, amount_minor=-12999)
    nearly = a_row(
        id="transaction-back", account_id=CARD, amount_minor=12998, posted_date=RETURNED_ON
    )
    also_down = a_row(
        id="transaction-down", account_id=CARD, amount_minor=-12999, posted_date=RETURNED_ON
    )

    assert are_a_transfer_pair(out, nearly) is False
    assert suggestions([out, nearly, also_down], dismissed=set()) == []


def test_ACC_R30_a_pair_a_member_dismissed_is_not_suggested_again() -> None:
    """`ACC-R30`: a dismissal is the member's answer, so the pair is not offered a second time."""
    out, back = the_pair()
    dismissed = {frozenset({"transaction-out", "transaction-back"})}

    assert suggestions([out, back], dismissed=set()) != []
    assert suggestions([out, back], dismissed=dismissed) == []
    # Nothing about the two rows changed: a dismissal is not a link and not a delete.
    assert are_a_transfer_pair(out, back) is True


def test_ACC_R30_a_row_already_in_a_transfer_is_suggested_for_nothing() -> None:
    """`ACC-R27` with `ACC-R30`: a row that is already an end of a link is not offered another."""
    out, back = the_pair()
    linked_out = a_row(
        id="transaction-out",
        account_id=CHECKING,
        amount_minor=-12999,
        transfer_link_id="link-1",
    )
    linked_back = a_row(
        id="transaction-back",
        account_id=CARD,
        amount_minor=12999,
        posted_date=RETURNED_ON,
        transfer_link_id="link-1",
    )

    assert suggestions([linked_out, back], dismissed=set()) == []
    assert suggestions([out, linked_back], dismissed=set()) == []


def test_ACC_R30_a_deleted_row_is_suggested_for_nothing() -> None:
    """`ACC-R20` with `ACC-R30`: a row whose delete is in force is in no list, so in no pair."""
    out, back = the_pair()

    assert suggestions([deleted(out, now=CREATED_AT), back], dismissed=set()) == []


def test_ACC_R57_the_suggestions_come_back_newest_pair_first_every_read() -> None:
    """`ACC-R57`, `ACC-R30`: a read is a read, and the most recent pair is the first one.

    `ACC-R57` replaced the order this test used to assert. The list is read a page at a time now, so
    it needs one order that every read agrees on, and that order is the most recent pair first — the
    order the review queue and the transaction list already read in. What has *not* changed is how
    one suggestion names its own two rows: the earlier row is still named first, which is why the
    pair below reads the same way round as before.
    """
    early = the_pair()
    late_out = a_row(
        id="transaction-later-out",
        account_id=CHECKING,
        amount_minor=-2000,
        posted_date=date(2026, 11, 20),
    )
    late_back = a_row(
        id="transaction-later-back",
        account_id=CARD,
        amount_minor=2000,
        posted_date=date(2026, 11, 21),
        description="Payment — Thank You",
    )

    found = suggestions([late_out, late_back, *early], dismissed=set())
    read_again = suggestions([*early, late_back, late_out], dismissed=set())

    assert [[row.id for row in one.transactions] for one in found] == [
        ["transaction-later-out", "transaction-later-back"],
        ["transaction-out", "transaction-back"],
    ]
    assert found == read_again


def test_ACC_R30_a_dismissal_names_the_pair_and_the_member_who_made_it() -> None:
    """`ACC-R30`: a dismissal is a fact about a pair, so it is stored as one."""
    out, back = the_pair()

    dismissal = new_dismissal(
        id="dismissal-1", first=out, second=back, by_member_id=OWNER_MEMBER_ID, now=CREATED_AT
    )

    assert dismissal.transaction_ids == {"transaction-out", "transaction-back"}
    assert dismissal.dismissed_by_member_id == OWNER_MEMBER_ID
    assert dismissal.dismissed_at == CREATED_AT


def test_ACC_S58_the_size_is_a_requests_word_and_the_five_of_them_are_read() -> None:
    """`ACC-R57` with `ACC-S58`: the five sizes, the default, and a size the pairs do not offer.

    Twenty joined the offered sizes by
    `docs/amendments/002-accounts-transactions-transfer-suggestions-page-size-20.md` (D38) — the
    transaction list's own five — and became the default by D40, the member's instruction of
    2026-12-06 that every table which pages opens at twenty
    (`docs/amendments/002-accounts-transactions-transfer-suggestions-default-page-size-20.md`).
    Fifty is still a size a member may choose; it is no longer the one a read that names none
    receives. The refusal's shape is the shared one, and its sentence names every size the read
    does take.

    The sizes are compared as a list, not as the tuple itself: `PAGE_SIZES` is a tuple literal,
    and `mypy --strict` reads a four-tuple against a five-tuple as a comparison that cannot hold,
    which is exactly the state this test was written in: `ACC-S58` arrived before the size did.
    """
    assert [size for size in PAGE_SIZES] == [10, 20, 50, 100, 500]
    assert parse_per_page(None) == PER_PAGE == 20
    assert [parse_per_page(size) for size in PAGE_SIZES] == list(PAGE_SIZES)

    with pytest.raises(UnknownPageSize) as refusal:
        parse_per_page(25)
    assert refusal.value.code == "unknown_page_size"
    assert refusal.value.field == "per_page"
    assert "10, 20, 50, 100 or 500" in str(refusal.value)
