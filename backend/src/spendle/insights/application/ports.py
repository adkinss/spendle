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

from contextlib import AbstractAsyncContextManager
from datetime import date
from typing import Protocol, runtime_checkable

from spendle.insights.domain.engine import RunOutcome
from spendle.insights.domain.insight import Insight
from spendle.shared.domain.billing import BillsAsRead
from spendle.shared.domain.categorisation import SiftedTransaction
from spendle.shared.domain.timezone import Zone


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

    async def all_for_the_insights(self, *, household_id: str, zone: Zone) -> BillsAsRead:
        """`INS-R07`, `INS-R15`, `INS-R19`: the rows a rule may read, in the household's zone."""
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


@runtime_checkable
class TheHouseholdOfTheRun(Protocol):
    """`INS-R07`, `SPD-R05`: which household a run is for, and the zone its days are its own.

    `spendle.identity.adapters.insights.TheHouseholdForTheInsights` is what the composition root
    hands in: this area's port, satisfied by the area that owns the row (`IDN-R01`). What crosses is
    `(the household's id, the zone its days are its own)` — the id, because every other crossing is
    asked for one household and this is where the run learns which, and the zone, because
    `INS-R19`'s 60 days and `INS-R20`'s 90 are counted back from a day of the household's own
    (`SPD-R05`) rather than from an instant.

    An instance still to be set up answers nothing rather than a household made up by a read: there
    is no household to read another area's rows for, and `IDN-R10` has the application answer with
    setup in that state rather than with findings.
    """

    async def the_one(self) -> tuple[str, Zone] | None:
        """`IDN-R01`: the household, as its id and its own zone, or nothing while unset up."""
        ...


@runtime_checkable
class TheCategoriesOfTheHousehold(Protocol):
    """`INS-R17`: the household's categories, as the id each row carries and the name it has.

    `spendle.categories.adapters.insights.TheCategoriesForTheInsights` is what the composition
    root hands in: this area's port, satisfied by the area that owns the rows (`CAT-R01`).
    What crosses is `(the category's id, the name a member reads)` for every category of the
    household — the id, because that is what a transaction carries (`CAT-R33`) and what a
    finding is keyed by, and the name, because `INS-R17`'s sentence calls a category by it
    (`CAT-R02`).

    Which categories arrive is the household's own list rather than the ones with spending: a
    transaction names a category by id, and this is what turns that id into a name a member
    reads.
    """

    async def all_of_household(self, *, household_id: str) -> tuple[tuple[str, str], ...]:
        """`CAT-R02`, `CAT-R11`: every category of this household, as `(id, name)`, or nothing."""
        ...


@runtime_checkable
class Insights(Protocol):
    """`INS-R09`, `INS-R11`, `INS-R12`: this area's own rows, as the run reads them and writes them.

    `spendle.insights.adapters.store.SqlInsights` is what the composition root hands in: the port
    is this area's own, satisfied by the adapter over the three tables of `0015`, so a run is
    wired to a port rather than to a class and `tests/unit/test_layering.py` keeps it that way.
    What crosses is whole records — `Insight`s with their evidence, in and out — rather than
    rows, so the engine stays a function of records (`INS-R08`) and the tables stay this
    adapter's business.

    **The two calls are one run, in the order it makes them.** `known_of_household` is what the
    engine settles its findings against, and `save` is the answer it reaches: every run of
    `INS-R09` — after a sync, after an import, once a day, on demand — makes exactly those two,
    which is why they are one port rather than two.
    """

    async def known_of_household(self, household_id: str) -> list[Insight]:
        """`INS-R11`, `INS-R12`: every insight the household holds, the withdrawn ones included."""
        ...

    async def save(self, outcome: RunOutcome) -> None:
        """`INS-R11`, `INS-R12`: one run's answer, as this area's tables should now hold it."""
        ...


@runtime_checkable
class Repositories(Protocol):
    """Every repository one transaction hands over (`SPD-R26`)."""

    #: `INS-R20`: the categories area's reader of `CAT-R37`'s record, built on this transaction's
    #: own connection, so a run asks what the household's fees category is in the same reading it
    #: reads everything else in.
    fees_categories: TheFeesCategory

    #: `INS-R11`, `INS-R12`: this area's own store, on the same connection, so a run's read of what
    #: the household already holds and its write of what this run found commit together or not at
    #: all. Built per transaction like every adapter here, which is why the database needs the clock
    #: the store mints an evidence row's id from (`SPD-R05`).
    insights: Insights


@runtime_checkable
class Database(Protocol):
    """This area's database, as a series of transactions (`SPD-R26`).

    The insights area owns two tables of its own (`0015`) and none of the rows a rule reads, so the
    one thing a transaction hands over is another area's reader: the composition root gives
    `spendle.categories.adapters.defaults.SqlSetupCategories` to the adapter that implements this,
    exactly as it gives `SqlIncomeCategories` to the bills and forecast areas' databases.
    """

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...
