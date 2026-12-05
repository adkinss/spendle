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

from collections.abc import Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import date, datetime
from typing import Protocol, runtime_checkable

from spendle.insights.domain.engine import RuleReport, RunOutcome
from spendle.insights.domain.insight import Insight
from spendle.insights.domain.states import Act
from spendle.shared.domain.billing import BillsAsRead
from spendle.shared.domain.categorisation import SiftedTransaction
from spendle.shared.domain.syncing import SyncedData
from spendle.shared.domain.timezone import Zone
from spendle.shared.domain.viewer import Viewer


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
        self,
        *,
        household_id: str,
        since: date,
        until: date,
        member_id: str | None = None,
    ) -> list[SiftedTransaction]:
        """`INS-R17`, `INS-R21`: every row posted inside these two days a figure is made of.

        `member_id` narrows the read to the accounts that member may read (`ACC-R09`, `ACC-R11`),
        which is what a figure shown to *one* member needs: a dashboard panel is the reader's own
        (`DSH-R11`, `SPD-R12`), so the rows behind a baseline it draws are theirs too. A run passes
        none, because `INS-R07` has the rules read the household's data once — and a finding is a
        fact about the household rather than about whoever reads it, with `INS-R13` narrowing the
        *evidence* a member is shown rather than the analysis behind it.
        """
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
class InsightRuns(Protocol):
    """`INS-R09`, `INS-R10`: the engine's own runs — what one left behind, and when the last was.

    `spendle.insights.adapters.runs.SqlInsightRuns` is what the composition root hands in: the
    port is this area's own, satisfied by the adapter over `0017`'s `insight_runs`. It carries
    the two halves of one fact, as `spendle.sync.application.ports.SyncRuns` does: a run writes
    its record in the transaction that holds what it found, and the day's job reads it back to
    know whether today's run has happened. Nothing here decides "once a day" — that is
    `spendle.insights.domain.the_day`'s arithmetic, and this only answers the instant it is
    handed.
    """

    async def record(self, *, household_id: str, reports: Sequence[RuleReport]) -> None:
        """`INS-R10`: one row per rule of one run, and the reason for every rule that failed."""
        ...

    async def the_last_run_at(self, household_id: str) -> datetime | None:
        """`INS-R09`: when this household's engine last ran, or nothing when it never has."""
        ...


@runtime_checkable
class TheHouseholdOfTheDay(Protocol):
    """`INS-R09`, `OPS-R16`: whose day the day's run is for — the household, its zone and its hour.

    `spendle.identity.adapters.insights.TheHouseholdOfTheDayForTheInsights` is what the
    composition root hands in: this area's port, satisfied by the area that owns the row
    (`IDN-R01`). What crosses is `(the household's id, the zone its days are its own, the hour
    its day turns at)` — the id and the zone for the reason `TheHouseholdOfTheRun` records, and
    the hour because "once a day" is `INS-R09`'s and a day is the household's own: `SYN-R21`'s
    hour, the setting `OPS-R32` names, resolved in the zone `SPD-R06` keeps its dates in.

    A second port rather than a third fact on the run's, because the two are asked by different
    acts: a run reads the id and the zone and never the hour, and the day's job reads the one
    row once for the hour it needs.
    """

    async def the_one(self) -> tuple[str, Zone, int] | None:
        """`IDN-R01`, `SYN-R21`: the household, its own zone, and the hour its day turns at."""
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
class ReadableTransactions(Protocol):
    """`INS-R13`: which of the rows a finding cites sit in accounts this member may read.

    `spendle.accounts.adapters.insights.ReadableTransactionsForTheInsights` is what the composition
    root hands in: the port is this area's, and the rows and the rule are that area's — which
    accounts a member may read is `ACC-R09` with `ACC-R11`, and those are two sentences about its
    own table (`spendle.accounts.adapters.scope`). What crosses is ids in and ids out, so neither
    area names the other's records and neither reads the other's metadata: every adapter here reads
    its own tables and no one else's.


    An id that is not among the answer is either a row on an account the member may not read or a
    row that is not there at all, and `INS-R13` wants one answer for both: the finding is simply
    not returned, and nothing about why.
    """

    async def among(
        self, references: Sequence[str], *, household_id: str, member_id: str
    ) -> frozenset[str]:
        """`INS-R13`: these references, keeping the ones this member may read."""
        ...


@runtime_checkable
class ReadableBills(Protocol):
    """`INS-R13`: the same question for the bills a finding cites.

    A second port rather than a second method, because the rows are a second area's: `BIL-R36` is
    the bills area's rule about bills and accounts, so
    `spendle.bills.adapters.insights.ReadableBillsForTheInsights` is what answers this one. One port
    per area that owns a table is the arrangement `PLAN.md` section 3 gives every crossing here.
    """

    async def among(
        self, references: Sequence[str], *, household_id: str, member_id: str
    ) -> frozenset[str]:
        """`INS-R13`, `BIL-R36`: these references, keeping the bills this member may read."""
        ...


