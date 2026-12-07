"""What the review queue is made of: `CAT-R24` to `CAT-R27`, `CAT-R38` to `CAT-R40`.

Five facts of the queue are decisions rather than queries, so they are held here. The count
(`CAT-R26`) is what the read counted over the whole scope rather than a figure of its own, so a
figure and the queue it explains cannot drift apart — and since `CAT-R38` it is *not* the page in
hand: a page holds what it holds while the count stays the scope's. The total beside it is the other
question, what the narrowing holds (`CAT-R38`), and the page's shape is arithmetic over that total.
The five sizes and the twenty a request that names none gets are the queue's own numbers
(`CAT-R38`), and the words of a request — a text, an account, a source, two ranges and a page — are
read here, with the refusals the list's own read earns for the same mistakes (`CAT-R39` with
`ACC-R36`). Leaving a row uncategorized (`CAT-R27`) is the fifth: a row that carries no category
becomes one left alone on purpose (`CAT-R36`), and a row that carries a category is refused, because
saying "leave this uncategorized" about a row whose category the member or a rule already set would
destroy a value this act never named (`CAT-R17`).

The rows themselves are a query over the accounts area's table, and
`tests/integration/categories/test_review_queue.py` and `tests/integration/categories/
test_review_queue_paging.py` hold `CAT-S22` to `S25` and `CAT-S32` to `S34` over the real tables, a
real sync and a real trail. One thing here is a decision of this file's: an unknown source is
refused by the *shared* refusal (`spendle.shared.domain.errors.UnknownTransactionOrigin`) against
the queue's own three words, and the last test holds those three to the row's own record (`ACC-R18`)
so the two cannot drift.
"""

from __future__ import annotations

from datetime import date

import pytest

from spendle.accounts.domain.transactions import Origin
from spendle.categories.domain.errors import RowCarriesACategory
from spendle.categories.domain.queue import (
    PAGE_SIZES,
    PER_PAGE,
    SOURCES,
    QueueFilters,
    ReviewQueue,
    leaving_it_uncategorized,
    parse_queue_filters,
)
from spendle.shared.domain.categorisation import (
    CategorisableRow,
    CategorySource,
    WaitingTransaction,
)
from spendle.shared.domain.errors import (
    ContradictoryFilters,
    InvalidDate,
    InvalidMoney,
    InvalidPageNumber,
    UnknownPageSize,
    UnknownTransactionOrigin,
)
from spendle.shared.domain.money import Money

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


def test_the_queue_reports_the_count_the_read_counted() -> None:
    """`CAT-R26`, `CAT-R38`: the count is the whole scope's, and the page is what is in hand.

    The two are different figures and the queue carries both: a narrowed page of two rows still
    reports the twelve it was read beside (`CAT-S33`), which is what stops a screen showing part of
    a queue from reporting a count that is about the part.
    """
    empty = ReviewQueue()
    assert empty.count == 0
    assert empty.total == 0
    assert empty.rows == ()
    page = ReviewQueue(
        rows=(a_waiting_row("one"), a_waiting_row("two")),
        number=1,
        per_page=20,
        total=12,
        count=120,
    )
    assert page.count == 120
    assert page.total == 12
    assert len(page.rows) == 2


def test_the_page_says_how_many_pages_the_narrowing_takes() -> None:
    """`CAT-R38`: the page's shape is arithmetic over the narrowing's total, none when empty."""
    assert ReviewQueue(total=0, per_page=20).pages == 0
    assert ReviewQueue(total=12, per_page=20).pages == 1
    assert ReviewQueue(total=120, per_page=50).pages == 3
    assert ReviewQueue(total=121, per_page=50).pages == 3
    assert ReviewQueue(total=1, per_page=50, number=4).pages == 1


