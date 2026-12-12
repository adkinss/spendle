"""The transaction list: what a request asks for, which page of it, and the month it totals.

`ACC-R35` to `ACC-R38`. The order and the combining of the filters are the query's
(`adapters/transactions.py`); what is here is everything a database cannot decide: what a request's
words mean, what a request that cannot mean anything is refused with, how a page is arithmetic over
a count, and which month a list's total is of.

Two decisions are the slice's rather than the spec's, and each is in its note. A request names a
month *or* an explicit range, so one that names both is refused rather than silently obeyed one way;
and a range holds no month, so such a list reports no total instead of one invented for it.
Everything else here is quoted: `ACC-R35`'s order and its page sizes, `ACC-R36`'s count over every
page, and `ACC-R38`'s month, which is the household's own (`SPD-R06`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from spendle.accounts.domain.transactions import Origin, parse_posted_date
from spendle.shared.domain.errors import (
    ContradictoryFilters,
    InvalidDate,
    InvalidPageNumber,
    UnknownTransactionOrigin,
)
from spendle.shared.domain.money import Money
from spendle.shared.domain.pagination import parse_page_size
from spendle.shared.domain.timezone import YearMonth

#: `ACC-R35`: twenty rows a page when a request names no size, and one of the five it may name.
PER_PAGE = 20
#: `ACC-R35`: the five sizes the list is read at — a member's choice of how much to see at once.
PAGE_SIZES = (10, 20, 50, 100, 500)
#: `ACC-R36`: the word a category filter uses to ask for the rows that carry no category at all.
NO_CATEGORY = "none"
#: How a month is written, so `2026-11` is one and `2026-1` is not.
_MONTH_PARTS = 2
_MONTH_DIGITS = 2


@dataclass(frozen=True)
class TransactionFilters:
    """`ACC-R36`: what a request asked the list to hold, and which page of it to answer with."""

    month: YearMonth | None = None
    from_date: date | None = None
    to_date: date | None = None
    account_id: str | None = None
    category_id: str | None = None
    without_a_category: bool = False
    #: `TAG-R22`: the tag a request asked for. A tag is the tags area's row, so a query of this
    #: area's may not name it (`PLAN.md` section 3): the application resolves this word to the rows
    #: that carry it (`TransactionTags.carrying`) and the read is narrowed by those, which is what
    #: reaches the repository. This field is the request's own word and nothing more.
    tag_id: str | None = None
    text: str | None = None
    amount_from: Money | None = None
    amount_to: Money | None = None
    origin: Origin | None = None
    page: int = 1
    per_page: int = PER_PAGE


@dataclass(frozen=True)
class Page:
    """`ACC-R35`, `ACC-R36`: where a page sits in the list, and how much of it is in hand.

    `rows` is the size of the page that was read, which is not always the page size: the last page
    holds what is left, and a page past the end holds nothing because the list moved under the
    reader. `pages` is computed from the count, so a client can say how many there are.
    """

    number: int
    per_page: int
    rows: int
    pages: int


def parse_month(value: str) -> YearMonth:
    """`SPD-R06`: a month as a request writes one — `2026-11` — or a refusal saying what was not."""
    parts = value.split("-")
    if (
        len(parts) != _MONTH_PARTS
        or not all(part.isdigit() for part in parts)
        or len(parts[1]) != _MONTH_DIGITS
    ):
        raise InvalidDate(f"not a month: {value!r}")
    try:
        return YearMonth(int(parts[0]), int(parts[1]))
    except InvalidDate as exc:
        raise InvalidDate(f"not a month: {value!r}") from exc


def parse_origin(value: str) -> Origin:
    """`ACC-R36` with `SPD-R16`: one of the three origins, or the refusal naming what was not."""
    try:
        return Origin(value)
    except ValueError as exc:
        raise UnknownTransactionOrigin(value) from exc


def parse_filters(
    *,
    month: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    account_id: str | None = None,
    category_id: str | None = None,
    tag_id: str | None = None,
    text: str | None = None,
    amount_from: str | None = None,
    amount_to: str | None = None,
    origin: str | None = None,
    page: int = 1,
    per_page: int | None = None,
) -> TransactionFilters:
    """`ACC-R36`: the words of a request, read as the filters a list is read with.

    The four texts are parsed here (`SPD-R01`, `SPD-R04`), so the rules receive values rather than
    strings, and what cannot mean anything is refused before a read: a page below the first, a size
    the list does not read at, a month beside a range, a range that ends before it starts, an amount
    range whose ends are the wrong way round. A text of nothing but whitespace is no filter at all,
    because a search for nothing is not a search, and a tag of nothing is no filter for the same
    reason.
    """
    if page < 1:
        raise InvalidPageNumber(page)
    if month is not None and (from_date is not None or to_date is not None):
        raise ContradictoryFilters(
            "a list is filtered by a month or by a range, and not by both", field="month"
        )
    named_from = None if from_date is None else parse_posted_date(from_date)
    named_to = None if to_date is None else parse_posted_date(to_date)
    if named_from is not None and named_to is not None and named_from > named_to:
        raise ContradictoryFilters(
            f"a range that ends on {named_to} before it starts on {named_from} holds no days",
            field="from",
        )
    lowest = None if amount_from is None else Money.parse(amount_from)
    highest = None if amount_to is None else Money.parse(amount_to)
    if lowest is not None and highest is not None and lowest > highest:
        raise ContradictoryFilters(
            f"an amount range from {lowest.format()} to {highest.format()} holds nothing",
            field="amount_from",
        )
    return TransactionFilters(
        month=None if month is None else parse_month(month),
        from_date=named_from,
        to_date=named_to,
        account_id=account_id,
        category_id=None if category_id in (None, NO_CATEGORY) else category_id,
        without_a_category=category_id == NO_CATEGORY,
        tag_id=None if tag_id is None or not tag_id.strip() else tag_id,
        text=None if text is None or not text.strip() else text,
        amount_from=lowest,
        amount_to=highest,
        origin=None if origin is None else parse_origin(origin),
        page=page,
        per_page=parse_per_page(per_page),
    )


def the_days_it_covers(filters: TransactionFilters) -> tuple[date | None, date | None]:
    """`ACC-R36` with `SPD-R06`: the first and last day the filters hold, a month's being its own.

    A month's boundary is the household's (`SPD-R06`), which for a posted date is a calendar date:
    the month covers its first and its last day, and a range covers the two days it names.
    """
    if filters.month is not None:
        return filters.month.first_day(), filters.month.last_day()
    return filters.from_date, filters.to_date


def parse_per_page(per_page: int | None) -> int:
    """`ACC-R35`: the size a request asked for, one of the five, or the list's own default.

    Which five, and which one a request that names none gets, are the list's own numbers; the shape
    of the refusal is the shared one (`spendle.shared.domain.pagination`).
    """
    return parse_page_size(per_page, offered=PAGE_SIZES, default=PER_PAGE)


def the_month_it_totals(filters: TransactionFilters, *, current: YearMonth) -> YearMonth | None:
    """`ACC-R38`: the month a list's total is of, and nothing when the request named a range.

    A month asked for is that month. A request that names no date at all is asking about the month
    the household is in, which is where the dashboard starts too (`DSH-R01`). A request that names
    an explicit range has named no month, and the total `ACC-R38` describes is a *month's*: there is
    none to give, and choosing one for the client would be a figure about a period nobody asked
    about.
    """
    if filters.month is not None:
        return filters.month
    if filters.from_date is not None or filters.to_date is not None:
        return None
    return current
