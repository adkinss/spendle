"""`python -m spendle.entrypoints.api`: the API process (`OPS-R01`, `OPS-R09`). It reads the
settings, refuses to start on a setting it cannot use, points the log at the container's own
output, and serves the application until it is stopped.
"""

from __future__ import annotations

import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from starlette.middleware import Middleware
from starlette.types import Lifespan

from spendle.accounts.adapters.candidates import SqlRuleCandidates
from spendle.accounts.adapters.categorised import SqlCategorisedRows
from spendle.accounts.adapters.csv_file import CsvFiles as TheCsvFiles
from spendle.accounts.adapters.csv_writer import CsvWriter as TheCsvWriter
from spendle.accounts.adapters.database import SqlDatabase as AccountsDatabase
from spendle.accounts.adapters.database import create_database as create_accounts_database
from spendle.accounts.adapters.exporting import SqlTheAccountFiles, TheAccountsAnExportHolds
from spendle.accounts.adapters.forecast import (
    DepositRowsForTheForecast,
    StartingBalancesForTheForecast,
)
from spendle.accounts.adapters.imported import SqlImportedRows
from spendle.accounts.adapters.insights import ReadableTransactionsForTheInsights
from spendle.accounts.adapters.known import SqlKnownAccounts
from spendle.accounts.adapters.linked import SqlLinkedAccounts
from spendle.accounts.adapters.matchable import SqlMatchableTransactions
from spendle.accounts.adapters.ofx_file import OfxFiles as TheOfxFiles
from spendle.accounts.adapters.recurring import SqlRecurringTransactions
from spendle.accounts.adapters.scope import SqlReadableAccounts
from spendle.accounts.adapters.synced import SqlSyncedRows
from spendle.accounts.adapters.totals import SqlCountedTransactions
from spendle.accounts.adapters.waiting import SqlWaitingTransactions
from spendle.accounts.api.accounts import accounts_router
from spendle.accounts.api.imports import imports_router
from spendle.accounts.api.listings import listings_router
from spendle.accounts.api.paid_through import paid_through_router
from spendle.accounts.api.splits import splits_router
from spendle.accounts.api.tags import tags_router as transaction_tags_router
from spendle.accounts.api.transactions import transactions_router
from spendle.accounts.api.transfers import transfers_router
from spendle.accounts.application.accounts import (
    ArchiveAccount,
    ChangeVisibility,
    CreateAccount,
    DeleteAccount,
    GrantAccess,
    ReadAccount,
    ReadAccounts,
    ReadAccountTransactions,
    ReadGrants,
    ReadNetWorth,
    RenameAccount,
    RevokeGrant,
)
from spendle.accounts.application.exporting import ExportTransactionsCsv
from spendle.accounts.application.forecast import ReadDepositRows, ReadStartingBalances
from spendle.accounts.application.importing import (
    ImportCsvTransactions,
    ImportOfxTransactions,
    PreviewCsvImport,
    PreviewOfxImport,
)
from spendle.accounts.application.listing import ReadMonthFigures, ReadTransactions
from spendle.accounts.application.paid_through import (
    PAIR_REFUSALS as PAID_THROUGH_PAIR_REFUSALS,
)
from spendle.accounts.application.paid_through import (
    DismissPaidThroughSuggestion,
    LinkPaidThrough,
    ReadPaidThroughLink,
    ReadPaidThroughSuggestions,
    RemovePaidThroughLink,
)
from spendle.accounts.application.splits import (
    ReadTransactionSplits,
    RemoveTransactionSplits,
    SetTransactionSplits,
)
from spendle.accounts.application.tags import (
    AddTagToTransaction,
    ReadTransactionTags,
    RemoveTagFromTransaction,
)
from spendle.accounts.application.transactions import (
    CreateTransaction,
    DeleteTransaction,
    EditTransaction,
    ReadTransaction,
    RestoreTransaction,
)
from spendle.accounts.application.transfers import (
    DISMISS,
    LINK,
    AnswerSeveralTransferSuggestions,
    DismissTransferSuggestion,
    LinkTransfer,
    ReadTransferSuggestions,
    RemoveTransferLink,
)
from spendle.bills.adapters.categorised import SqlBillsForCategories
from spendle.bills.adapters.database import SqlDatabase as BillsDatabase
from spendle.bills.adapters.database import create_database as create_bills_database
from spendle.bills.adapters.exporting import SqlTheBillFiles, TheBillsAnExportHolds
from spendle.bills.adapters.forecast import (
    CommittedOccurrencesForTheForecast,
    ExpectedOccurrencesForTheForecast,
)
from spendle.bills.adapters.matching import SqlBillMatching
from spendle.bills.adapters.upcoming import TheUpcoming
from spendle.bills.api.bills import bills_router
from spendle.bills.api.candidates import candidates_router
from spendle.bills.api.dismissals import dismissals_router
from spendle.bills.api.occurrences import occurrences_router
from spendle.bills.api.prices import prices_router
from spendle.bills.application.bills import (
    AddBill,
    ChangeBill,
    ConfirmCandidate,
    DismissCandidate,
    PauseBill,
    ReadDismissals,
    ReadOneBill,
    RestoreCandidate,
    ResumeBill,
)
from spendle.bills.application.candidates import ReadCandidates
from spendle.bills.application.forecast import ReadCommittedOccurrences, ReadExpectedOccurrences
from spendle.bills.application.matching import ReadLinkCandidates, UnlinkTransaction
from spendle.bills.application.prices import (
    AcceptPriceChange,
    LinkTransaction,
    ReadPriceHistory,
)
from spendle.bills.application.states import (
    ReadBillsWithNextDates,
    ReadOccurrenceStates,
    ReadUpcoming,
    SkipOccurrence,
)
from spendle.categories.adapters.choosing import SqlRuleCategories
from spendle.categories.adapters.database import SqlDatabase as CategoriesDatabase
from spendle.categories.adapters.database import create_database as create_categories_database
from spendle.categories.adapters.defaults import SqlSetupCategories
from spendle.categories.adapters.exporting import SqlTheCategoryFiles, TheCategoriesAnExportHolds
from spendle.categories.adapters.forecast import (
    CategoryMonthTotalsForTheForecast,
    IncomeCategoryIdsForTheForecast,
    MonthTotalsForTheForecast,
)
from spendle.categories.adapters.income import SqlIncomeCategories
from spendle.categories.adapters.narration import CategoryNamesForTheNarration
from spendle.categories.adapters.starting import SqlStartingCategories
from spendle.categories.adapters.tags import CategoryNamesForTags
from spendle.categories.api.categories import categories_router
from spendle.categories.api.queue import review_queue_router
from spendle.categories.api.rules import rules_router
from spendle.categories.application.applications import (
    ApplyRule,
    CreateRuleFromATransaction,
    UndoRuleApplication,
)
from spendle.categories.application.categories import (
    CreateCategory,
    DeleteCategory,
    ReadCategories,
    ReadOneCategory,
    RecolorCategory,
    RenameCategory,
)
from spendle.categories.application.queue import (
    LEAVE_UNCATEGORIZED,
    SET_CATEGORY,
    AnswerReviewQueue,
    LeaveUncategorized,
    ReadReviewQueue,
)
from spendle.categories.application.rules import (
    CreateRule,
    DeleteRule,
    EditRule,
    ReadOneRule,
    ReadRules,
    SetRuleState,
)
from spendle.categories.application.totals import ReadMonthlyTotals
from spendle.dashboard.api.months import month_control_router
from spendle.dashboard.api.panels import panels_router
from spendle.dashboard.application.months import ReadMonthControl
from spendle.dashboard.application.panels import ReadPanel
from spendle.entrypoints.starting import (
    follow_the_households_log_detail,
    refusal_to_start_over_the_schema,
)
from spendle.entrypoints.the_insights_engine import (
    readable_bills_for_the_insights,
    the_categories_above_their_usual,
    the_insights_engine,
)
from spendle.forecast.adapters.dashboard import TheForecastForTheDashboard
from spendle.forecast.api.forecast import forecast_router
from spendle.forecast.application.actual import ReadActualFigures
from spendle.forecast.application.cashflow import ReadCashFlow
from spendle.forecast.application.committed import ReadCommittedAmounts
from spendle.forecast.application.forecast import ReadForecast
from spendle.forecast.application.projected import ReadProjectedAmounts
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.identity.adapters.database import SqlDatabase, create_database
from spendle.identity.adapters.exporting import SqlTheHouseholdFiles, TheHouseholdAnExportHolds
from spendle.identity.adapters.households import SqlHouseholds
from spendle.identity.adapters.members import TheMemberNames
from spendle.identity.adapters.narration import TheMembersForTheNarration
from spendle.identity.adapters.passwords import Argon2idHasher
from spendle.identity.api.asking import asking_for
from spendle.identity.api.audit import audit_router
from spendle.identity.api.gate import SetupGate
from spendle.identity.api.household import household_router
from spendle.identity.api.invite_links import invite_links_router
from spendle.identity.api.invites import invites_router
from spendle.identity.api.me import me_router
from spendle.identity.api.members import members_router
from spendle.identity.api.reset_links import reset_links_router
from spendle.identity.api.resets import resets_router
from spendle.identity.api.setup import setup_router
from spendle.identity.api.sign_in import sign_in_router
from spendle.identity.api.sign_out import sign_out_router
from spendle.identity.application.acceptance import AcceptInvitation, ReadInvitationLink
from spendle.identity.application.audit import ReadAuditTrail
from spendle.identity.application.household_settings import (
    ChangeHouseholdSettings,
    PreviewTheTimeZoneChange,
    ReadTheHouseholdSettings,
    ReadTheLogDetail,
)
from spendle.identity.application.instance import InstanceState
from spendle.identity.application.invitations import (
    CreateInvitation,
    ReadInvitations,
    RevokeInvitation,
)
from spendle.identity.application.members import (
    ChangeMemberRole,
    DeactivateMember,
    ReactivateMember,
    ReadMembers,
)
from spendle.identity.application.own_sessions import (
    EndOtherSessions,
    EndOwnSession,
    ReadOwnSessions,
)
from spendle.identity.application.password_change import ChangePassword
from spendle.identity.application.profile import ChangeOwnProfile
from spendle.identity.application.resets import (
    AskForReset,
    CreateResetLink,
    FulfilResetRequest,
    ReadResetLink,
    ReadResetRequests,
    SetPasswordFromReset,
)
from spendle.identity.application.setup import SetUpHousehold
from spendle.identity.application.sign_in import SignIn
from spendle.identity.application.sign_out import SignOut
from spendle.identity.application.who_is_asking import WhoIsAsking
from spendle.insights.adapters.above_usual import AboveUsualForTheDashboard
from spendle.insights.adapters.after_a_sync import TheInsightsRunAfterASync
from spendle.insights.adapters.after_an_import import TheInsightsRunAfterAnImport
from spendle.insights.adapters.database import SqlDatabase as InsightsDatabase
from spendle.insights.adapters.database import create_database as create_insights_database
from spendle.insights.adapters.narration import TheOpenInsightsForTheNarration
from spendle.insights.api.insights import insights_router
from spendle.insights.application.on_demand import RunTheInsightsOnDemand
from spendle.insights.application.states import (
    DismissTheInsight,
    ReadOneInsight,
    SnoozeTheInsight,
)
from spendle.insights.application.the_list import ReadTheList, ReadTheOpenOnes
from spendle.narration.adapters.database import SqlDatabase as NarrationDatabase
from spendle.narration.adapters.database import create_database as create_narration_database
from spendle.narration.adapters.hosts import SocketHostAddresses
from spendle.narration.adapters.openai import DEADLINE_SECONDS as NARRATION_DEADLINE
from spendle.narration.adapters.openai import OpenAiClients
from spendle.narration.api.calls import narration_calls_router
from spendle.narration.api.narrating import narration_router
from spendle.narration.api.preview import narration_preview_router
from spendle.narration.api.settings import narration_settings_router
from spendle.narration.application.calls import ReadTheCallRecords
from spendle.narration.application.narrating import AskForANarration, ReadTheLastNarration
from spendle.narration.application.preview import PreviewThePayload
from spendle.narration.application.settings import (
    ChangeTheNarrationSettings,
    ReadTheNarrationSettings,
    RequireRoomForANarration,
)
from spendle.narration.domain.settings import NarrationDefaults
from spendle.operations.adapters.archives import TheArchives
from spendle.operations.adapters.database import DatabaseProbe
from spendle.operations.adapters.environment import Settings, read_settings
from spendle.operations.adapters.logging import configure_logging
from spendle.operations.adapters.schema import SchemaProbe
from spendle.operations.api.app import create_app
from spendle.operations.api.exporting import exporting_router
from spendle.operations.api.headers import SecurityHeaders
from spendle.operations.application.exporting import ExportTheHousehold
from spendle.shared.adapters.encryption import AesGcmCipher
from spendle.shared.domain.clock import Clock, SystemClock
from spendle.shared.domain.errors import InvalidSetting
from spendle.shared.domain.log_detail import LogDetail
from spendle.shared.domain.viewer import Viewer
from spendle.sync.adapters.activity_file import ActivityFiles as TheActivityFiles
from spendle.sync.adapters.dashboard import TheSyncedDataForTheDashboard
from spendle.sync.adapters.database import SqlDatabase as SyncDatabase
from spendle.sync.adapters.database import create_database as create_sync_database
from spendle.sync.adapters.forecast import LastSyncForTheForecast
from spendle.sync.adapters.insights import LastSyncForTheInsights
from spendle.sync.adapters.paypal import PayPalProvider
from spendle.sync.adapters.plaid import PlaidProvider
from spendle.sync.adapters.reported import SqlReportedNames
from spendle.sync.adapters.simplefin import SimpleFinProvider
from spendle.sync.adapters.statement_file import StatementFiles as TheStatementFiles
from spendle.sync.api.connections import connections_router
from spendle.sync.api.feed import account_feed_router
from spendle.sync.api.importing import imports_router as paypal_imports_router
from spendle.sync.api.plaid import plaid_router
from spendle.sync.api.reported import reported_accounts_router
from spendle.sync.application.claim import ClaimConnection
from spendle.sync.application.connections import (
    AbandonConnection,
    DisconnectConnection,
    ReadConnections,
    RenameConnection,
    ValidateConnection,
)
from spendle.sync.application.feed import ReadTheFeedOfAnAccount
from spendle.sync.application.history import ReadRuns
from spendle.sync.application.importing import ImportAFile, PreviewAFile, TheReadings
from spendle.sync.application.mapping import (
    IgnoreReportedAccount,
    MapReportedAccount,
    MoveFeed,
    ReadReportedAccounts,
    UnmapReportedAccount,
)
from spendle.sync.application.paypal import (
    AddPayPalConnection,
    AddPayPalFileConnection,
    ReplacePayPalCredential,
)
from spendle.sync.application.plaid import (
    AskForALinkToken,
    AskForAnUpdateLinkToken,
    ConnectABank,
    EnterPlaidKeys,
    ReadPlaidKeys,
    ReconnectWithPlaid,
)
from spendle.sync.application.retrying import Sleeper, wait_for
from spendle.sync.application.synced import ReadTheLastSuccessfulSync
from spendle.sync.application.syncing import SynchroniseConnection
from spendle.sync.application.venmo import AddVenmoConnection
from spendle.sync.domain.paypal import LIVE_BASE, base_address
from spendle.sync.domain.plaid import check_redirect_uri, plaid_base
from spendle.tags.adapters.database import SqlDatabase as TagsDatabase
from spendle.tags.adapters.database import create_database as create_tags_database
from spendle.tags.adapters.exporting import SqlTheTagFiles, TheTagsAnExportHolds
from spendle.tags.adapters.on_categories import SqlChosenRowsTags, SqlTiedTags
from spendle.tags.adapters.on_transactions import SqlTransactionTags
from spendle.tags.api.tags import tags_router
from spendle.tags.application.tags import (
    CreateTag,
    DeleteTag,
    ReadTags,
    RecolorTag,
    RenameTag,
)

