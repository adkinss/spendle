"""`python -m spendle.entrypoints.worker`: the worker process (`OPS-R01`, `OPS-R12`).

The process that runs what nobody clicks for. It reads the settings and refuses to start on one it
cannot use, exactly as the API process does (`OPS-R02`), points the log at the container's own
output (`OPS-R37`), and then runs the day's syncs (`SYN-R21`) — and goes on running them, because
a job that ran once and stopped would never reach tomorrow's hour.


**What is here is slice 3.8's and slice 7.4g2's engine, and what is not is slice 9.3's.** `OPS-R12`
names four jobs a worker runs: the daily sync, the insights run, the backup and the retention pass.
Three of the
four have no spec of their own yet, so a four-job loop built now would be inventing them; what
this module has is the sync's job, run by the process the other three will join. The insights run
is here for a different reason: a scheduled sync is a sync, and `INS-R09` has the engine run after
each successful one, so the day's sync would otherwise store rows nobody made findings from — and
the once-a-day job of `INS-R09`'s third moment is 7.4g3's. The job lock of
`OPS-R13`, the missed-run catch-up of `OPS-R14` and the failure record of `OPS-R15` are 9.3's as
well — and the sync does not need them to be correct: a pass starts nothing for a connection
already synced since its household's hour (`SYN-R21`), and the row a run is (`SYN-R27`) is what
refuses a second sync of one connection while the first is still going.


The API process's two seams are here for the same reason they are there. `clock` pins "now", so a
test drives a pass at an instant of its own choosing (`FCT-R03`), and `sleeper` records the retry
waits rather than spending them (`SYN-R42`).
"""

from __future__ import annotations

import asyncio
import os
import sys

from spendle.accounts.adapters.candidates import SqlRuleCandidates
from spendle.accounts.adapters.categorised import SqlCategorisedRows
from spendle.accounts.adapters.database import create_database as create_accounts_database
from spendle.accounts.adapters.insights import ReadableTransactionsForTheInsights
from spendle.accounts.adapters.known import SqlKnownAccounts
from spendle.accounts.adapters.linked import SqlLinkedAccounts
from spendle.accounts.adapters.matchable import SqlMatchableTransactions
from spendle.accounts.adapters.recurring import SqlRecurringTransactions
from spendle.accounts.adapters.scope import SqlReadableAccounts
from spendle.accounts.adapters.synced import SqlSyncedRows
from spendle.accounts.adapters.totals import SqlCountedTransactions
from spendle.accounts.adapters.waiting import SqlWaitingTransactions
from spendle.bills.adapters.database import create_database as create_bills_database
from spendle.bills.adapters.matching import SqlBillMatching
from spendle.categories.adapters.choosing import SqlRuleCategories
from spendle.categories.adapters.database import create_database as create_categories_database
from spendle.categories.adapters.defaults import SqlSetupCategories
from spendle.categories.adapters.income import SqlIncomeCategories
from spendle.categories.adapters.starting import SqlStartingCategories
from spendle.entrypoints.the_insights_engine import (
    readable_bills_for_the_insights,
    the_insights_engine,
)
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.identity.adapters.database import create_database as create_identity_database
from spendle.identity.adapters.households import SqlHouseholds
from spendle.insights.adapters.after_a_sync import TheInsightsRunAfterASync
from spendle.insights.adapters.database import create_database as create_insights_database
from spendle.operations.adapters.environment import Settings, read_settings
from spendle.operations.adapters.logging import configure_logging
from spendle.shared.adapters.encryption import AesGcmCipher
from spendle.shared.domain.clock import Clock, SystemClock
from spendle.shared.domain.errors import InvalidSetting
from spendle.sync.adapters.database import create_database as create_sync_database
from spendle.sync.adapters.insights import LastSyncForTheInsights
from spendle.sync.adapters.simplefin import SimpleFinProvider
from spendle.sync.application.retrying import Sleeper, wait_for
from spendle.sync.application.scheduling import RunDailySyncs
from spendle.sync.application.synced import ReadTheLastSuccessfulSync
from spendle.sync.application.syncing import SynchroniseConnection

REFUSED_TO_START = 2
#: How often a pass is made. The job decides what is owed (`SYN-R21`), so passing more often than
#: daily starts nothing extra — and a connection that today's pass found inside the hour between
#: requests (`SYN-R22`) is picked up by a later one rather than losing its day.
PASS_SECONDS = 300


