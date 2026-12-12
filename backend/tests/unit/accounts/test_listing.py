"""The list's filters, its paging and the month it totals: `ACC-R35` to `ACC-R38`.

The list is four rules at once, and none of them is a query: `ACC-R35` is an order and a page size,
so a page is arithmetic over a count; `ACC-R36` is a set of filters that stand together and a count
over every page rather than over the page in hand; `ACC-R38` is a month, which is one to total; and
the `ACC-R23` and `ACC-R28` halves of the figures live where they always did
(`spendle.accounts.domain.reporting`). What is here is the part a database cannot decide: which
month a body totals, what a request's words mean, and what a request that means nothing is refused
with.

The order itself and the combining of the filters are the query's — `adapters/transactions.py`
writes both, and `tests/integration/accounts/test_transaction_list.py` holds them over the schema.
"""

from __future__ import annotations

from datetime import date

import pytest

from spendle.accounts.domain.listing import (
    NO_CATEGORY,
    PAGE_SIZES,
    PER_PAGE,
    Page,
    parse_filters,
    parse_per_page,
    the_month_it_totals,
)
from spendle.accounts.domain.transactions import Origin
from spendle.shared.domain.errors import (
    ContradictoryFilters,
    InvalidDate,
    InvalidPageNumber,
    UnknownPageSize,
    UnknownTransactionOrigin,
)
from spendle.shared.domain.money import Money
from spendle.shared.domain.pagination import offset_for, pages_for
from spendle.shared.domain.timezone import YearMonth

#: The month these tests call now, in the household's own zone (`SPD-R06`).
NOVEMBER = YearMonth(2026, 11)
FOOD = "2f1b0c6a-6f3a-4c9a-9d5e-2b1f4a7c8e10"


def test_ACC_R35_a_page_holds_twenty_rows_and_the_pages_add_up() -> None:
    """`ACC-R35` with `ACC-S32`: fifty rows on one day are three pages of 20, 20 and 10."""
    assert PER_PAGE == 20
    assert pages_for(total=50, per_page=PER_PAGE) == 3
    assert offset_for(1, PER_PAGE) == 0
    assert offset_for(2, PER_PAGE) == 20
    assert offset_for(3, PER_PAGE) == 40


def test_ACC_R35_the_size_is_a_requests_word_and_the_five_of_them_are_read() -> None:
    """`ACC-R35` with `ACC-S57`: the five sizes, the default, and a size the list does not offer.

    The arithmetic belongs to the size as much as to the page, so a hundred rows a page is two pages
    of 100 and 20 — the same list `ACC-S32` reads twenty at a time when a request names no size.
    """
    assert PAGE_SIZES == (10, 20, 50, 100, 500)
    assert parse_per_page(None) == PER_PAGE == 20
    assert [parse_per_page(size) for size in PAGE_SIZES] == list(PAGE_SIZES)
    assert pages_for(total=120, per_page=100) == 2
    assert offset_for(2, 100) == 100

    with pytest.raises(UnknownPageSize) as refusal:
        parse_per_page(25)
    assert refusal.value.code == "unknown_page_size"
    assert refusal.value.field == "per_page"


def test_ACC_R35_a_page_past_the_end_asks_for_a_row_that_is_not_there() -> None:
    """`ACC-R35`: the arithmetic of a page nobody holds — the read finds nothing and says so.

    A page beyond the end is not refused, because paging is a view over a set that may shrink
    between two requests: what a client gets is no rows and the true count, which is what tells it
    the list moved rather than that its request was wrong.
    """
    assert pages_for(total=50, per_page=PER_PAGE) == 3
    assert offset_for(4, PER_PAGE) == 60
    assert offset_for(5, PER_PAGE) == 80
    assert pages_for(total=0, per_page=PER_PAGE) == 0
    assert pages_for(total=20, per_page=PER_PAGE) == 1
    assert pages_for(total=21, per_page=PER_PAGE) == 2


def test_ACC_R36_every_filter_is_read_and_they_stand_together() -> None:
    """`ACC-R36`: the six filters, read as the values the rules are about."""
    filters = parse_filters(
        month="2026-11",
        account_id="account-1",
        category_id=FOOD,
        text="coffee",
        amount_from="-200.00",
        amount_to="0.00",
        origin="IMPORT",
        page=2,
    )

    assert filters.month == NOVEMBER
    assert filters.from_date is None
    assert filters.to_date is None
    assert filters.account_id == "account-1"
    assert filters.category_id == FOOD
    assert filters.without_a_category is False
    assert filters.text == "coffee"
    assert filters.amount_from == Money.parse("-200.00")
    assert filters.amount_to == Money.from_minor(0)
    assert filters.origin is Origin.IMPORT
    assert filters.page == 2


