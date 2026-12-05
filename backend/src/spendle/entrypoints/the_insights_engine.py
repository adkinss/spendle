"""The insights area's engine, composed once for both roots: `INS-R07`, `INS-R09`, `INS-R13`.

`INS-R09` has the engine run after each successful sync, and syncs happen in two processes: the API
process's manual sync (`POST /api/connections/{id}/sync`, `SYN-R22`) and the worker's day
(`RunDailySyncs`, `SYN-R21`). Both roots therefore have to hand a run to that act, and each would
otherwise assemble the same run, the same survey and the same five crossings twice over. This module
is that one assembly, in the one layer allowed to know every area at once (`PLAN.md` section 3;
`tests/support/layering.py` does not judge `entrypoints/`, which is the composition root).


Nothing here holds a row. What it makes is a `RunTheInsights` over databases the caller built, and
the caller keeps them, because they are the caller's to build and to dispose: `worker.py` builds
five of them for this alone, and `api.py` builds them anyway for its own routers.


`readable_bills_for_the_insights` is here for the same reason. `INS-R13` needs the bills area's
reader of its own rows handed the accounts area's reader of who may read an account, and that join
is the composition root's to make rather than an adapter's (`BIL-R36`, `ACC-R09`) — which is why it
is a function of this layer rather than of either area. `tests/support/insights.py` has a copy of
it, for the tests that build this area's database themselves instead of building the application.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters.database import SqlDatabase as AccountsDatabase
from spendle.accounts.adapters.insights import SiftedTransactionsForTheInsights
from spendle.accounts.adapters.scope import SqlReadableAccounts
from spendle.accounts.application.insights import ReadSiftedTransactions
from spendle.bills.adapters.database import SqlDatabase as BillsDatabase
from spendle.bills.adapters.insights import BillsForTheInsights, ReadableBillsForTheInsights
from spendle.bills.application.insights import ReadTheBillsForTheInsights
from spendle.categories.adapters.database import SqlDatabase as CategoriesDatabase
from spendle.categories.adapters.insights import TheCategoriesForTheInsights
from spendle.identity.adapters.database import SqlDatabase as IdentityDatabase
from spendle.identity.adapters.insights import TheHouseholdForTheInsights
from spendle.insights.adapters.database import SqlDatabase as InsightsDatabase
from spendle.insights.application.above_usual import ReadTheCategoriesAboveTheirUsual
from spendle.insights.application.ports import ReadableBills
from spendle.insights.application.run import RunTheInsights
from spendle.insights.application.survey import ReadTheSurvey
from spendle.shared.domain.clock import Clock


def the_insights_engine(
    *,
    household_database: IdentityDatabase,
    accounts_database: AccountsDatabase,
    categories_database: CategoriesDatabase,
    bills_database: BillsDatabase,
    insights_database: InsightsDatabase,
    clock: Clock,
) -> RunTheInsights:
    """`INS-R07`, `INS-R09`: one run over the household's stored data, as both roots hand it over.

    The household is read from the identity area's own row, because both the run and the survey need
    it — the run for the id every other crossing is asked for, and the survey for the zone its days
    are its own in (`SPD-R05`) — and the four crossings are each the area that owns those rows: the
    bills area's own read of its bills, prices and candidates, the accounts area's own read of the
    rows a figure is made of, the categories area's own list, and this area's own database, which is
    where the answer is written (`INS-R14` — a run changes nothing of anyone else's).
    """
    household = TheHouseholdForTheInsights(database=household_database)
    return RunTheInsights(
        household=household,
        survey=ReadTheSurvey(
            household=household,
            bills=BillsForTheInsights(read=ReadTheBillsForTheInsights(database=bills_database)),
            transactions=SiftedTransactionsForTheInsights(
                sifted=ReadSiftedTransactions(database=accounts_database)
            ),
            categories=TheCategoriesForTheInsights(database=categories_database),
            database=insights_database,
            clock=clock,
        ),
        database=insights_database,
        clock=clock,
    )


def the_categories_above_their_usual(
    *,
    household_database: IdentityDatabase,
    accounts_database: AccountsDatabase,
    categories_database: CategoriesDatabase,
    clock: Clock,
) -> ReadTheCategoriesAboveTheirUsual:
    """`INS-R17`, `DSH-R20`: the read behind the one fact a dashboard panel is told.

    Not part of a run and not a route of this area's: the dashboard's Categorized Spending panel
    draws a mark against a row past the household's own usual (`DSH-R10`), so `api.py` hands this
    read to `AboveUsualForTheDashboard` — this area's answer to the dashboard's own port. It is
    assembled here rather than inline in `api.py` for the reason the run's survey is: the four
    crossings are the same ones built the same way, and a second assembly of them in one root would
    be a second place they could drift.
    """
    return ReadTheCategoriesAboveTheirUsual(
        household=TheHouseholdForTheInsights(database=household_database),
        transactions=SiftedTransactionsForTheInsights(
            sifted=ReadSiftedTransactions(database=accounts_database)
        ),
        categories=TheCategoriesForTheInsights(database=categories_database),
        clock=clock,
    )


def readable_bills_for_the_insights(connection: AsyncConnection) -> ReadableBills:
    """`INS-R13`, `BIL-R36`: the bills area's answer about its own rows, with the accounts
    area's own reader of who may read an account handed to it.


    The bills adapter takes a `ReadableAccounts` rather than building one, because `BIL-R36` is that
    area's rule about its own bills and `ACC-R09` is the accounts area's about its own accounts — so
    the join between the two is this layer's, and `tests/unit/test_layering.py` is what keeps an
    adapter from making it instead.
    """
    return ReadableBillsForTheInsights(connection, readable=SqlReadableAccounts(connection))
