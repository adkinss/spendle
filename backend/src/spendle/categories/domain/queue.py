"""What the review queue is: the waiting rows, the window on them, the narrowings, and the act.

`CAT-R24` is the queue: a transaction no rule categorized, ordered by date descending, over the
accounts the viewer may read. What makes a row *waiting* is one absence and one fact — it carries no
category, and it has not been left uncategorized on purpose (`CAT-R36`, `CAT-R27`). The rows are
the accounts area's table, so the query that selects them is that area's own adapter behind
`spendle.categories.application.ports.WaitingTransactions`; what is here is the queue that read
answers with, the count `CAT-R26` asks for, and the one decision the act makes. The record a row
comes back as is `WaitingTransaction`, which lives in `shared/domain/categorisation.py` beside
`CategorisableRow` for the same reason: the query is the accounts area's and the queue is this
one's, so both areas name it.

Since D39 the queue is also read a page at a time and narrowed (`CAT-R38`, `CAT-R39`), so this
module holds the words of a request as the values a query is read with — `parse_queue_filters`,
beside `spendle.accounts.domain.listing.parse_filters`, which it mirrors — and the five sizes and
twenty-a-page default that are `CAT-R38`'s own numbers.

Four readings are this module's rather than the spec's, and each is in the amendment's note
(`docs/amendments/004-categories-the-review-queue-at-scale.md`, D39):

- **A row whose value is in its parts is not waiting.** `ACC-R31` and `ACC-R33` mean a split row's
  whole carries no category and may be given none, so its parts *are* its categorisation
  (`CAT-R29`) — and `CAT-R26`'s count could never reach zero for a viewer holding such a row if one
  were counted among the waiting.
- **A row that carries a category is refused the act**: saying "leave this uncategorized" about a
  row somebody already categorized would empty a value this act never named (`CAT-R17`).
- **The count is what the read counted** (`CAT-R26`) rather than a figure of its own, so the number
  a screen shows and the queue it explains cannot drift apart. It is the *scope's* count and not a
  page's (`CAT-R38`), which is why the page, the total the narrowing holds and the count are three
  fields rather than one.
- **The three sources are named here** (`SOURCES`), because the row's record crosses the port as the
  text it stores and the accounts area's own enum may not enter this area's domain
  (`tests/unit/test_layering.py`). A unit test holds them to that enum, so the two cannot drift.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from spendle.categories.domain.errors import RowCarriesACategory
from spendle.shared.domain.categorisation import (
    CategorisableRow,
    CategorySource,
    WaitingNarrowing,
    WaitingTransaction,
)
from spendle.shared.domain.errors import (
    ContradictoryFilters,
    InvalidPageNumber,
    UnknownTransactionOrigin,
)
from spendle.shared.domain.money import Money
from spendle.shared.domain.pagination import offset_for, pages_for, parse_page_size
from spendle.shared.domain.timezone import parse_calendar_date

#: `CAT-R38`: twenty rows a page when a request names no size — D40's "every table which pages opens
#: at twenty", which the transaction list (`ACC-R35`) and the suggestions (`ACC-R57`) name for
#: themselves too.
PER_PAGE = 20
#: `CAT-R38`: the five sizes the queue is read at, which are the list's own five (`ACC-R35`), so the
#: three paged tables agree on what a member may choose.
PAGE_SIZES = (10, 20, 50, 100, 500)
#: `ACC-R18`, `SPD-R16`: the three origins a transaction records, which is what a source narrowing
#: asks about (`CAT-R39`). Named here rather than imported, because the row crosses the port as the
#: text it stores and the accounts area's own enum may not enter this area's domain; the unit test
#: `test_the_three_sources_are_the_row_s_own` holds these to that enum.
SOURCES = ("MANUAL", "IMPORT", "SYNC")


@dataclass(frozen=True)
class QueueFilters:
    """`CAT-R38`, `CAT-R39`: what a request asked the queue, and which page to answer with."""

    text: str | None = None
    account_id: str | None = None
    origin: str | None = None
    from_date: date | None = None
    to_date: date | None = None
    amount_from: Money | None = None
    amount_to: Money | None = None
    page: int = 1
    per_page: int = PER_PAGE

    def narrowing(self) -> WaitingNarrowing:
        """`CAT-R39`: the same five as the values the accounts area's query applies."""
        return WaitingNarrowing(
            text=self.text,
            account_id=self.account_id,
            origin=self.origin,
            from_date=self.from_date,
            to_date=self.to_date,
            amount_from=self.amount_from,
            amount_to=self.amount_to,
        )

    def offset(self) -> int:
        """`CAT-R38`: the row the page asked for starts at, counting from none for the first."""
        return offset_for(self.page, self.per_page)