def test_ACC_R36_an_explicit_range_is_the_two_days_it_names() -> None:
    """`ACC-R36` with `SPD-R04`: a range is two calendar dates, and a month is not one of them."""
    filters = parse_filters(from_date="2026-11-01", to_date="2026-11-30")

    assert filters.month is None
    assert filters.from_date == date(2026, 11, 1)
    assert filters.to_date == date(2026, 11, 30)
    # One end of a range is still a range: "everything since" is a question this list answers.
    assert parse_filters(from_date="2026-11-01").to_date is None
    assert parse_filters(to_date="2026-11-30").from_date is None


def test_ACC_R36_no_category_is_asked_for_by_its_own_word() -> None:
    """`ACC-R36`: the filter by category can ask for the rows that have none, as the mock offers."""
    without = parse_filters(category_id=NO_CATEGORY)

    assert without.category_id is None
    assert without.without_a_category is True
    named = parse_filters(category_id=FOOD)
    assert named.category_id == FOOD
    assert named.without_a_category is False


def test_a_page_names_the_rows_it_holds_and_the_pages_there_are() -> None:
    """The answer's own facts: the number, the size, the rows in hand and the pages in the list."""
    assert Page(number=3, per_page=PER_PAGE, rows=10, pages=3).rows == 10


def test_ACC_R36_a_month_and_a_range_together_are_refused() -> None:
    """`ACC-R36`: a request names a month *or* a range, and one that names both cannot be obeyed."""
    with pytest.raises(ContradictoryFilters) as refused:
        parse_filters(month="2026-11", from_date="2026-11-01")

    assert refused.value.code == "contradictory_filters"
    assert refused.value.field == "month"


def test_ACC_R36_a_range_that_ends_before_it_starts_is_refused() -> None:
    """`ACC-R36`: a range holding no days matches nothing, so it is refused, not answered."""
    with pytest.raises(ContradictoryFilters) as refused:
        parse_filters(from_date="2026-11-30", to_date="2026-11-01")

    assert refused.value.field == "from"


def test_ACC_R36_an_amount_range_that_ends_below_its_start_is_refused() -> None:
    """`ACC-R36`: the amount range is the same shape, in minor units (`SPD-R01`)."""
    with pytest.raises(ContradictoryFilters) as refused:
        parse_filters(amount_from="0.00", amount_to="-200.00")

    assert refused.value.field == "amount_from"


def test_ACC_R36_a_page_below_one_is_refused() -> None:
    """`ACC-R35`: pages are counted from one, so there is no page nothing that means anything."""
    with pytest.raises(InvalidPageNumber) as refused:
        parse_filters(page=0)

    assert refused.value.code == "invalid_page_number"
    assert refused.value.field == "page"


def test_ACC_R36_a_source_that_is_not_one_of_the_three_is_refused() -> None:
    """`ACC-R36` with `SPD-R16`: the origin filter reads one of the three origins, or nothing."""
    with pytest.raises(UnknownTransactionOrigin) as refused:
        parse_filters(origin="BANK")

    assert refused.value.code == "unknown_transaction_origin"
    assert refused.value.field == "origin"


def test_ACC_R36_a_month_that_is_not_one_is_refused() -> None:
    """`SPD-R04`, `SPD-R06`: a month is written `2026-11`, and nothing else is one."""
    with pytest.raises(InvalidDate):
        parse_filters(month="November 2026")


def test_ACC_R38_the_month_a_body_totals_is_the_one_it_shows() -> None:
    """`ACC-R38`: the month asked for is the month totalled; without one, the household's own."""
    october = the_month_it_totals(parse_filters(month="2026-10"), current=NOVEMBER)

    assert october == YearMonth(2026, 10)
    assert the_month_it_totals(parse_filters(text="coffee"), current=NOVEMBER) == NOVEMBER
    assert the_month_it_totals(parse_filters(page=2), current=NOVEMBER) == NOVEMBER


def test_ACC_R38_a_range_is_not_a_month_and_totals_none() -> None:
    """`ACC-R38`: the total is a *month's*, so a list that names a range says it has no month."""
    asked = parse_filters(from_date="2026-11-01", to_date="2026-12-15")

    assert the_month_it_totals(asked, current=NOVEMBER) is None


def test_TAG_R22_a_requests_tag_is_a_filter_and_a_blank_one_is_none() -> None:
    """`TAG-R22` with `ACC-R36`: the tag narrowing is a request's word, and a blank one is no
    filter.

    The same rule the text narrowing follows: a filter of nothing is not a filter. What the word is
    narrowed *by* is not decided here — a tag is the tags area's row, so the application resolves it
    to the rows that carry it and this shape only carries what was asked for.
    """
    assert parse_filters(tag_id=FOOD).tag_id == FOOD
    assert parse_filters(tag_id="   ").tag_id is None
    assert parse_filters(tag_id="").tag_id is None
    assert parse_filters().tag_id is None