# The API listens here inside the instance. Only the web service publishes a port, and only on the
# loopback address (`OPS-R04`), so this port is never exposed.
API_PORT = 8000
REFUSED_TO_START = 2


def build(
    settings: Settings,
    *,
    clock: Clock | None = None,
    sleeper: Sleeper | None = None,
    log_detail: LogDetail | None = None,
    narration_deadline: float = NARRATION_DEADLINE,
) -> SecurityHeaders:
    """Configure the log and build the application from `settings`, without serving it. This is the
    composition root of `PLAN.md` section 3: the only place that knows an area's adapters, its use
    cases and its routes at once. Everything the application runs on is made here — the engines,
    the hasher, the clock — and both engines are disposed when the server stops, so the process
    leaves nothing behind. The clock is a parameter because it is the seam that pins "now"
    (`FCT-R03`): a test hands in a fixed one, and the process hands in nothing and gets the system
    clock. `sleeper` is the same kind of seam for `SYN-R42`'s retry waits, and the process waits
    for real: nothing is handed in and `retrying.wait_for` is what a sync calls between attempts.
    `narration_deadline` is the third (`D32`): the narration client's own thirty seconds, which a
    test that has to meet a deadline shortens rather than waiting for.
    """
    # `OPS-R38`: the logging switch is the household's own setting rather than the container's, so
    # the process keeps one holder for it, and this root hands the same one to the logging adapter
    # and to the use case that writes the setting. The lifespan reads the setting once, at startup;
    # a caller (a test) may hand its own in to watch the switch move.
    detail = log_detail or LogDetail()
    configure_logging(level=settings.log_level, secrets=settings.secrets(), detail=detail)
    probe = DatabaseProbe(settings.database_url)
    # `OPS-R09`: readiness confirms two parts, so the schema's revision is a probe beside the
    # database's rather than a second branch inside the same one (`PLAN.md` section 7, slice 0.4's
    # "the check is a list of named probes so the schema probe is an added element").
    schema = SchemaProbe(settings.database_url)
    clock = clock or SystemClock()
    # `CAT-R03`: setup writes the household's first categories, and the set is the categories
    # area's table, so this area's own writer is handed to the identity area's setup over its own
    # connection — the same arrangement the sync area's writers arrive by (`SYN-R34`).
    database = create_database(
        settings.database_url,
        starting=lambda connection: SqlStartingCategories(connection, clock=clock),
        exporting=SqlTheHouseholdFiles,
    )
    sleeper = sleeper or wait_for
    secret = settings.session_secret.encode("utf-8")
    hasher = Argon2idHasher()
    state = InstanceState(database)
    who = WhoIsAsking(database=database, clock=clock, secret=secret)
    # The accounts area's own transaction, the trail it writes through and the engine a new row's
    # category is chosen by: the identity area's writer and the categories area's engine over the
    # accounts connection, so a deletion and its record commit together (`SPD-R26`, `ACC-R07`) and
    # a transaction is stored with the category a rule gives it (`CAT-R16`). One trail, one
    # writer, two areas that append to it (`IDN-R51`). `reported_names` is the sync area's own
    # adapter (`ACC-R64`): the name a connection reported is that area's row (`003`), read here over
    # this transaction's connection so an account and what its bank calls it come back together.
    accounts_database = create_accounts_database(
        settings.database_url,
        trail=SqlAuditTrail,
        rules=SqlRuleCategories,
        matching=SqlBillMatching,
        reported_names=SqlReportedNames,
        exporting=SqlTheAccountFiles,
        # `ACC-R67` to `ACC-R70`: the tags one transaction carries. A tag is the tags area's row
        # (`013`), so that area's own adapter is handed in over this transaction's connection —
        # which is what makes a tag commit with the act that put it there, and the removal a
        # category change makes commit with the change (`SPD-R26`).
        transaction_tags=SqlTransactionTags,
    )
    # The sync area's own transaction, its cipher, and the same trail (`SYN-R09`, `SYN-R12`): the
    # credential is encrypted with the instance's key and read back only to call the bank, and a
    # disconnect writes its record on the very connection its delete commits on. The cipher is
    # built here and nowhere else — it is the one thing that may ever hold an Access URL. Slice
    # 3.5 hands in the second writer for the same reason: a mapping makes a Spendle account
    # (`SYN-R15`), the account is the accounts area's table, and `SqlLinkedAccounts` writes it on
    # this transaction's own connection — so the account and the mapping that names it commit
    # together.
    sync_database = create_sync_database(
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
    # The categories area's own transaction, with the six readers and writers that are not this
    # area's tables: the trail every act appends to (`CAT-R10`), the rows a delete moves and the
    # rows a rule's acts read and write (`CAT-R08`, `CAT-R23`), the rows the review queue holds
    # (`CAT-R24`), the account a rule's condition may name (`CAT-R13`), the rows a month's figures
    # are made of (`CAT-R29`) and the tags a category's acts meet (`TAG-R18` to `TAG-R20`). Each is
    # the other area's own adapter, handed in over this transaction's connection so that an act and
    # its record commit together (`SPD-R26`).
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
        # `TAG-R18` to `TAG-R20`: the tags tied to a category a delete moves, the tags a rule's
        # application is skipped for, and the tags a restored category takes off. A tag is the tags
        # area's row (`013`), so that area's own adapter is handed in — the arrangement
        # `transaction_tags` has for the accounts area.
        tied_tags=SqlTiedTags,
        # `TAG-R23`: the tags the queue's press adds to each chosen row. The same area's rows again,
        # over the act's own transaction, so a tag and the category the press sets commit together.
        chosen_rows_tags=SqlChosenRowsTags,
    )
    # `CAT-R34`'s one computation, built once and handed to every reader of it (`SPD-R36`): the
    # categories endpoint, and the forecast's actual figures and projections (`FCT-R06`, `FCT-R15`).
    # One object rather than three, so "one computation" is a fact about this root and not only
    # about the arithmetic: a month's figures cannot be answered two ways inside one answer.
    monthly_totals = ReadMonthlyTotals(database=categories_database)
    # The tags area's own transaction (`013`). Two things are not this area's: the trail every act
    # appends to (`TAG-R07`), and the names a tag's scope is drawn by (`TAG-R04`), which are the
    # categories area's own column and so are read through that area's own adapter. The scope's
    # name is read by that area's use case over its own transaction, exactly as the narration's
    # crossing reads it (`spendle.categories.adapters.narration`). `exporting` is this area's own
    # adapter (`OPS-R27`, `TAG-R21`), handed in like the rest so that the composition root builds
    # every database the same way.
    tags_database = create_tags_database(
        settings.database_url,
        trail=SqlAuditTrail,
        category_names=lambda _connection: CategoryNamesForTags(
            categories=ReadCategories(database=categories_database)
        ),
        exporting=SqlTheTagFiles,
    )
    # The bills area's own transaction (`005`). Five answers come in from other areas, and each is
    # that area's own adapter over this transaction's connection, so a bill and the rows it was
    # found among are one reading (`BIL-R01`), a payment and the transaction it was found for are
    # one act (`BIL-R25`), the mark a group is refused by is the categories area's own column
    # (`BIL-R06`), a member's scope and the bills they read are one answer (`BIL-R36`), and a
    # record commits with the act it records (`IDN-R51`, `BIL-R38`).
    bills_database = create_bills_database(
        settings.database_url,
        trail=SqlAuditTrail,
        recurring=SqlRecurringTransactions,
        matchable_transactions=SqlMatchableTransactions,
        income_categories=SqlIncomeCategories,
        readable_accounts=SqlReadableAccounts,
        exporting=SqlTheBillFiles,
    )
    # One bank for every act that talks to it (`SYN-R03`'s test-only setting, off in every
    # deployment), so a claim and a validation reach the same client.
    bank = SimpleFinProvider(allow_local_addresses=settings.simplefin_allow_local_addresses)
    # `PPL-R03`: the one address PayPal is called at, judged here because the rule belongs to the
    # sync area's domain and this root is the only layer allowed to reach into it. A value that is
    # neither of PayPal's two stops the start, naming the setting, unless the test-only exception of
    # `specs/014-paypal.md` section 4 is on — which is off in every deployment.
    paypal_base = settings.paypal_api_base or LIVE_BASE
    if not settings.paypal_allow_local_addresses:
        paypal_base = base_address(paypal_base)
    paypal = PayPalProvider(
        base=paypal_base,
        allow_local_addresses=settings.paypal_allow_local_addresses,
        clock=clock,
    )
    # `PLD-R03`: the one address Plaid is called at, judged by the same kind of rule. A
    # `PLAID_ENV` that is neither `production` nor `sandbox` stops the start naming the setting,
    # unless the test-only exception of `specs/016-plaid.md` section 4 is on, which is off in
    # every deployment. The one client is handed to every act that calls Plaid, so the address
    # they call is the setting's alone.
    plaid_address = plaid_base(settings.plaid_env, allow_local=settings.plaid_allow_local_addresses)
    # `PLD-R06`: a redirect URI that is not `https` refuses the start while Plaid is Production.
    check_redirect_uri(settings.plaid_redirect_uri, base=plaid_address)
    plaid = PlaidProvider(
        base=plaid_address,
        allow_local_addresses=settings.plaid_allow_local_addresses,
        redirect_uri=settings.plaid_redirect_uri,
    )
    # The insights area's own transaction (`007`, 7.4g1). Four answers come in from other areas —
    # the categories area's record of the name setup gave the fees category (`CAT-R37`, `INS-R20`),
    # the accounts and bills areas' answers about which of a finding's rows this member may read
    # (`INS-R13`), and the identity area's trail, so a member's act and the record of it commit
    # together (`IDN-R51`). Three are adapters built per transaction; the fourth and fifth are the
    # reads that are another area's *use case* or another area's rule joined to ours:
    # `LastSyncForTheInsights` is the sync area's use case over the database built above
    # (`SYN-R07`, `INS-R30`), and the bills area's reader is handed the accounts area's reader of
    # who may read an account, which is the one join here and the reason
    # `_readable_bills_for_the_insights` is a function of this module.
    insights_database = create_insights_database(
        settings.database_url,
        trail=SqlAuditTrail,
        fees_categories=SqlSetupCategories,
        readable_transactions=ReadableTransactionsForTheInsights,
        readable_bills=readable_bills_for_the_insights,
        last_sync=LastSyncForTheInsights(
            last_sync=ReadTheLastSuccessfulSync(database=sync_database)
        ),
        clock=clock,
    )
    # `INS-R09`: the engine, and the three moments this process can see it run at. The run itself is
    # assembled once for both roots (`spendle.entrypoints.the_insights_engine`), because the day's
    # sync in the worker runs it too; the two events here are a sync that succeeded and a file that
    # was stored, and the two crossings stand in front of the one run.
    insights = the_insights_engine(
        household_database=database,
        accounts_database=accounts_database,
        categories_database=categories_database,
        bills_database=bills_database,
        insights_database=insights_database,
        clock=clock,
    )
    after_a_sync = TheInsightsRunAfterASync(insights=insights)
    after_an_import = TheInsightsRunAfterAnImport(insights=insights)

    async def viewer_for(request: Request, *, writes: bool = False) -> Viewer:
        """The accounts routes' way of asking who is asking: the identity area's rules, the viewer.
        `IDN-R48` and `IDN-R41` are the identity area's, so resolving a request stays there; what
        crosses into the accounts area is the `Viewer`, which is `shared/domain`'s value.
        Assembling the two is this function's job and nobody else's, which is what keeps the areas
        apart.
        """
        asking = await asking_for(request, who=who, writes=writes)
        return asking.viewer

    # The forecast area's own acts, built once and handed to both routes that read them (`FCT-R31`).
    # `ReadForecast` is `006` section 3.6's one answer and `ReadCashFlow` is section 3.7's; the
    # dashboard's panels read them through the forecast area's own adapter, and this route serves
    # the answer on the wire — so a panel's figure and the forecast endpoint's figure are one
    # computation rather than two that agree today (`FCT-R26`, `FCT-R31`, `SPD-R36`). The parts the
    # two share are the same objects, which makes the running balance the same arithmetic the
    # periods are made of rather than a fifth one beside them.
    the_actual_read = ReadActualFigures(
        clock=clock,
        month_totals=MonthTotalsForTheForecast(totals=monthly_totals),
    )
    the_committed_read = ReadCommittedAmounts(
        clock=clock,
        committed_occurrences=CommittedOccurrencesForTheForecast(
            committed=ReadCommittedOccurrences(database=bills_database)
        ),
    )
    the_projected_read = ReadProjectedAmounts(
        clock=clock,
        category_totals=CategoryMonthTotalsForTheForecast(totals=monthly_totals),
        expected_occurrences=ExpectedOccurrencesForTheForecast(
            expected=ReadExpectedOccurrences(database=bills_database)
        ),
    )
    the_forecast_read = ReadForecast(
        clock=clock,
        actual=the_actual_read,
        committed=the_committed_read,
        projected=the_projected_read,
        synced_data=LastSyncForTheForecast(
            last_sync=ReadTheLastSuccessfulSync(database=sync_database)
        ),
    )
    the_cash_flow_read = ReadCashFlow(
        clock=clock,
        projected=the_projected_read,
        committed=the_committed_read,
        deposits=DepositRowsForTheForecast(deposits=ReadDepositRows(database=accounts_database)),
        income_categories=IncomeCategoryIdsForTheForecast(
            categories=ReadCategories(database=categories_database)
        ),
        starting_balances=StartingBalancesForTheForecast(
            starting_balances=ReadStartingBalances(database=accounts_database, clock=clock)
        ),
    )
    the_forecast_for_the_dashboard = TheForecastForTheDashboard(
        forecast=the_forecast_read, cash_flow=the_cash_flow_read
    )
    # The narration area's own transaction (`010`, slice 10.2): the four settings `LLM-R03` names,
    # the switch `LLM-R01` keeps off, the record each call leaves (`LLM-R24`) and the trail every
    # change is recorded in (`LLM-R05`). The cipher is the one the bank's credential is written with
    # (`SYN-R09`, `LLM-R08`) — the key that guards both is the instance's own — and the household's
    # zone comes from the identity area, because the day `LLM-R10` counts is the household's own.
    # The environment's `LLM_*` values are the *seed* a new household reads and not the settings
    # themselves (`D31`): the stored row is what an Owner changes, and the switch is only ever
    # there.
    narration_database = create_narration_database(
        settings.database_url,
        trail=SqlAuditTrail,
        cipher=AesGcmCipher(settings.encryption_key),
        households=SqlHouseholds,
        members=TheMembersForTheNarration,
    )
    narration_defaults = NarrationDefaults(
        base_url=settings.llm_base_url or "",
        model=settings.llm_model or "",
        daily_limit=settings.llm_daily_limit,
    )
    # The payload's five reads (`010`, slice 10.3), each of them the area that owns the figure and
    # each of them the very object another reader is handed: the categories area's one computation
    # of a month (`CAT-R34`), the forecast's own answer and the pay period in progress (`FCT-R26`,
    # `FCT-R33`), the bills area's next thirty days (`BIL-R33`), the household's category names
    # (`CAT-R11`) and the insights that are open for the member asking (`INS-R12`). No figure is
    # computed here — `LLM-R12` makes the payload one function's answer from summary figures — so
    # what the body an Owner approves holds and what the panels and the endpoints beside it hold
    # are one computation rather than several that agree today (`SPD-R36`).
    the_payload_preview = PreviewThePayload(
        clock=clock,
        categories=CategoryMonthTotalsForTheForecast(totals=monthly_totals),
        forecast=the_forecast_for_the_dashboard,
        bills=TheUpcoming(upcoming=ReadUpcoming(database=bills_database, clock=clock)),
        category_names=CategoryNamesForTheNarration(
            categories=ReadCategories(database=categories_database)
        ),
        insights=TheOpenInsightsForTheNarration(
            open_ones=ReadTheOpenOnes(database=insights_database, clock=clock)
        ),
    )
    # The narration itself (`010`, slice 10.4): the request that reaches the provider through the
    # port of 10.1, the answer checked against the body's own amounts (`LLM-R19`), the reuse of what
    # is already stored (`LLM-R18`) and the record each call leaves (`LLM-R24`). The client is built
    # per call from the stored settings, because an Owner can change the address, the model or the
    # key between two narrations — and the key is read by that factory rather than by a use case, so
    # no rule ever holds it (`LLM-R08`).
    the_narration_clients = OpenAiClients(database=narration_database, deadline=narration_deadline)
    require_room_for_a_narration = RequireRoomForANarration(
        database=narration_database, clock=clock
    )
    ask_for_a_narration = AskForANarration(
        clock=clock,
        database=narration_database,
        clients=the_narration_clients,
        preview=the_payload_preview,
        require_room=require_room_for_a_narration,
    )

    return create_app(
        settings,
        probes=[probe, schema],
        # `PLD-R05`: the policy names the one Plaid host this instance calls.
        plaid_api_host=plaid_address,
        routers=[
            setup_router(
                state=state,
                set_up=SetUpHousehold(
                    database=database,
                    hasher=hasher,
                    clock=clock,
                    secret=secret,
                    default_sync_hour=settings.default_sync_hour,
                    default_backup_hour=settings.default_backup_hour,
                ),
                default_time_zone=settings.default_time_zone,
            ),
            sign_in_router(
                sign_in=SignIn(database=database, hasher=hasher, clock=clock, secret=secret)
            ),
            sign_out_router(sign_out=SignOut(database=database, clock=clock, secret=secret)),
            me_router(
                who=who,
                read_sessions=ReadOwnSessions(database=database),
                end_session=EndOwnSession(database=database),
                end_others=EndOtherSessions(database=database),
                change_profile=ChangeOwnProfile(database=database),
                change_password=ChangePassword(database=database, hasher=hasher),
            ),
            members_router(
                who=who,
                read_members=ReadMembers(database=database),
                change_role=ChangeMemberRole(database=database, clock=clock),
                deactivate_member=DeactivateMember(database=database, clock=clock),
                reactivate_member=ReactivateMember(database=database, clock=clock),
            ),
            audit_router(who=who, read_audit_trail=ReadAuditTrail(database=database)),
            household_router(
                who=who,
                read_settings=ReadTheHouseholdSettings(),
                preview_time_zone_change=PreviewTheTimeZoneChange(clock=clock),
                change_settings=ChangeHouseholdSettings(
                    database=database, clock=clock, detail=detail
                ),
            ),
            invites_router(
                who=who,
                create_invitation=CreateInvitation(database=database, clock=clock, secret=secret),
                read_invitations=ReadInvitations(database=database, clock=clock),
                revoke_invitation=RevokeInvitation(database=database, clock=clock),
            ),
            invite_links_router(
                read_link=ReadInvitationLink(database=database, clock=clock, secret=secret),
                accept=AcceptInvitation(
                    database=database, hasher=hasher, clock=clock, secret=secret
                ),
            ),
            resets_router(
                who=who,
                create_reset_link=CreateResetLink(database=database, clock=clock, secret=secret),
                read_reset_requests=ReadResetRequests(database=database),
                fulfil_reset_request=FulfilResetRequest(
                    database=database, clock=clock, secret=secret
                ),
                ask_for_reset=AskForReset(database=database, clock=clock),
            ),
            reset_links_router(
                read_link=ReadResetLink(database=database, clock=clock, secret=secret),
                set_password=SetPasswordFromReset(
                    database=database, hasher=hasher, clock=clock, secret=secret
                ),
            ),
            accounts_router(
                viewer_for=viewer_for,
                create_account=CreateAccount(database=accounts_database, clock=clock),
                read_accounts=ReadAccounts(database=accounts_database, clock=clock),
                read_account=ReadAccount(database=accounts_database, clock=clock),
                read_transactions=ReadAccountTransactions(database=accounts_database),
                read_net_worth=ReadNetWorth(database=accounts_database, clock=clock),
                read_grants=ReadGrants(database=accounts_database),
                archive_account=ArchiveAccount(database=accounts_database, clock=clock),
                delete_account=DeleteAccount(database=accounts_database, clock=clock),
                change_visibility=ChangeVisibility(database=accounts_database, clock=clock),
                rename_account=RenameAccount(database=accounts_database, clock=clock),
                grant_access=GrantAccess(database=accounts_database, clock=clock),
                revoke_grant=RevokeGrant(database=accounts_database),
            ),
            transactions_router(
                viewer_for=viewer_for,
                create_transaction=CreateTransaction(database=accounts_database, clock=clock),
                read_transaction=ReadTransaction(database=accounts_database),
                edit_transaction=EditTransaction(database=accounts_database, clock=clock),
                delete_transaction=DeleteTransaction(database=accounts_database, clock=clock),
                restore_transaction=RestoreTransaction(database=accounts_database, clock=clock),
            ),
            # `TAG-R09` to `TAG-R17`, `ACC-R67` to `ACC-R70`: the tags of one transaction. The
            # routes are this area's because the row is; every rule behind them is the tags area's,
            # reached through the port the accounts database was handed.
            transaction_tags_router(
                viewer_for=viewer_for,
                read_transaction_tags=ReadTransactionTags(database=accounts_database),
                add_tag_to_transaction=AddTagToTransaction(database=accounts_database, clock=clock),
                remove_tag_from_transaction=RemoveTagFromTransaction(
                    database=accounts_database, clock=clock
                ),
            ),
            listings_router(
                viewer_for=viewer_for,
                read_transactions=ReadTransactions(database=accounts_database, clock=clock),
                read_month_figures=ReadMonthFigures(database=accounts_database),
                export_transactions=ExportTransactionsCsv(
                    database=accounts_database, writer=TheCsvWriter()
                ),
            ),
            imports_router(
                viewer_for=viewer_for,
                preview_import=PreviewCsvImport(database=accounts_database, files=TheCsvFiles()),
                import_transactions=ImportCsvTransactions(
                    database=accounts_database,
                    files=TheCsvFiles(),
                    clock=clock,
                    insights=after_an_import,
                ),
                preview_ofx=PreviewOfxImport(database=accounts_database, files=TheOfxFiles()),
                import_ofx=ImportOfxTransactions(
                    database=accounts_database,
                    files=TheOfxFiles(),
                    clock=clock,
                    insights=after_an_import,
                ),
            ),
            splits_router(
                viewer_for=viewer_for,
                read_transaction_splits=ReadTransactionSplits(database=accounts_database),
                set_transaction_splits=SetTransactionSplits(
                    database=accounts_database, clock=clock
                ),
                remove_transaction_splits=RemoveTransactionSplits(
                    database=accounts_database, clock=clock
                ),
            ),
            transfers_router(
                viewer_for=viewer_for,
                link_transfer=LinkTransfer(database=accounts_database, clock=clock),
                remove_transfer_link=RemoveTransferLink(database=accounts_database, clock=clock),
                read_transfer_suggestions=ReadTransferSuggestions(database=accounts_database),
                dismiss_transfer_suggestion=DismissTransferSuggestion(
                    database=accounts_database, clock=clock
                ),
                # `ACC-R58`: a press is the single-pair act run once per pair a member chose, so the
                # two acts below are those same use cases and no rule of the two is written twice.
                link_several=AnswerSeveralTransferSuggestions(
                    act=LinkTransfer(database=accounts_database, clock=clock), action=LINK
                ),
                dismiss_several=AnswerSeveralTransferSuggestions(
                    act=DismissTransferSuggestion(database=accounts_database, clock=clock),
                    action=DISMISS,
                ),
            ),
            # `ACC-R72` to `ACC-R77`: the purchase paid through a wallet, its own routes, and the
            # press over several pairs — which is the transfer's own use case, handed these two
            # acts and these pairs' own refusals, because `ACC-R77` answers these pairs as
            # `ACC-R58` answers the transfer suggestions.
            paid_through_router(
                viewer_for=viewer_for,
                link_paid_through=LinkPaidThrough(database=accounts_database, clock=clock),
                read_paid_through_link=ReadPaidThroughLink(database=accounts_database),
                remove_paid_through_link=RemovePaidThroughLink(
                    database=accounts_database, clock=clock
                ),
                read_paid_through_suggestions=ReadPaidThroughSuggestions(
                    database=accounts_database
                ),
                dismiss_paid_through_suggestion=DismissPaidThroughSuggestion(
                    database=accounts_database, clock=clock
                ),
                link_several=AnswerSeveralTransferSuggestions(
                    act=LinkPaidThrough(database=accounts_database, clock=clock),
                    action=LINK,
                    refusals=PAID_THROUGH_PAIR_REFUSALS,
                ),
                dismiss_several=AnswerSeveralTransferSuggestions(
                    act=DismissPaidThroughSuggestion(database=accounts_database, clock=clock),
                    action=DISMISS,
                    refusals=PAID_THROUGH_PAIR_REFUSALS,
                ),
            ),
            # The connection area's routes (`003`). The bank client is built once above, with the
            # setting of `SYN-R03` off in every deployment and on only in the tests that reach the
            # fake, and the sync area's database is the one slice 3.4 gave the claim somewhere to
            # write: the connection, its encrypted credential and the trail its acts append to.
            connections_router(
                viewer_for=viewer_for,
                claim_connection=ClaimConnection(
                    database=sync_database, provider=bank, clock=clock
                ),
                read_connections=ReadConnections(database=sync_database),
                validate_connection=ValidateConnection(
                    database=sync_database,
                    provider=bank,
                    paypal=paypal,
                    plaid=plaid,
                    clock=clock,
                ),
                abandon_connection=AbandonConnection(
                    database=sync_database, plaid=plaid, clock=clock
                ),
                disconnect_connection=DisconnectConnection(
                    database=sync_database, plaid=plaid, clock=clock
                ),
                rename_connection=RenameConnection(database=sync_database),
                synchronise_connection=SynchroniseConnection(
                    database=sync_database,
                    provider=bank,
                    paypal=paypal,
                    plaid=plaid,
                    clock=clock,
                    sleeper=sleeper,
                    insights=after_a_sync,
                ),
                read_runs=ReadRuns(database=sync_database),
                # `PPL-R01`, `PPL-R02`, `PPL-R04`, `PPL-R07`: PayPal's two ways of being made and
                # the new client ID and secret Edit offers a connection by sync. All three reach
                # the one PayPal client above, so the address they call is the setting's alone.
                add_paypal_connection=AddPayPalConnection(
                    database=sync_database, paypal=paypal, clock=clock
                ),
                add_paypal_file_connection=AddPayPalFileConnection(
                    database=sync_database, clock=clock
                ),
                replace_paypal_credential=ReplacePayPalCredential(
                    database=sync_database, paypal=paypal, clock=clock
                ),
                # `VNM-R01`, `VNM-R02`: Venmo's one way in, which is a name alone. Nothing is
                # handed in beside the database and the clock, because a Venmo connection has no
                # credential and no client to call with one.
                add_venmo_connection=AddVenmoConnection(database=sync_database, clock=clock),
            ),
            # `PLD-R01`, `PLD-R04`, `PLD-R05`, `PLD-R21`: the household's Plaid keys and the first
            # step of a connection. The one Plaid client above, so the address is the
            # setting's alone.
            plaid_router(
                viewer_for=viewer_for,
                enter_plaid_keys=EnterPlaidKeys(database=sync_database, plaid=plaid, clock=clock),
                read_plaid_keys=ReadPlaidKeys(database=sync_database),
                ask_for_a_link_token=AskForALinkToken(database=sync_database, plaid=plaid),
                connect_a_bank=ConnectABank(database=sync_database, plaid=plaid, clock=clock),
                ask_for_an_update_link_token=AskForAnUpdateLinkToken(
                    database=sync_database, plaid=plaid
                ),
                reconnect_with_plaid=ReconnectWithPlaid(
                    database=sync_database, plaid=plaid, clock=clock
                ),
            ),
            # The accounts a connection's bank reported, and the three decisions an Owner makes
            # about them (`SYN-R14` to `SYN-R20`): the same sync database, because the mapping and
            # the account it makes commit as one act.
            # `SYN-R63`: what feeds one account, read by any member who may read the account.
            account_feed_router(
                viewer_for=viewer_for,
                read_the_feed=ReadTheFeedOfAnAccount(database=sync_database),
            ),
            reported_accounts_router(
                viewer_for=viewer_for,
                read_reported_accounts=ReadReportedAccounts(database=sync_database),
                map_reported_account=MapReportedAccount(database=sync_database, clock=clock),
                ignore_reported_account=IgnoreReportedAccount(database=sync_database, clock=clock),
                unmap_reported_account=UnmapReportedAccount(database=sync_database, clock=clock),
                move_feed=MoveFeed(database=sync_database, clock=clock),
            ),
            # `PPL-R20` to `PPL-R23` and `VNM-R10` to `VNM-R13`: a member's file, read to be checked
            # and then stored. **One act serves both services**, because the file path is one path:
            # the two readers are built here as the accounts area's own is, and which of them reads
            # a file is the connection's own service's business (`TheReadings`). The engine a stored
            # row's figures are recomputed by is the one an import already asks for (`INS-R09`).
            paypal_imports_router(
                viewer_for=viewer_for,
                preview_a_file=PreviewAFile(
                    database=sync_database,
                    readings=TheReadings(
                        activities=TheActivityFiles(), statements=TheStatementFiles()
                    ),
                    clock=clock,
                ),
                import_a_file=ImportAFile(
                    database=sync_database,
                    readings=TheReadings(
                        activities=TheActivityFiles(), statements=TheStatementFiles()
                    ),
                    clock=clock,
                    insights=after_an_import,
                ),
            ),
            # The categories area's routes (`004`), which are the screens' own: the set and its
            # acts (`CAT-R01` to `CAT-R11`), the rules and what applying one does (`CAT-R12` to
            # `CAT-R23`), the review queue (`CAT-R24` to `CAT-R28`) and the month's figures
            # (`CAT-R29` to `CAT-R35`). The figures route is `CAT-R34`'s: the one computation the
            # dashboard's panel and the forecast read too, which is why it is one route and one
            # use case rather than three.
            categories_router(
                viewer_for=viewer_for,
                read_categories=ReadCategories(database=categories_database),
                read_one_category=ReadOneCategory(database=categories_database),
                create_category=CreateCategory(database=categories_database, clock=clock),
                rename_category=RenameCategory(database=categories_database, clock=clock),
                recolor_category=RecolorCategory(database=categories_database, clock=clock),
                delete_category=DeleteCategory(database=categories_database, clock=clock),
                read_monthly_totals=monthly_totals,
            ),
            rules_router(
                viewer_for=viewer_for,
                read_rules=ReadRules(database=categories_database),
                read_one_rule=ReadOneRule(database=categories_database),
                create_rule=CreateRule(database=categories_database, clock=clock),
                edit_rule=EditRule(database=categories_database),
                set_rule_state=SetRuleState(database=categories_database),
                delete_rule=DeleteRule(database=categories_database),
                create_rule_from_a_transaction=CreateRuleFromATransaction(
                    database=categories_database, clock=clock
                ),
                apply_rule=ApplyRule(database=categories_database, clock=clock),
                undo_application=UndoRuleApplication(database=categories_database, clock=clock),
            ),
            review_queue_router(
                viewer_for=viewer_for,
                read_review_queue=ReadReviewQueue(database=categories_database),
                leave_uncategorized=LeaveUncategorized(database=categories_database),
                set_category_several=AnswerReviewQueue(
                    database=categories_database, clock=clock, action=SET_CATEGORY
                ),
                leave_uncategorized_several=AnswerReviewQueue(
                    database=categories_database, clock=clock, action=LEAVE_UNCATEGORIZED
                ),
            ),
            # The tags area's routes (`013`), which are the screens' own: the set, and the four
            # acts on one tag (`TAG-R01` to `TAG-R08`). The set is the read a delete is confirmed
            # from, because every row of it carries the count `TAG-R08` asks a member to see.
            tags_router(
                viewer_for=viewer_for,
                read_tags=ReadTags(database=tags_database),
                create_tag=CreateTag(database=tags_database, clock=clock),
                rename_tag=RenameTag(database=tags_database, clock=clock),
                recolor_tag=RecolorTag(database=tags_database, clock=clock),
                delete_tag=DeleteTag(database=tags_database, clock=clock),
            ),
            # The bills area's routes (`005`), which are the screens' own: the bills and the acts on
            # one (`BIL-R10` to `BIL-R21`), the dates and the state each is in (`BIL-R16`, `R29` to
            # `R33`), the proposals a run left and the two answers to one (`BIL-R11`, `R12`), the
            # payments near a date (`BIL-R22`), and the price history and its acceptance (`BIL-R34`,
            # `R35`). The list answers each bill with the state of its next date, which is the one
            # read the approved `bills.html` needed that the acts did not have.
            bills_router(
                viewer_for=viewer_for,
                read_bills_with_next_dates=ReadBillsWithNextDates(
                    database=bills_database, clock=clock
                ),
                read_one_bill=ReadOneBill(database=bills_database),
                add_bill=AddBill(database=bills_database, clock=clock),
                change_bill=ChangeBill(database=bills_database, clock=clock),
                pause_bill=PauseBill(database=bills_database, clock=clock),
                resume_bill=ResumeBill(database=bills_database, clock=clock),
                read_states=ReadOccurrenceStates(database=bills_database, clock=clock),
                read_upcoming=ReadUpcoming(database=bills_database, clock=clock),
                read_prices=ReadPriceHistory(database=bills_database),
            ),
            candidates_router(
                viewer_for=viewer_for,
                read_candidates=ReadCandidates(database=bills_database),
                confirm_candidate=ConfirmCandidate(database=bills_database, clock=clock),
                dismiss_candidate=DismissCandidate(database=bills_database, clock=clock),
                clock=clock,
            ),
            dismissals_router(
                viewer_for=viewer_for,
                read_dismissals=ReadDismissals(database=bills_database, clock=clock),
                restore_dismissal=RestoreCandidate(database=bills_database, clock=clock),
                clock=clock,
            ),
            occurrences_router(
                viewer_for=viewer_for,
                read_link_candidates=ReadLinkCandidates(database=bills_database),
                link_transaction=LinkTransaction(database=bills_database, clock=clock),
                unlink_transaction=UnlinkTransaction(database=bills_database, clock=clock),
                skip_occurrence=SkipOccurrence(database=bills_database, clock=clock),
            ),
            prices_router(
                viewer_for=viewer_for,
                accept_price_change=AcceptPriceChange(database=bills_database, clock=clock),
            ),
            # The forecast area's one route (`006`), which is the Forecast page's and the
            # dashboard's: the whole answer of `FCT-R26`, from the one act every caller is handed
            # (`FCT-R31`). Its three inputs are other areas' own adapters over those areas' own
            # databases — the categories area's month, taken whole and taken apart (`CAT-R34`), the
            # bills area's dates and what its bills expected (`BIL-R20`, `BIL-R30`), and the sync
            # area's read of the last successful sync (`SYN-R07`, `FCT-R30`). This area owns no
            # table of its own, which is what makes "a forecast is never stored" (`FCT-R04`) a fact
            # about the schema rather than about this file.
            forecast_router(
                viewer_for=viewer_for,
                read_forecast=the_forecast_read,
                read_cash_flow=the_cash_flow_read,
            ),
            # The dashboard's seven panel routes (`008`, decision `D17`): one address per panel,
            # each answering the same wrapper — its figures, the endpoint they came from, the
            # freshness of the synced input, whether it is stale and, when it is, why it is partial
            # — so a panel really loads, fails and times out on its own (`DSH-S06`, `DSH-S07`). No
            # figure is invented here: every read behind these ports is the owning area's own use
            # case over its own database, and the two categories crossings are the very objects the
            # forecast route is handed, so a panel's month and the categories endpoint's month are
            # one computation (`CAT-R34`, `SPD-R36`). The upstream areas' adapters satisfy the ports
            # — the forecast's two acts, the bills area's own upcoming read and the sync area's
            # freshness — which is the arrangement every crossing here uses (`PLAN.md` section 3).
            panels_router(
                viewer_for=viewer_for,
                read_panel=ReadPanel(
                    clock=clock,
                    month_totals=MonthTotalsForTheForecast(totals=monthly_totals),
                    category_totals=CategoryMonthTotalsForTheForecast(totals=monthly_totals),
                    month_figures=the_forecast_for_the_dashboard,
                    cash_flow=the_forecast_for_the_dashboard,
                    balance=the_forecast_for_the_dashboard,
                    upcoming=TheUpcoming(
                        upcoming=ReadUpcoming(database=bills_database, clock=clock)
                    ),
                    synced_data=TheSyncedDataForTheDashboard(
                        last_sync=ReadTheLastSuccessfulSync(database=sync_database)
                    ),
                    # `DSH-R10`, `INS-R17`: the one fact a panel is told rather than computing —
                    # whether a category of the month in progress is past the household's own
                    # usual. The rule is the insights area's, so its own read answers it, and what
                    # crosses back is `spendle.shared.domain.above_usual`'s record.
                    above_usual=AboveUsualForTheDashboard(
                        above_usual=the_categories_above_their_usual(
                            household_database=database,
                            accounts_database=accounts_database,
                            categories_database=categories_database,
                            clock=clock,
                        )
                    ),
                ),
            ),
            # The month control (`008`, `DSH-R01`, `DSH-R02`): the month the screen shows and the
            # thirteen it offers, which is a fact about the household's own calendar rather than a
            # figure, so it has an address of its own rather than a place on seven wrappers. Slice
            # 8.3 added it, together with a past month's actuals on the three tiles.
            month_control_router(
                viewer_for=viewer_for,
                read_month_control=ReadMonthControl(clock=clock),
            ),
            # The insights area's routes (`007`), which are the Insights page's and the
            # dashboard's: the list with its window and its two filters (`INS-R26` to `INS-R29`,
            # `INS-R31`), one finding (`INS-R22`, `INS-R30`) and the three acts a member may make
            # (`INS-R25`). None of the three asks a role here — a state is a preference about a
            # member's own view, and the role the ask for a run has is the use case's to check — and
            # all three carry the session's own token, because all three write (`IDN-R41`).
            insights_router(
                viewer_for=viewer_for,
                read_the_list=ReadTheList(database=insights_database, clock=clock),
                read_one_insight=ReadOneInsight(database=insights_database, clock=clock),
                dismiss_the_insight=DismissTheInsight(database=insights_database, clock=clock),
                snooze_the_insight=SnoozeTheInsight(database=insights_database, clock=clock),
                run_the_insights_on_demand=RunTheInsightsOnDemand(insights=insights),
            ),
            # The narration area's routes (`010`, slice 10.2): the four settings `LLM-R03` names,
            # read by every member and changed by an active Owner (`LLM-R02`). The area's own
            # database is the one built above with the instance's cipher, the identity area's trail
            # and its reader of the household's zone; the environment's `LLM_*` values are handed in
            # as the seed a new household reads (`D31`), which is why they are here and not in the
            # database.
            narration_settings_router(
                viewer_for=viewer_for,
                read_settings=ReadTheNarrationSettings(
                    database=narration_database, defaults=narration_defaults
                ),
                change_settings=ChangeTheNarrationSettings(
                    database=narration_database,
                    hosts=SocketHostAddresses(),
                    clock=clock,
                    preview=the_payload_preview,
                ),
            ),
            # The narration's payload preview (`010`, slice 10.3): the exact body that would be
            # sent, the instruction sent with it and the fingerprint `D34` makes turning narration
            # on carry back (`LLM-R04`, `LLM-R12` to `LLM-R16`). It is a read, so nothing is sent
            # and nothing is written by asking for it.
            narration_preview_router(viewer_for=viewer_for, preview=the_payload_preview),
            # The narration itself (`010`, slice 10.4): the request a member asks for and the read
            # of the one they were last given (`LLM-R17`, `LLM-R18`, `LLM-R22`). Every member may
            # ask, a `VIEWER` included (`LLM-R23`), and the figures are the asking member's own.
            narration_router(
                viewer_for=viewer_for,
                ask_for_one=ask_for_a_narration,
                read_the_last=ReadTheLastNarration(database=narration_database),
            ),
            # The record each call leaves (`010`, slice 10.5): the panel an Owner reads, which is
            # how a provider that invents figures becomes visible (`LLM-R20`, `LLM-R24`). It is a
            # read, so it asks no provider and sends nothing; the member behind a row is resolved
            # from the id the row holds, by the identity area's own reader of its members.
            narration_calls_router(
                viewer_for=viewer_for,
                read_the_records=ReadTheCallRecords(database=narration_database, clock=clock),
            ),
            # The operations area's one route of this slice (`009`, slice 9.6): the export, as the
            # ZIP a member downloads for everything they may read (`OPS-R27`). The five areas'
            # answers arrive as their own adapters — each scoped by that area's own rule, so no
            # visibility rule is written twice (`OPS-R28`) — and the archive is the operations
            # area's own writer, because a ZIP of CSVs is an operational file rather than any one
            # area's.
            exporting_router(
                viewer_for=viewer_for,
                export_the_household=ExportTheHousehold(
                    areas=(
                        TheAccountsAnExportHolds(database=accounts_database),
                        TheCategoriesAnExportHolds(database=categories_database),
                        TheTagsAnExportHolds(database=tags_database),
                        TheBillsAnExportHolds(database=bills_database),
                        TheHouseholdAnExportHolds(database=database),
                    ),
                    archives=TheArchives(),
                    clock=clock,
                ),
            ),
        ],
        middleware=[Middleware(SetupGate, state=state)],
        lifespan=_dispose_when_stopped(
            probe,
            schema,
            database,
            accounts_database,
            sync_database,
            categories_database,
            tags_database,
            bills_database,
            insights_database,
            narration_database,
            ReadTheLogDetail(database=database),
            detail,
        ),
    )


