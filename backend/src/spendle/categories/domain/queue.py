"""What the review queue is: the rows waiting for a category, and the act that leaves one out.

`CAT-R24` is the queue: a transaction no rule categorized, ordered by date descending, over the
accounts the viewer may read. What makes a row *waiting* is one absence and one fact — it carries no
category, and it has not been left uncategorized on purpose (`CAT-R36`, `CAT-R27`). The rows are
the accounts area's table, so the query that selects them is that area's own adapter behind
`spendle.categories.application.ports.WaitingTransactions`; what is here is the queue that read
answers with, the count `CAT-R26` asks for, and the one decision the act makes. The record a row
comes back as is `WaitingTransaction`, which lives in `shared/domain/categorisation.py` beside
`CategorisableRow` for the same reason: the query is the accounts area's and the queue is this
one's, so both areas name it.

Three readings are this module's rather than the spec's, and each is in slice 4.5's note:

- **A row whose value is in its parts is not waiting.** `ACC-R31` and `ACC-R33` mean a split row's
  whole carries no category and may be given none, so its parts *are* its categorisation
  (`CAT-R29`) — and `CAT-R26`'s count could never reach zero for a viewer holding such a row if one
  were counted among the waiting.
- **A row that carries a category is refused the act**: saying "leave this uncategorized" about a
  row somebody already categorized would empty a value this act never named (`CAT-R17`).
- **The count is the rows themselves** (`CAT-R26`) rather than a number of its own, so the figure a
  screen shows and the list beneath it cannot drift apart.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.categories.domain.errors import RowCarriesACategory
from spendle.shared.domain.categorisation import (
    CategorisableRow,
    CategorySource,
    WaitingTransaction,
)


@dataclass(frozen=True)
class ReviewQueue:
    """`CAT-R24`, `CAT-R26`: the transactions waiting for a category, newest first."""

    rows: tuple[WaitingTransaction, ...] = ()

    @property
    def count(self) -> int:
        """`CAT-R26`: how many transactions await review, which is the rows the queue holds."""
        return len(self.rows)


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