@runtime_checkable
class SyncedDataReader(Protocol):
    """`INS-R30`, `SPD-R24`: when the household's synced data was last written.

    `spendle.sync.adapters.insights.LastSyncForTheInsights` is what the composition root hands in:
    this area's port, satisfied by the area that owns the connections and by its own read of the
    last success (`SYN-R07`), so no adapter here reads another area's tables. What crosses is
    `spendle.shared.domain.syncing.SyncedData` — the record the forecast's own crossing already
    names — and nothing else about a connection: no name, no state and never a credential, because
    the freshness of synced data is every member's (`SPD-R24`) while a connection resource is an
    Owner's (`SYN-R01`).


    This is the one crossing of this area that is another area's *use case* over that area's own
    database rather than a reader built from a transaction's connection, because the fact is not a
    row of this area's to read: it is `SYN-R07`'s answer, already written where the syncs are.
    """

    async def the_last_successful_sync(self, *, viewer: Viewer) -> SyncedData:
        """`SYN-R07`, `INS-R30`: the household's most recent success, or nothing at all."""
        ...


@runtime_checkable
class InsightStates(Protocol):
    """`INS-R22` to `INS-R24`: one member's act on one finding, one row per member per finding.

    `spendle.insights.adapters.states.SqlInsightStates` is what the composition root hands in: the
    port is this area's own, satisfied by the adapter over `0015`'s `insight_states`, so an act is
    wired to a port rather than to a class (`tests/unit/test_layering.py`). What crosses is the
    domain's own record — an `Act` with the fingerprint it was set against — so the columns stay
    this adapter's business and the rule about which way a state turns stays the domain's.


    **A member acting twice has one row.** `INS-R22` makes a state one member's view of one finding,
    and the table's unique key is that pair, so writing an act over one already held moves the row
    it holds: the member has changed their mind rather than left two answers behind.
    """

    async def the_act_of(self, *, insight_id: str, member_id: str) -> Act | None:
        """`INS-R22`: this member's act on this finding, or nothing when they have not acted."""
        ...

    async def the_acts_of(self, *, household_id: str, member_id: str) -> Mapping[str, Act]:
        """`INS-R26`, `INS-R27`: every act this member has on this household's findings, by id.

        The list of 7.4c counts and orders *many* findings, so reading one act per row would be one
        query per finding; this is the same rows in one reading. The keys are the findings acted on,
        and a finding the member has no act on is simply not a key — which is `INS-R22`'s open.
        """
        ...

    async def set_the_act(self, *, insight_id: str, act: Act) -> None:
        """`INS-R22`: the act, written as this member's state of this finding."""
        ...


@runtime_checkable
class AuditTrail(Protocol):
    """`INS-R22`, `IDN-R51`: the trail every act of this area is appended to.

    `spendle.identity.adapters.audit.SqlAuditTrail` is what the composition root hands in, exactly
    as it is handed to the bills, accounts, categories and sync areas' databases: the trail is the
    identity area's table, and every area records its own acts on it. What crosses is the record's
    facts, never the table.
    """

    async def record(
        self,
        *,
        id: str,
        household_id: str,
        acting_member_id: str | None,
        kind: str,
        at: datetime,
        details: Mapping[str, object],
    ) -> None:
        """Append one act, and nothing here changes or removes one (`IDN-R52`)."""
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

    #: `INS-R22`: the members' acts on the household's findings, on the same connection, so an act
    #: and the trail record of it are one commit (`SPD-R26`).
    states: InsightStates

    #: `INS-R09`, `INS-R10`: this area's own runs, on the same connection the findings are written
    #: on, so a run and the record that it happened commit together or not at all (`SPD-R26`).
    insight_runs: InsightRuns

    #: `INS-R13`: the accounts area's answer about the rows a finding cites, built on this
    #: transaction's own connection so a read of the list asks it in the same reading it reads the
    #: findings in. Which accounts a member may read is not this area's to decide (`ACC-R09`,
    #: `ACC-R11`).
    readable_transactions: ReadableTransactions

    #: `INS-R13`, `BIL-R36`: the bills area's answer to the same question, handed in for the same
    #: reason — the rows are that area's table and the rule is its own.
    readable_bills: ReadableBills

    #: `INS-R30`: the sync area's answer to when its own data was last written, carried here so that
    #: every read answering with a finding names it without every constructor in this area — and
    #: every call site of every one of them — being handed one more thing.
    last_sync: SyncedDataReader

    #: `IDN-R51`: the trail, on the same connection, so the act a member made and the record of it
    #: commit together or not at all.
    audit: AuditTrail


@runtime_checkable
class Database(Protocol):
    """This area's database, as a series of transactions (`SPD-R26`).

    The insights area owns four tables of its own (`0015`, `0017`) and none of the rows a rule
    reads, so the one thing a transaction hands over is another area's reader: the composition
    root gives `spendle.categories.adapters.defaults.SqlSetupCategories` to the adapter that
    implements this, exactly as it gives `SqlIncomeCategories` to the bills and forecast areas'
    databases.
    """

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...