def build_daily_syncs(
    settings: Settings, *, clock: Clock | None = None, sleeper: Sleeper | None = None
) -> RunDailySyncs:
    """The day's syncs, built from `settings` — the worker's own composition root (`PLAN.md` §3).

    Nothing here is built for a viewer, because a scheduled run is nobody's act (`SYN-R21`): the
    act is assembled with the same bank, the same cipher and the same trail the API process hands
    it, and the household is what scopes every read it makes.


    `INS-R09` is the second thing assembled, and it is why this function builds five more databases
    than it used to. A scheduled sync is a sync, so the engine runs after it, and the engine reads
    five areas' rows: the identity area's household and its zone, the accounts area's rows a figure
    is made of, the categories area's list and its record of the fees category, and the bills area's
    bills, prices and candidates. Each database is built the way `api.py` builds it, because a root
    builds what the acts it hands out need — and the engine itself is assembled once, in
    `spendle.entrypoints.the_insights_engine`, so the two roots cannot disagree about it.
    """
    clock = clock or SystemClock()
    sleeper = sleeper or wait_for
    database = create_sync_database(
        settings.database_url,
        trail=SqlAuditTrail,
        cipher=AesGcmCipher(settings.encryption_key),
        linked=SqlLinkedAccounts,
        synced=SqlSyncedRows,
        households=SqlHouseholds,
        rules=SqlRuleCategories,
        matching=SqlBillMatching,
    )
    bank = SimpleFinProvider(allow_local_addresses=settings.simplefin_allow_local_addresses)
    # The insights area's engine (`007`, `INS-R09`): the five databases it reads through, each built
    # as the API process builds it, and the run itself over them.
    household_database = create_identity_database(
        settings.database_url,
        starting=lambda connection: SqlStartingCategories(connection, clock=clock),
    )
    accounts_database = create_accounts_database(
        settings.database_url,
        trail=SqlAuditTrail,
        rules=SqlRuleCategories,
        matching=SqlBillMatching,
    )
    categories_database = create_categories_database(
        settings.database_url,
        trail=SqlAuditTrail,
        categorised=SqlCategorisedRows,
        accounts=SqlKnownAccounts,
        rule_transactions=SqlRuleCandidates,
        waiting_transactions=SqlWaitingTransactions,
        counted_transactions=SqlCountedTransactions,
    )
    bills_database = create_bills_database(
        settings.database_url,
        trail=SqlAuditTrail,
        recurring=SqlRecurringTransactions,
        matchable_transactions=SqlMatchableTransactions,
        income_categories=SqlIncomeCategories,
        readable_accounts=SqlReadableAccounts,
    )
    insights_database = create_insights_database(
        settings.database_url,
        trail=SqlAuditTrail,
        fees_categories=SqlSetupCategories,
        readable_transactions=ReadableTransactionsForTheInsights,
        readable_bills=readable_bills_for_the_insights,
        last_sync=LastSyncForTheInsights(last_sync=ReadTheLastSuccessfulSync(database=database)),
        clock=clock,
    )
    return RunDailySyncs(
        database=database,
        synchronise=SynchroniseConnection(
            database=database,
            provider=bank,
            clock=clock,
            sleeper=sleeper,
            insights=TheInsightsRunAfterASync(
                insights=the_insights_engine(
                    household_database=household_database,
                    accounts_database=accounts_database,
                    categories_database=categories_database,
                    bills_database=bills_database,
                    insights_database=insights_database,
                    clock=clock,
                )
            ),
        ),
        clock=clock,
    )


def main() -> int:
    """Run the day's syncs and go on running them, or refuse to start (`OPS-R02`)."""
    try:
        settings = read_settings(os.environ)
    except InvalidSetting as refusal:
        # The log is not configured yet, and a refusal must be readable: straight to stderr.
        print(f"spendle refuses to start: {refusal}", file=sys.stderr)
        return REFUSED_TO_START

    configure_logging(level=settings.log_level, secrets=settings.secrets())
    asyncio.run(_pass_after_pass(build_daily_syncs(settings)))
    return 0


async def _pass_after_pass(job: RunDailySyncs) -> None:
    """One pass, then another, for as long as this process is up (`SYN-R21`)."""
    while True:
        await job()
        await asyncio.sleep(PASS_SECONDS)


if __name__ == "__main__":
    raise SystemExit(main())
