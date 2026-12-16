"""`python -m spendle.entrypoints.worker`: the worker process (`OPS-R01`, `OPS-R12`).

The process that runs what nobody clicks for. It reads the settings and refuses to start on one it
cannot use, exactly as the API process does (`OPS-R02`), asks the same question about the schema
before it works rather than after (`OPS-R06`), points the log at the container's own output
(`OPS-R37`), and then runs the day's syncs (`SYN-R21`) — and goes on running them, because a job
that ran once and stopped would never reach tomorrow's hour.

**All four jobs are here, and the machinery around them is `OPS-R12` to `OPS-R15`'s.** The
requirement names four jobs a worker runs: the daily sync, the insights run, the backup and the
retention pass. All four run here since slice 9.4 — the backup and the retention pass arrived with
the work they are — and what is *around* each of them is the same: the schedule and the pass
(`spendle.operations.application.RunTheScheduledJobs`), the lock that keeps one run of one job at a
time however many workers are running, the run missed while the instance was stopped caught up
once, and the record of each run with the words it failed with.

The jobs' times are the household's two hours (`OPS-R16`, `OPS-R32`): the sync and the insights run
at the sync hour, and the backup and the retention pass at the backup hour. The insights job arrives
twice over: a scheduled sync is a sync, and `INS-R09` has the engine run after each successful one,
so the day's sync would otherwise store rows nobody made findings from; and `INS-R09`'s once-a-day
moment is the job itself, which runs the engine once the household's own hour has come. Both are the
same work, handed to the pass as two jobs of `OPS-R12`'s list — and every job's time is computed in
the household's own zone (`SPD-R06`).

The API process's two seams are here for the same reason they are there. `clock` pins "now", so a
test drives a pass at an instant of its own choosing (`FCT-R03`), and `sleeper` records the retry
waits rather than spending them (`SYN-R42`).
"""

from __future__ import annotations

import asyncio
import os
import sys
from dataclasses import dataclass

from spendle.accounts.adapters.candidates import SqlRuleCandidates
from spendle.accounts.adapters.categorised import SqlCategorisedRows
from spendle.accounts.adapters.database import create_database as create_accounts_database
from spendle.accounts.adapters.exporting import SqlTheAccountFiles
from spendle.accounts.adapters.imported import SqlImportedRows
from spendle.accounts.adapters.insights import ReadableTransactionsForTheInsights
from spendle.accounts.adapters.known import SqlKnownAccounts
from spendle.accounts.adapters.linked import SqlLinkedAccounts
from spendle.accounts.adapters.matchable import SqlMatchableTransactions
from spendle.accounts.adapters.recurring import SqlRecurringTransactions
from spendle.accounts.adapters.scope import SqlReadableAccounts
from spendle.accounts.adapters.synced import SqlSyncedRows
from spendle.accounts.adapters.totals import SqlCountedTransactions
from spendle.accounts.adapters.waiting import SqlWaitingTransactions
from spendle.bills.adapters.categorised import SqlBillsForCategories
from spendle.bills.adapters.database import create_database as create_bills_database
from spendle.bills.adapters.exporting import SqlTheBillFiles
from spendle.bills.adapters.matching import SqlBillMatching
from spendle.categories.adapters.choosing import SqlRuleCategories
from spendle.categories.adapters.database import create_database as create_categories_database
from spendle.categories.adapters.defaults import SqlSetupCategories
from spendle.categories.adapters.exporting import SqlTheCategoryFiles
from spendle.categories.adapters.income import SqlIncomeCategories
from spendle.categories.adapters.starting import SqlStartingCategories
from spendle.entrypoints.starting import (
    follow_the_households_log_detail,
    refusal_to_start_over_the_schema,
)
from spendle.entrypoints.the_backups import keep_the_last_fourteen, take_a_backup
from spendle.entrypoints.the_insights_engine import (
    readable_bills_for_the_insights,
    the_insights_engine,
)
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.identity.adapters.database import create_database as create_identity_database
from spendle.identity.adapters.exporting import SqlTheHouseholdFiles
from spendle.identity.adapters.households import SqlHouseholds
from spendle.identity.adapters.insights import TheHouseholdOfTheDayForTheInsights
from spendle.identity.adapters.members import TheMemberNames
from spendle.identity.adapters.schedule import TheHouseholdToScheduleFor
from spendle.identity.application.household_settings import ReadTheLogDetail
from spendle.insights.adapters.after_a_sync import TheInsightsRunAfterASync
from spendle.insights.adapters.database import create_database as create_insights_database
from spendle.insights.application.the_day import RunTheDaysInsights
from spendle.operations.adapters.environment import Settings, read_settings
from spendle.operations.adapters.job_runs import create_jobs_database
from spendle.operations.adapters.locks import PostgresJobLock
from spendle.operations.adapters.logging import configure_logging
from spendle.operations.application.jobs import RunTheScheduledJobs, ScheduledJob
from spendle.operations.domain.jobs import JobName, JobOutcome
from spendle.shared.adapters.encryption import AesGcmCipher
from spendle.shared.domain.clock import Clock, SystemClock
from spendle.shared.domain.errors import InvalidSetting
from spendle.shared.domain.log_detail import LogDetail
from spendle.sync.adapters.database import create_database as create_sync_database
from spendle.sync.adapters.insights import LastSyncForTheInsights
from spendle.sync.adapters.paypal import PayPalProvider
from spendle.sync.adapters.plaid import PlaidProvider
from spendle.sync.adapters.reported import SqlReportedNames
from spendle.sync.adapters.simplefin import SimpleFinProvider
from spendle.sync.application.retrying import Sleeper, wait_for
from spendle.sync.application.scheduling import RunDailySyncs
from spendle.sync.application.synced import ReadTheLastSuccessfulSync
from spendle.sync.application.syncing import SynchroniseConnection
from spendle.sync.domain.paypal import LIVE_BASE, base_address
from spendle.sync.domain.plaid import check_redirect_uri, plaid_base
from spendle.tags.adapters.on_categories import SqlChosenRowsTags, SqlTiedTags
from spendle.tags.adapters.on_transactions import SqlTransactionTags

