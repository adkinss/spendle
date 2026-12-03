"""The forecast area's ports: what its reads need from outside itself (`PLAN.md` section 3).

A forecast is made of four kinds of figure and three of their inputs are other areas' rows: the
transactions a month's actual figures are made of and the categories they are grouped by (`004`),
the bills whose occurrences are the committed part (`005`), and the history a projection is
modelled from, which is those same transactions again. None of them is this area's to read, so each
crosses a port declared here and satisfied by the area that owns it — the arrangement every area of
this application uses, and the thing `tests/unit/test_layering.py` fails the build over.

**The actual figures are the categories area's own answer, read rather than rebuilt.** `FCT-R06`
makes a forecast's actual spending and income *the category totals* of `CAT-R29` and `CAT-R31`, and
`CAT-R34` and `SPD-R36` make them the same figures the categories endpoint and the dashboard's panel
return. So this area reads the one computation instead of writing a second arithmetic, and what
crosses the port is `spendle.shared.domain.totals.MonthTotals` — a record both areas can name, so
neither reaches into the other's layers for it. The two exclusions `FCT-R07` names are already made
by the time it arrives (`CAT-R30`), which is why no row crosses with a flag about it.
**A projection's inputs are the same two areas again, read for history rather than for now.** It
needs the three complete months behind the horizon taken apart category by category, and what the
household's bills expected in those months — so `CategoryMonthTotalsReader` and
`ExpectedOccurrencesReader` are the crossings the two above already are, read for the months a
projection is modelled from (`FCT-R15`, `FCT-R18`).
**The freshness of the synced input is a fifth crossing, and the sync area's.** `FCT-R30` asks a
forecast to state how fresh its synced input is, and the times a connection's calls left on it are
`SYN-R07`'s rows — so `SyncedDataReader` is this area's port satisfied by that area's own read, and
what crosses is `spendle.shared.domain.syncing.SyncedData`.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from spendle.shared.domain.commitments import CommittedOccurrence
from spendle.shared.domain.syncing import SyncedData
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import MonthCategories, MonthTotals
from spendle.shared.domain.viewer import Viewer


@runtime_checkable
class MonthTotalsReader(Protocol):
    """`FCT-R06`: the month's category totals, which the categories area computes.

    `spendle.categories.adapters.forecast.MonthTotalsForTheForecast` is what the composition root
    hands in: this area's port, satisfied by the area that owns the arithmetic, over that area's own
    transaction. The viewer is part of the question rather than something a caller passes ids for,
    because which accounts a figure covers is `ACC-R09`'s and `ACC-R11`'s rule and is made where
    those rules live (`FCT-R14`).
    """

    async def for_month(self, *, viewer: Viewer, month: YearMonth) -> MonthTotals:
        """`CAT-R29` to `CAT-R31`: one month's spending and income, in one viewer's own scope."""
        ...


@runtime_checkable
class CommittedOccurrencesReader(Protocol):
    """`FCT-R08`: the dates that count as committed money, which the bills area answers.

    `spendle.bills.adapters.forecast.CommittedOccurrencesForTheForecast` is what the composition
    root hands in: this area's port, satisfied by the area that owns the rows and the rule about
    which of them are still owed (`BIL-R20`, `BIL-R21`, `BIL-R30`). What crosses is
    `spendle.shared.domain.commitments.CommittedOccurrence` — a record both areas can name — and the
    viewer is part of the question rather than something a caller passes ids for, because which
    accounts a figure covers is `ACC-R09`'s and `ACC-R11`'s rule and is made where those rules live
    (`FCT-R14`).

    What is *not* asked here is which period a date falls in: that is `FCT-R08`'s own reading of a
    period, and `FCT-R11`'s overdue rule with it, and both are this area's
    (`spendle.forecast.domain.committed`).
    """

    async def committed_occurrences(self, *, viewer: Viewer) -> list[CommittedOccurrence]:
        """`BIL-R20`, `BIL-R21`, `BIL-R30`: every date the household still owes, in one scope.

        The amount each date carries is the one it was written expecting (`FCT-R12`), which
        `BIL-R35` moves on the open rows when a member accepts a price and leaves on the settled
        ones.
        """
        ...


@runtime_checkable
class CategoryMonthTotalsReader(Protocol):
    """`FCT-R15`: one month taken apart, which the categories area computes.

    `spendle.categories.adapters.forecast.CategoryMonthTotalsForTheForecast` is what the composition
    root hands in. It is the same one computation as `MonthTotalsReader`'s, narrowed the other way
    (`CAT-R34`, `SPD-R36`): a projection needs each category's own figure, because `FCT-R15`
    subtracts a category's commitment from that category's own average, and it needs the count the
    figures were made of, because `FCT-R18` reads a month of history by whether anything was counted
    in it at all.
    """

    async def per_category_for_month(self, *, viewer: Viewer, month: YearMonth) -> MonthCategories:
        """`CAT-R29`, `CAT-R31`: one month's figures, per category, in this viewer's scope."""
        ...


@runtime_checkable
class ExpectedOccurrencesReader(Protocol):
    """`FCT-R15`: what the household's bills expected, which the bills area answers.

    `spendle.bills.adapters.forecast.ExpectedOccurrencesForTheForecast` is what the composition root
    hands in: this area's port, satisfied by the area that owns the rows and the rule about which of
    a bill's dates count towards what a month cost
    (`spendle.bills.domain.states.expected_by_the_bill`, whose own docstring names `FCT-R15`). What
    crosses is the record the committed dates cross as (`CommittedOccurrence`), and the viewer is
    part of the question for the same reason (`FCT-R14`).

    What is *not* asked here is which months an average covers: the three complete ones behind the
    horizon are `FCT-R15`'s own arithmetic, decided where the periods are
    (`spendle.forecast.domain.projected`), so this read answers with every date a bill expected and
    says nothing about where it goes.
    """

    async def expected_occurrences(self, *, viewer: Viewer) -> list[CommittedOccurrence]:
        """`FCT-R15`: every date a confirmed bill expected, paid or not, in this viewer's scope."""
        ...


@runtime_checkable
class SyncedDataReader(Protocol):
    """`FCT-R30`: when the household's synced data was last written, which the sync area answers.

    `spendle.sync.adapters.forecast.LastSyncForTheForecast` is what the composition root hands in:
    this area's port, satisfied by the area that owns the connections and the two times a call
    leaves on one (`SYN-R07`). What crosses is `spendle.shared.domain.syncing.SyncedData`.

    **No role is asked, and that is deliberate.** The connection *resource* is an Owner's
    (`SYN-R01`, `SYN-S01`), but the freshness of synced data is `SPD-R24`'s for every member and a
    forecast has to state it (`FCT-R30`) — and a forecast is readable by a Viewer as much as by an
    Owner (`FCT-R27`). So what this read answers with is one instant, and never a connection.
    """

    async def the_last_successful_sync(self, *, viewer: Viewer) -> SyncedData:
        """`SYN-R07`, `FCT-R30`: the household's most recent success, or nothing at all."""
        ...