def test_the_queue_is_read_at_one_of_five_sizes_and_at_twenty_by_default() -> None:
    """`CAT-R38`: the list's own five, and twenty when a request names none — D40's rule."""
    assert PAGE_SIZES == (10, 20, 50, 100, 500)
    assert PER_PAGE == 20
    assert parse_queue_filters().per_page == PER_PAGE
    assert parse_queue_filters(per_page=500).per_page == 500


def test_a_size_the_queue_does_not_offer_is_refused() -> None:
    """`CAT-R38`: a size the queue does not read at is refused rather than answered at another."""
    with pytest.raises(UnknownPageSize) as refused:
        parse_queue_filters(per_page=25)
    assert refused.value.code == "unknown_page_size"
    assert "10, 20, 50, 100 or 500" in refused.value.message


def test_a_page_below_the_first_is_refused() -> None:
    """`CAT-R38` with `ACC-R35`: pages are counted from one."""
    with pytest.raises(InvalidPageNumber) as refused:
        parse_queue_filters(page=0)
    assert refused.value.code == "invalid_page_number"


def test_the_five_narrowings_are_read_as_values() -> None:
    """`CAT-R39`: the words of a request become the values a query is read with."""
    filters = parse_queue_filters(
        text="Madrones",
        account_id="account-1",
        origin="SYNC",
        from_date="2026-11-01",
        to_date="2026-11-30",
        amount_from="-48.20",
        amount_to="-4.75",
        page=2,
    )
    assert isinstance(filters, QueueFilters)
    assert filters.text == "Madrones"
    assert filters.account_id == "account-1"
    assert filters.origin == "SYNC"
    assert filters.from_date == date(2026, 11, 1)
    assert filters.to_date == date(2026, 11, 30)
    assert filters.amount_from == Money.parse("-48.20")
    assert filters.amount_to == Money.parse("-4.75")
    assert filters.page == 2


def test_a_narrowing_the_wrong_way_round_is_refused() -> None:
    """`CAT-R39` with `ACC-R36`: two things that cannot both be true are refused, not obeyed."""
    with pytest.raises(ContradictoryFilters) as dates:
        parse_queue_filters(from_date="2026-11-30", to_date="2026-11-01")
    assert dates.value.code == "contradictory_filters"
    assert dates.value.field == "from"
    with pytest.raises(ContradictoryFilters) as amounts:
        parse_queue_filters(amount_from="10.00", amount_to="-10.00")
    assert amounts.value.code == "contradictory_filters"
    assert amounts.value.field == "amount_from"


def test_a_text_of_whitespace_is_no_filter_at_all() -> None:
    """`CAT-R39`: a search for nothing is not a search, exactly as the list reads it (`ACC-R36`)."""
    assert parse_queue_filters(text="   ").text is None
    assert parse_queue_filters(text="Madrones").text == "Madrones"


def test_a_source_that_is_not_one_of_the_three_is_refused() -> None:
    """`CAT-R39` with `SPD-R16`: a source is one of the three the row's own record uses."""
    with pytest.raises(UnknownTransactionOrigin) as refused:
        parse_queue_filters(origin="BANK")
    assert refused.value.code == "unknown_transaction_origin"
    assert refused.value.field == "origin"


def test_a_date_or_an_amount_that_is_not_one_is_refused() -> None:
    """`CAT-R39` with `SPD-R04`, `SPD-R01`: what cannot be read as a value is refused as itself."""
    with pytest.raises(InvalidDate):
        parse_queue_filters(from_date="the first of November")
    with pytest.raises(InvalidMoney):
        parse_queue_filters(amount_from="forty dollars")


def test_the_three_sources_are_the_row_s_own() -> None:
    """`ACC-R18` with `SPD-R16`: the queue's three words are the record's own three, and no fourth.

    The queue names them itself because the accounts area's own enum cannot cross into this area's
    domain, and this is the test that keeps the two from drifting apart: a fourth origin, or a
    renamed one, fails here the day it is written.
    """
    assert tuple(one.value for one in Origin) == SOURCES
    assert parse_queue_filters(origin=SOURCES[0]).origin == Origin.MANUAL.value