REFUSED_TO_START = 2
#: How often a pass is made. The schedule decides what is owed (`OPS-R14`), so passing more often
#: than daily starts nothing extra — and a connection that today's pass found inside the hour
#: between requests (`SYN-R22`) is picked up by a later one rather than losing its day. Five minutes
#: is well inside the fifteen `OPS-R14` gives a run missed while the instance was stopped, and a
#: start makes its first pass at once, so a restart catches up inside that pass.
PASS_SECONDS = 300


@dataclass(frozen=True)
class TheDaysWork:
    """`OPS-R12`: the day's work — the jobs, the pass that runs them, and the log switch."""

    #: `SYN-R21`: the day's syncs, each of which runs the engine after it succeeds (`INS-R09`).
    syncs: RunDailySyncs
    #: `INS-R09`: the engine's own day, which runs it once the household's hour has come.
    insights: RunTheDaysInsights
    #: `OPS-R12` to `OPS-R15`: the pass — the schedule, the lock, the record and the catch-up.
    scheduled: RunTheScheduledJobs
    #: `OPS-R38`: the household's own logging switch, which a start reads.
    log_detail: ReadTheLogDetail
    #: `OPS-R38`: the holder that switch moves, which the log this process writes reads per line.
    detail: LogDetail

    async def start(self) -> bool:
        """`OPS-R38`: the act before the first pass — the household's own log level, read once.

        It is here rather than inside the loop for two reasons: the loop never returns, so this is
        the part of a start a test can ask, and it is the *whole* of what a start does about the
        log, which keeps the switch in one place rather than one per pass.
        """
        return await follow_the_households_log_detail(
            read_log_detail=self.log_detail, detail=self.detail
        )

    async def __call__(self) -> tuple[JobOutcome, ...]:
        """`OPS-R12`: one pass of the worker, and what it came to for each job of the schedule.

        The two job objects are kept beside the pass rather than only inside it, because a test of
        one job's own rules asks that job: what a pass does *around* a job is this slice's, and what
        a job does with its own day is the area's that owns it.
        """
        return await self.scheduled()


