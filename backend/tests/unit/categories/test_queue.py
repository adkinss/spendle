"""What the review queue is made of: `CAT-R24` to `CAT-R27`.

Two facts of the queue are decisions rather than queries, so they are held here: the count
(`CAT-R26`) is the number of rows the queue holds rather than a number of its own, so a figure and
the list it explains cannot drift apart; and leaving a row uncategorized (`CAT-R27`) is one decision
— a row that carries no category becomes one left alone on purpose (`CAT-R36`), and a row that
carries a category is refused, because saying "leave this uncategorized" about a row whose category
the member or a rule already set would destroy a value this act never named (`CAT-R17`).

The rows themselves are a query over the accounts area's table, and
`tests/integration/categories/test_review_queue.py` holds `CAT-S22` to `S25` over the real tables, a
real sync and a real trail.
"""

from __future__ import annotations

from datetime import date

import pytest

from spendle.categories.domain.errors import RowCarriesACategory
from spendle.categories.domain.queue import ReviewQueue, leaving_it_uncategorized
from spendle.shared.domain.categorisation import (
    CategorisableRow,
    CategorySource,
    WaitingTransaction,
)

ACCOUNT_ID = "account-checking"
GROCERIES = "category-groceries"
DINING = "category-dining"


def a_row(
    *,
    category_id: str | None = None,
    source: CategorySource | None = None,
    split_parts: int = 0,
) -> CategorisableRow:
    """One transaction as the acts read it: the category it carries, and whether it is split."""
    return CategorisableRow(
        transaction_id="transaction-1",
        account_id=ACCOUNT_ID,
        description="SQ *COFFEE CO.",
        amount_minor=-475,
        category_id=category_id,
        category_source=source,
        split_part_count=split_parts,
    )


def a_waiting_row(
    transaction_id: str, *, posted_date: date = date(2026, 11, 30)
) -> WaitingTransaction:
    """One transaction waiting for a category, as the queue shows it (`CAT-R24`)."""
    return WaitingTransaction(
        transaction_id=transaction_id,
        posted_date=posted_date,
        description="SQ *COFFEE CO.",
        account_id=ACCOUNT_ID,
        account_name="Everyday Checking",
        amount_minor=-475,
        origin="SYNC",
    )


def test_a_row_with_no_category_is_left_uncategorized_on_purpose() -> None:
    """`CAT-R27`, `CAT-R36`: the act's own fact, which is what keeps a rule away from the row."""
    assert leaving_it_uncategorized(a_row()) is CategorySource.REVIEWED


def test_a_row_that_carries_a_category_is_refused() -> None:
    """`CAT-R17`: a member's own category and a rule's are both values this act never named."""
    with pytest.raises(RowCarriesACategory):
        leaving_it_uncategorized(a_row(category_id=GROCERIES, source=CategorySource.MEMBER))
    with pytest.raises(RowCarriesACategory):
        leaving_it_uncategorized(a_row(category_id=DINING, source=CategorySource.RULE))


def test_a_row_whose_value_is_in_its_parts_is_not_refused() -> None:
    """`CAT-R27` with `ACC-R31`: the whole carries no category, and the act destroys nothing."""
    assert leaving_it_uncategorized(a_row(split_parts=2)) is CategorySource.REVIEWED


def test_the_queue_counts_the_rows_it_holds() -> None:
    """`CAT-R26`: the count is the rows themselves, which is what a queue read twice must hold."""
    assert ReviewQueue().count == 0
    assert ReviewQueue(rows=(a_waiting_row("one"), a_waiting_row("two"))).count == 2