def parse_queue_filters(
    *,
    text: str | None = None,
    account_id: str | None = None,
    origin: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    amount_from: str | None = None,
    amount_to: str | None = None,
    page: int = 1,
    per_page: int | None = None,
) -> QueueFilters:
    """`CAT-R38`, `CAT-R39`: the words of a request, read as the narrowings the queue is read with.

    It mirrors `spendle.accounts.domain.listing.parse_filters`: the four texts are parsed here
    (`SPD-R01`, `SPD-R04`), so the query receives values rather than strings, and what cannot mean
    anything is refused before a read — a page below the first, a size the queue does not read at, a
    date range that ends before it starts, an amount range whose ends are the wrong way round, and a
    source that is not one of the three. A text of nothing but whitespace is no filter at all,
    because a search for nothing is not a search.

    The two the list reads and the queue does not are absent on purpose: a month, which exists for
    `ACC-R38`'s total, and a category, because every row of the queue carries none (`CAT-R39`).
    """
    if page < 1:
        raise InvalidPageNumber(page)
    named_from = None if from_date is None else parse_calendar_date(from_date)
    named_to = None if to_date is None else parse_calendar_date(to_date)
    if named_from is not None and named_to is not None and named_from > named_to:
        raise ContradictoryFilters(
            f"The dates run the wrong way: the range ends on {named_to} before it starts on"
            f" {named_from}. Swap them.",
            field="from",
        )
    lowest = None if amount_from is None else Money.parse(amount_from)
    highest = None if amount_to is None else Money.parse(amount_to)
    if lowest is not None and highest is not None and lowest > highest:
        raise ContradictoryFilters(
            f"The amount range runs the wrong way: {lowest.format()} is above"
            f" {highest.format()}. Swap them.",
            field="amount_from",
        )
    return QueueFilters(
        text=None if text is None or not text.strip() else text,
        account_id=account_id,
        origin=parse_source(origin),
        from_date=named_from,
        to_date=named_to,
        amount_from=lowest,
        amount_to=highest,
        page=page,
        per_page=parse_page_size(per_page, offered=PAGE_SIZES, default=PER_PAGE),
    )


def parse_source(value: str | None) -> str | None:
    """`CAT-R39` with `SPD-R16`: one of the three origins, or the refusal naming what was not."""
    if value is None:
        return None
    if value not in SOURCES:
        raise UnknownTransactionOrigin(value)
    return value


@dataclass(frozen=True)
class ReviewQueue:
    """`CAT-R24`, `CAT-R26`, `CAT-R38`: one page of the waiting rows, and the two figures beside it.

    `total` is what the narrowing holds and `count` is `CAT-R26`'s over the whole scope, so the two
    are different questions — how many rows the member is looking through, and how much work is left
    in the queue — and a narrowed queue that holds nothing is a page of no rows with the count still
    whole rather than an empty queue (`CAT-R39` with `SPD-R25`).
    """

    rows: tuple[WaitingTransaction, ...] = ()
    number: int = 1
    per_page: int = PER_PAGE
    total: int = 0
    count: int = 0

    @property
    def pages(self) -> int:
        """`CAT-R38`: how many pages the narrowing takes, which is none when it holds nothing."""
        return pages_for(total=self.total, per_page=self.per_page)


def leaving_it_uncategorized(row: CategorisableRow) -> CategorySource:
    """`CAT-R27`, `CAT-R36`: the fact an act writes for a transaction left alone on purpose.

    A row that carries a category is refused: `CAT-R27` is about a transaction no category has been
    given, and a row that has one is a row this act would have to empty first — which is the
    transactions screen's own act (`ACC-R22`) and not this one (`CAT-R17`). A row whose value is in
    its parts is *not* refused, because the whole carries no category and nothing there is emptied.
    """
    if row.category_id is not None:
        raise RowCarriesACategory()
    return CategorySource.REVIEWED