def build_the_days_work(
    settings: Settings,
    *,
    clock: Clock | None = None,
    sleeper: Sleeper | None = None,
    detail: LogDetail | None = None,
) -> TheDaysWork:
    """The day's work, built from `settings` — the worker's own composition root (`PLAN.md` §3).

    Nothing here is built for a viewer, because a scheduled run is nobody's act (`SYN-R21`): the act
    is assembled with the same bank, the same cipher and the same trail the API process hands
    it, and the household is what scopes every read it makes.

    `INS-R09` is why both jobs are built together and why the six databases are built once. A
    scheduled sync is a sync, so the engine runs after it; a new day is also a moment of the
    engine's, so the day has a job of its own; and both need the same run over the same five
    databases, which is why the engine is assembled once, in
    `spendle.entrypoints.the_insights_engine`, and handed to the two. The engine reads five
    areas' rows: the identity area's household and its zone, the accounts area's rows a figure
    is made of, the categories area's list and its record of the fees category, and the bills
    area's bills, prices and candidates. Each database is built the way `api.py` builds it,
    because a root builds what the acts it hands out need — and the two roots cannot disagree
    about the engine because they share its assembly.
    """
    clock = clock or SystemClock()
    sleeper = sleeper or wait_for
    database = create_sync_database(
        settings.database_url,
        trail=SqlAuditTrail,
        cipher=AesGcmCipher(settings.encryption_key),
        linked=SqlLinkedAccounts,
        synced=SqlSyncedRows,
        imported=SqlImportedRows,
        members=TheMemberNames,
        households=SqlHouseholds,
        rules=SqlRuleCategories,
        matching=SqlBillMatching,
        readable=SqlReadableAccounts,
    )
    bank = SimpleFinProvider(allow_local_addresses=settings.simplefin_allow_local_addresses)
    # `PPL-R03`: the day's PayPal reads go to the same one address the API process calls, judged by
    # the same rule — so a connection synced by the job and one synced by hand reach the same host.
    paypal_base = settings.paypal_api_base or LIVE_BASE
    if not settings.paypal_allow_local_addresses:
        paypal_base = base_address(paypal_base)
    paypal = PayPalProvider(
        base=paypal_base,
        allow_local_addresses=settings.paypal_allow_local_addresses,
        clock=clock,
    )
    # `PLD-R03`: the day's Plaid reads go to the same one address the API process calls, judged
    # by the same rule so the two processes refuse the same setting.
    plaid_address = plaid_base(settings.plaid_env, allow_local=settings.plaid_allow_local_addresses)
    check_redirect_uri(settings.plaid_redirect_uri, base=plaid_address)
    plaid = PlaidProvider(
        base=plaid_address,
        allow_local_addresses=settings.plaid_allow_local_addresses,
        redirect_uri=settings.plaid_redirect_uri,
    )
    # The insights area's engine (`007`, `INS-R09`): the five databases it reads through, each built
    # as the API process builds it, and the run itself over them.
    household_database = create_identity_database(
        settings.database_url,
        starting=lambda connection: SqlStartingCategories(connection, clock=clock),
        exporting=SqlTheHouseholdFiles,
    )
    accounts_database = create_accounts_database(
        settings.database_url,
        trail=SqlAuditTrail,
        rules=SqlRuleCategories,
        matching=SqlBillMatching,
        reported_names=SqlReportedNames,
        exporting=SqlTheAccountFiles,
        transaction_tags=SqlTransactionTags,
    )
    categories_database = create_categories_database(
        settings.database_url,
        trail=SqlAuditTrail,
        categorised=SqlCategorisedRows,
        billed=SqlBillsForCategories,
        accounts=SqlKnownAccounts,
        rule_transactions=SqlRuleCandidates,
        waiting_transactions=SqlWaitingTransactions,
        counted_transactions=SqlCountedTransactions,
        exporting=SqlTheCategoryFiles,
        # `TAG-R18` to `TAG-R20`: the tags a category's acts meet. The tags area's own adapter,
        # handed in here because a tag is that area's row (`013`) — the same arrangement the
        # accounts database has for the tags on a transaction.
        tied_tags=SqlTiedTags,
        chosen_rows_tags=SqlChosenRowsTags,
    )
    bills_database = create_bills_database(
        settings.database_url,
        trail=SqlAuditTrail,
        recurring=SqlRecurringTransactions,
        matchable_transactions=SqlMatchableTransactions,
        income_categories=SqlIncomeCategories,
        readable_accounts=SqlReadableAccounts,
        exporting=SqlTheBillFiles,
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
    engine = the_insights_engine(
        household_database=household_database,
        accounts_database=accounts_database,
        categories_database=categories_database,
        bills_database=bills_database,
        insights_database=insights_database,
        clock=clock,
    )
    syncs = RunDailySyncs(
        database=database,
        synchronise=SynchroniseConnection(
            database=database,
            provider=bank,
            paypal=paypal,
            plaid=plaid,
            clock=clock,
            sleeper=sleeper,
            insights=TheInsightsRunAfterASync(insights=engine),
        ),
        clock=clock,
    )
    insights = RunTheDaysInsights(
        database=insights_database,
        household=TheHouseholdOfTheDayForTheInsights(database=household_database),
        insights=engine,
        clock=clock,
    )
    return TheDaysWork(
        syncs=syncs,
        insights=insights,
        # `OPS-R12`'s four jobs: the sync and the engine at the household's sync hour, and the
        # backup and the retention pass at its backup hour (`OPS-R16`). The last two are the
        # assembly the operator's own command uses (`spendle.entrypoints.the_backups`), so a backup
        # taken by hand and one taken by the worker are the same backup — the same dump, the same
        # manifest and the same directory.
        scheduled=RunTheScheduledJobs(
            jobs=(
                ScheduledJob(name=JobName.SYNC, work=syncs),
                ScheduledJob(name=JobName.INSIGHTS, work=insights),
                ScheduledJob(name=JobName.BACKUP, work=take_a_backup(settings, clock=clock)),
                ScheduledJob(name=JobName.RETENTION, work=keep_the_last_fourteen(settings)),
            ),
            database=create_jobs_database(settings.database_url, clock=clock),
            household=TheHouseholdToScheduleFor(database=household_database),
            lock=PostgresJobLock(settings.database_url),
            clock=clock,
        ),
        # `OPS-R38`: the switch, read over the identity area's own database — the household's row is
        # that area's table, and this root is the only place that knows both the reader and the
        # holder. The holder is handed in, because the process that configures the log is the one
        # that keeps it (`main`), and a test may hand its own in to watch the switch move.
        log_detail=ReadTheLogDetail(database=household_database),
        detail=detail or LogDetail(),
    )


def main() -> int:
    """Run the day's work and go on running it, or refuse to start (`OPS-R02`, `OPS-R06`)."""
    try:
        settings = read_settings(os.environ)
    except InvalidSetting as refusal:
        # The log is not configured yet, and a refusal must be readable: straight to stderr.
        print(f"spendle refuses to start: {refusal}", file=sys.stderr)
        return REFUSED_TO_START

    # `OPS-R06` is about the application, and the application is both processes: a worker that
    # started over a schema it does not expect would fail every pass it ran, one job record at a
    # time, where a refusal says what is wrong once and in the same words the API uses.
    wrong_schema = refusal_to_start_over_the_schema(settings.database_url)
    if wrong_schema is not None:
        print(f"spendle refuses to start: {wrong_schema}", file=sys.stderr)
        return REFUSED_TO_START

    # `OPS-R37`, `OPS-R38`: the level this process writes at is `LOG_LEVEL` as a baseline and the
    # household's own setting on top of it, and the holder is the one the pass below reads the
    # setting into — the same arrangement the API process has, so the two write at one level.
    detail = LogDetail()
    configure_logging(level=settings.log_level, secrets=settings.secrets(), detail=detail)
    asyncio.run(_pass_after_pass(build_the_days_work(settings, detail=detail)))
    return 0


async def _pass_after_pass(work: TheDaysWork) -> None:
    """`OPS-R38`: the switch, then one pass after another, for as long as this process is up."""
    await work.start()
    while True:
        await work()
        await asyncio.sleep(PASS_SECONDS)


if __name__ == "__main__":
    raise SystemExit(main())