def main() -> int:
    """Serve the application, or refuse — over a setting, or over the schema (`OPS-R02`, `R06`)."""
    try:
        settings = read_settings(os.environ)
    except InvalidSetting as refusal:
        # The log is not configured yet, and a refusal must be readable: straight to stderr.
        print(f"spendle refuses to start: {refusal}", file=sys.stderr)
        return REFUSED_TO_START

    # `OPS-R06`: the database is asked before anything is served, so an instance whose schema is not
    # the one this image expects stops here rather than answering requests it cannot serve — and it
    # names both revisions, which is the one thing an operator needs to choose the next step.
    wrong_schema = refusal_to_start_over_the_schema(settings.database_url)
    if wrong_schema is not None:
        print(f"spendle refuses to start: {wrong_schema}", file=sys.stderr)
        return REFUSED_TO_START

    uvicorn.run(build(settings), host=settings.api_bind, port=API_PORT, log_config=None)
    return 0


def _dispose_when_stopped(
    probe: DatabaseProbe,
    schema: SchemaProbe,
    database: SqlDatabase,
    accounts_database: AccountsDatabase,
    sync_database: SyncDatabase,
    categories_database: CategoriesDatabase,
    tags_database: TagsDatabase,
    bills_database: BillsDatabase,
    insights_database: InsightsDatabase,
    narration_database: NarrationDatabase,
    read_log_detail: ReadTheLogDetail,
    detail: LogDetail,
) -> Lifespan[FastAPI]:
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        # `OPS-R38`: the level the household's own setting already has, read once as the process
        # starts, so an instance whose detailed logging is already on does not have to be toggled
        # off and on again to take effect. A clean checkout has no household yet, and `OPS-R37`'s
        # normal level is what the switch keeps until setup has set one. The read itself is the
        # identity area's use case, shared with the worker's own start
        # (`spendle.entrypoints.starting`), so the two processes cannot start at two levels.
        await follow_the_households_log_detail(read_log_detail=read_log_detail, detail=detail)
        yield
        await probe.dispose()
        await schema.dispose()
        await database.dispose()
        await accounts_database.dispose()
        await sync_database.dispose()
        await categories_database.dispose()
        await tags_database.dispose()
        await bills_database.dispose()
        await insights_database.dispose()
        await narration_database.dispose()

    return lifespan


if __name__ == "__main__":
    raise SystemExit(main())
