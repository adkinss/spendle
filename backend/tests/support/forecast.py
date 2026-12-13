"""Support for the forecast area's tests: the acts of `006`, over a real application.

A forecast has no route until the screens arrive (slice 6.6), so a test drives its acts rather than
a path — and the acts are assembled here exactly as `entrypoints/api.py` will assemble them. Nothing
is doubled: the store, the rules and the scope are the real ones, reached through the areas' own
wired databases, because `FCT-R06` makes a forecast's actual figures *the category totals* that area
computes (`CAT-R34`, `SPD-R36`) and `FCT-R08` makes its committed figures the dates the bills area
says are still owed (`BIL-R20`, `BIL-R21`, `BIL-R30`). What each port is satisfied by is the owning
area's own adapter for it, so the wiring here and the wiring in production are the same arrangement.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx

from spendle.accounts.adapters.database import create_database as create_accounts_database
from spendle.accounts.adapters.exporting import SqlTheAccountFiles
from spendle.accounts.adapters.forecast import (
    DepositRowsForTheForecast,
    StartingBalancesForTheForecast,
)
from spendle.accounts.adapters.imported import SqlImportedRows
from spendle.accounts.adapters.linked import SqlLinkedAccounts
from spendle.accounts.adapters.matchable import SqlMatchableTransactions
from spendle.accounts.adapters.recurring import SqlRecurringTransactions
from spendle.accounts.adapters.scope import SqlReadableAccounts
from spendle.accounts.adapters.synced import SqlSyncedRows
from spendle.accounts.application.forecast import ReadDepositRows, ReadStartingBalances
from spendle.bills.adapters.database import create_database as create_bills_database
from spendle.bills.adapters.exporting import SqlTheBillFiles
from spendle.bills.adapters.forecast import (
    CommittedOccurrencesForTheForecast,
    ExpectedOccurrencesForTheForecast,
)
from spendle.bills.adapters.matching import SqlBillMatching
from spendle.bills.application.forecast import ReadCommittedOccurrences, ReadExpectedOccurrences
from spendle.categories.adapters.choosing import SqlRuleCategories
from spendle.categories.adapters.forecast import (
    CategoryMonthTotalsForTheForecast,
    IncomeCategoryIdsForTheForecast,
    MonthTotalsForTheForecast,
)
from spendle.categories.adapters.income import SqlIncomeCategories
from spendle.forecast.application.actual import ReadActualFigures
from spendle.forecast.application.cashflow import ReadCashFlow
from spendle.forecast.application.committed import ReadCommittedAmounts
from spendle.forecast.application.forecast import ReadForecast
from spendle.forecast.application.projected import ReadProjectedAmounts
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.identity.adapters.households import SqlHouseholds
from spendle.identity.adapters.members import TheMemberNames
from spendle.shared.adapters.encryption import AesGcmCipher
from spendle.sync.adapters.database import create_database as create_sync_database
from spendle.sync.adapters.forecast import LastSyncForTheForecast
from spendle.sync.adapters.reported import SqlReportedNames
from spendle.sync.application.synced import ReadTheLastSuccessfulSync
from spendle.tags.adapters.on_transactions import SqlTransactionTags
from tests.support import api, categories
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

#: The instant these tests read a forecast at unless they say otherwise: the phase's own fixed clock
#: (`FCT-S01`), midnight UTC on 15 November 2026, which is the evening of the 14th where the
#: household is (`FCT-S02`).
NOW = datetime(2026, 11, 15, 0, 0, tzinfo=UTC)


@dataclass(frozen=True)
class Acts:
    """The area's acts over one application, which is what a test drives instead of a route."""

    read_actual: ReadActualFigures
    read_committed: ReadCommittedAmounts
    read_projected: ReadProjectedAmounts
    read_cash_flow: ReadCashFlow
    read_forecast: ReadForecast


