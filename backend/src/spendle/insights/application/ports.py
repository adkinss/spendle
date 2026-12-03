"""What the insights read needs from outside itself (`PLAN.md` section 3): `INS-R07`, `INS-R21`.

`INS-R07` has the engine compute every rule over the household's stored data, and most of that
data is another area's: the transactions a category's month is made of and the fees category's
own rows are the accounts area's, the bills, their prices, their occurrences and the
candidates are the bills area's, and which category setup made as "Fees" is the categories
area's. None of it is this area's to read, so each crosses a port declared here and satisfied
by the area that owns it — the arrangement every area of this application uses, and the thing
`tests/unit/test_layering.py` fails the build over.

**The ports answer with records both areas can name.** `SiftedTransactionsReader` answers
`spendle.shared.domain.categorisation.SiftedTransaction`, which is the row the categories
area's own totals are made of (`CAT-R29`) with the three facts a finding needs, and
`TheFeesCategory` answers two plain strings. So nothing here reaches into another area's
layers, and no crate of this area's crosses the other way.

**The exclusions `INS-R21` names are made where the facts live.** A transaction marked "leave
out of reports", a transfer, a skipped occurrence and a paused bill are `ACC-R23`, `ACC-R28`,
`BIL-R21` and `BIL-R31`, and each is read by the area that owns the column — so what arrives
here is rows a rule may count, and a rule has nothing left to decide about them.
"""

from __future__ import annotations

from datetime import date
from typing import Protocol, runtime_checkable

from spendle.shared.domain.billing import BillsAsRead
from spendle.shared.domain.categorisation import SiftedTransaction


@runtime_checkable
class SiftedTransactionsReader(Protocol):
    """`INS-R17`, `INS-R20`: the household's rows a figure is made of, over a span of days.

    `spendle.accounts.adapters.insights.SiftedTransactionsForTheInsights` is what the
    composition root hands in: this area's port, satisfied by the area that owns the rows and
    the rule about which of them count (`ACC-R23`, `ACC-R28`). The span is this area's own —
    `INS-R17` reads this month to a day and three complete months read the 1st to the same day
    — so what crosses is rows between two days and nothing about which month holds them.
    """

    async def __call__(
        self, *, household_id: str, since: date, until: date
    ) -> list[SiftedTransaction]:
        """`INS-R17`, `INS-R21`: every row posted inside these two days a figure is made of."""
        ...


@runtime_checkable
class BillsReader(Protocol):
    """`INS-R07`, `INS-R15`: the household's bills and their price history, as the rules read
    them.

    `spendle.bills.adapters.insights.BillsForTheInsights` is what the composition root hands
    in: this area's port, satisfied by the area that owns the rows and the two readings a
    conversion would otherwise repeat — which of `BIL-R10`'s kinds is a subscription, and
    which of `BIL-R21`'s states excludes a bill from every rule. What crosses is
    `spendle.shared.domain.billing.BillsAsRead`, so the two areas name one shape for a bill
    and one for a price rather than four records that agree by hand.
    """

    async def all_for_the_insights(self, *, household_id: str) -> BillsAsRead:
        """`INS-R07`, `INS-R15`, `INS-R21`: every bill a rule may read, and the prices of each."""
        ...


@runtime_checkable
class TheFeesCategory(Protocol):
    """`INS-R20`: the category setup created as "Fees", which the categories area records
    (`CAT-R37`).

    `spendle.categories.adapters.defaults.SqlSetupCategories` is what the composition root
    hands in: this area's port, satisfied by the area that owns the row. What crosses is `(the
    category's id, the name it has now)` — the id, because that is what `INS-R20` tracks the
    rule by and what keeps the rule working when the category is renamed, and the current
    name, because that is what a sentence calls it — or nothing at all for a household that
    has deleted it, which is the silence `INS-R20` asks for.
    """

    async def find_by_default_name(
        self, default_name: str, *, household_id: str
    ) -> tuple[str, str] | None:
        """`CAT-R37`: the category setup made under this name, or nothing."""
        ...