@asynccontextmanager
async def acts_on(database: TestDatabase, *, now: datetime = NOW) -> AsyncIterator[Acts]:
    """The acts of this area, over the areas' own wired databases (`PLAN.md` §3).

    The month's figures are the categories area's answer (`CAT-R29`, `CAT-R31`), the committed dates
    are the bills area's (`BIL-R20`, `BIL-R21`, `BIL-R30`) and the freshness of the synced input is
    the sync area's (`SYN-R07`), so each port is satisfied by the area that owns the reading and
    none is doubled. Every database is built the way the composition root builds it — over
    `database.url`, which makes them one application rather than three — and the sync one is built
    with the cipher and the trail, so the instant it answers with is one this application wrote.
    """
    async with categories.acts_on(database, now=now) as category_acts:
        bills = create_bills_database(
            database.url,
            trail=SqlAuditTrail,
            recurring=SqlRecurringTransactions,
            matchable_transactions=SqlMatchableTransactions,
            income_categories=SqlIncomeCategories,
            readable_accounts=SqlReadableAccounts,
            exporting=SqlTheBillFiles,
        )
        # `FCT-R30`: the freshness of the synced input is the sync area's own fact, so the read is
        # that area's use case over that area's database — built the way `entrypoints/api.py`
        # builds it, cipher and trail included, so the instant it answers with is one this
        # application really wrote.
        sync_database = create_sync_database(
            database.url,
            trail=SqlAuditTrail,
            cipher=AesGcmCipher(api.settings_for(database).encryption_key),
            linked=SqlLinkedAccounts,
            synced=SqlSyncedRows,
            imported=SqlImportedRows,
            members=TheMemberNames,
            households=SqlHouseholds,
            rules=SqlRuleCategories,
            matching=SqlBillMatching,
            readable=SqlReadableAccounts,
        )
        clock = FixedClock(now)
        actual = ReadActualFigures(
            clock=clock,
            month_totals=MonthTotalsForTheForecast(totals=category_acts.read_totals),
        )
        committed = ReadCommittedAmounts(
            clock=clock,
            committed_occurrences=CommittedOccurrencesForTheForecast(
                committed=ReadCommittedOccurrences(database=bills)
            ),
        )
        projected = ReadProjectedAmounts(
            clock=clock,
            category_totals=CategoryMonthTotalsForTheForecast(totals=category_acts.read_totals),
            expected_occurrences=ExpectedOccurrencesForTheForecast(
                expected=ReadExpectedOccurrences(database=bills)
            ),
        )
        # `FCT-R32` to `FCT-R37`: the income rows a schedule is read from, the accounts a balance
        # starts from and the income categories that mark a row as one — the accounts and categories
        # areas' own reads, over their own wired databases, exactly as the composition root hands
        # them, so nothing the running balance is made of is doubled here.
        accounts_database = create_accounts_database(
            database.url,
            trail=SqlAuditTrail,
            rules=SqlRuleCategories,
            matching=SqlBillMatching,
            reported_names=SqlReportedNames,
            exporting=SqlTheAccountFiles,
            transaction_tags=SqlTransactionTags,
        )
        cash_flow = ReadCashFlow(
            clock=clock,
            projected=projected,
            committed=committed,
            deposits=DepositRowsForTheForecast(
                deposits=ReadDepositRows(database=accounts_database)
            ),
            income_categories=IncomeCategoryIdsForTheForecast(categories=category_acts.read),
            starting_balances=StartingBalancesForTheForecast(
                starting_balances=ReadStartingBalances(database=accounts_database, clock=clock)
            ),
        )
        try:
            yield Acts(
                read_actual=actual,
                read_committed=committed,
                read_projected=projected,
                read_cash_flow=cash_flow,
                read_forecast=ReadForecast(
                    clock=clock,
                    actual=actual,
                    committed=committed,
                    projected=projected,
                    synced_data=LastSyncForTheForecast(
                        last_sync=ReadTheLastSuccessfulSync(database=sync_database)
                    ),
                ),
            )
        finally:
            await accounts_database.dispose()
            await sync_database.dispose()
            await bills.dispose()


#: `FCT-R31`: the route the screens call, named once so a test says the address and nothing else.
FORECAST_PATH = "/api/forecast"


async def read_forecast(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/forecast`: the whole answer, which every caller is handed from one computation."""
    return await client.get(FORECAST_PATH)
