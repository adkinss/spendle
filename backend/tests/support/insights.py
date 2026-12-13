"""The arrangement the insights area's integration tests share: a household with fees to find.

Written for slice 7.3's nineteenth task and lifted here when 7.4's first sub-slice needed the same
rows, because every subject of this area is a finding that already exists: a rule that finds
something, the store's row, a member's act on it and the list it appears in all start from one
household whose fees category has been charged.

**The accounts crossing is the real one.** `SiftedTransactionsForTheInsights` over the accounts
area's own `ReadSiftedTransactions`, reading rows written through the real metadata, so what a rule
reads here is what the application's own read would hand it. Four databases are made, each by the
real migrations and each with what the composition root hands it.

**Why the charges start in September.** The read day is the 16th of December, so the ninety days
`INS-R20` keeps are counted back from it and the three complete months behind it are September,
October and November. A charge on the 10th of each of those months is inside a baseline, and the
September one falls outside the ninety days -- so the window holds exactly three charges over ninety
days, which is `docs/mocks/phase-07-insights`' drawn `$90.00` and its `$30.00` a month, and the
current month is not above the three months behind it, so `CATEGORY_ABOVE_USUAL` has nothing to say
and `BANK_FEES` is the only finding a run over these rows makes.

"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import httpx
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables as accounts_tables
from spendle.accounts.adapters.candidates import SqlRuleCandidates
from spendle.accounts.adapters.categorised import SqlCategorisedRows
from spendle.accounts.adapters.database import create_database as create_accounts_database
from spendle.accounts.adapters.exporting import SqlTheAccountFiles
from spendle.accounts.adapters.imported import SqlImportedRows
from spendle.accounts.adapters.insights import (
    ReadableTransactionsForTheInsights,
    SiftedTransactionsForTheInsights,
)
from spendle.accounts.adapters.known import SqlKnownAccounts
from spendle.accounts.adapters.linked import SqlLinkedAccounts
from spendle.accounts.adapters.scope import SqlReadableAccounts
from spendle.accounts.adapters.synced import SqlSyncedRows
from spendle.accounts.adapters.totals import SqlCountedTransactions
from spendle.accounts.adapters.waiting import SqlWaitingTransactions
from spendle.accounts.application.insights import ReadSiftedTransactions
from spendle.bills.adapters.categorised import SqlBillsForCategories
from spendle.bills.adapters.insights import ReadableBillsForTheInsights
from spendle.bills.adapters.matching import SqlBillMatching
from spendle.categories.adapters import tables as categories_tables
from spendle.categories.adapters.choosing import SqlRuleCategories
from spendle.categories.adapters.database import create_database as categories_database
from spendle.categories.adapters.defaults import SqlSetupCategories
from spendle.categories.adapters.exporting import SqlTheCategoryFiles
from spendle.categories.adapters.insights import TheCategoriesForTheInsights
from spendle.categories.adapters.starting import SqlStartingCategories
from spendle.identity.adapters import tables as identity_tables
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.identity.adapters.database import create_database as identity_database
from spendle.identity.adapters.exporting import SqlTheHouseholdFiles
from spendle.identity.adapters.households import SqlHouseholds
from spendle.identity.adapters.insights import TheHouseholdForTheInsights
from spendle.identity.adapters.members import TheMemberNames
from spendle.insights.adapters.database import create_database as insights_database
from spendle.insights.application.ports import Database
from spendle.insights.application.run import RunTheInsights
from spendle.insights.application.survey import ReadTheSurvey
from spendle.insights.domain.engine import RunOutcome
from spendle.insights.domain.insight import (
    Confidence,
    Estimate,
    Evidence,
    Insight,
    RuleName,
    Severity,
    month_evidence,
    the_dedup_key,
    the_evidence_fingerprint,
)
from spendle.shared.adapters.encryption import AesGcmCipher
from spendle.shared.domain.billing import BillsAsRead
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth, Zone
from spendle.shared.domain.viewer import Role, Viewer
from spendle.sync.adapters import tables as sync_tables
from spendle.sync.adapters.database import create_database as create_sync_database
from spendle.sync.adapters.insights import LastSyncForTheInsights
from spendle.sync.adapters.reported import SqlReportedNames
from spendle.sync.application.synced import ReadTheLastSuccessfulSync
from spendle.sync.domain.states import ConnectionState
from spendle.tags.adapters.on_categories import SqlChosenRowsTags, SqlTiedTags
from spendle.tags.adapters.on_transactions import SqlTransactionTags
from tests.support import api
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

#: `SPD-R05`: the instant the runs are made at, which is the 16th where this household is.
NOW = datetime(2026, 12, 16, 13, 0, tzinfo=UTC)
#: `CAT-R03`, `INS-R20`: the name setup gives the fees category, which is how the rule finds it.
THE_FEES_NAME = "Fees"
#: `INS-S20`: the four months the one charge is made in, and the day of each of them.
THE_MONTHS = (date(2026, 9, 10), date(2026, 10, 10), date(2026, 11, 10), date(2026, 12, 10))
#: `INS-S20`: the amount of each charge, which is the drawn figure's own third.
THE_FEE_MINOR = -3000
#: `INS-S20`, `INS-S23`: the three charges the ninety days hold.
IN_THE_WINDOW = 3
#: The password hash a member row carries: a real argon2id string, so no test writes a member with a
#: plaintext or an empty one.
THE_PASSWORD_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$c2FsdHNhbHRzYWx0c2FsdA$"
    "3mFpSHmZz0n1vB0SgH3zN7lYQ0dKQ2v6pLmHq4nD8yE"
)


@dataclass(frozen=True)
class TheHousehold:
    """`IDN-R02`, `ACC-R01`, `CAT-R37`: the rows the arrangement leaves, each id a test needs."""

    household_id: str
    member_id: str
    account_id: str
    fees_id: str


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends, as the rows a test arranges are."""
    async with database.connect() as connection, connection.begin():
        yield connection


class NoBillsForTheInsights:
    """The bills crossing, answering with nothing: these tests are about the fees category alone."""

    async def all_for_the_insights(self, *, household_id: str, zone: Zone) -> BillsAsRead:
        """`INS-R07`: no bill, no price, no candidate and no due date to read."""
        return BillsAsRead()


async def add_household(connection: AsyncConnection) -> str:
    """`IDN-R02`: the household these rows belong to, in a zone its read day is its own."""
    household_id = new_id()
    await connection.execute(
        sa.insert(identity_tables.households).values(
            id=household_id,
            name="The Smiths",
            currency="USD",
            time_zone="America/New_York",
            created_at=NOW,
        )
    )
    return household_id


async def add_member(
    connection: AsyncConnection, household_id: str, *, role: str = "OWNER", name: str = "Sam"
) -> str:
    """A member of that household, whose role the acts of `INS-R25` are read against."""
    member_id = new_id()
    await connection.execute(
        sa.insert(identity_tables.members).values(
            id=member_id,
            household_id=household_id,
            login_name=f"member{uuid.uuid4().hex[:8]}",
            display_name=name,
            password_hash=THE_PASSWORD_HASH,
            role=role,
            status="ACTIVE",
            time_zone=None,
            created_at=NOW,
            deactivated_at=None,
        )
    )
    return member_id


async def add_account(
    connection: AsyncConnection,
    household_id: str,
    member_id: str,
    *,
    visibility: str = "SHARED",
    name: str = "Everyday Checking",
) -> str:
    """A manual account of the household, which is what a charge is made on (`ACC-R01`).

    The visibility is a parameter because `INS-R13`'s own scenario is a finding built from a private
    account (`INS-S13`): the charges below are made on the account a test hands in, so a finding can
    be made to rest on an account one member may not read.
    """
    account_id = new_id()
    await connection.execute(
        sa.insert(accounts_tables.accounts).values(
            id=account_id,
            household_id=household_id,
            name=name,
            type="CHECKING",
            institution_name=None,
            owner_member_id=member_id,
            visibility=visibility,
            status="ACTIVE",
            opening_balance_minor=0,
            created_at=NOW,
            connection_id=None,
            source_account_id=None,
        )
    )
    return account_id


async def add_category(connection: AsyncConnection, household_id: str, **overrides: Any) -> str:
    """One category of the household, with the setup name a rule finds it by (`CAT-R37`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "name": THE_FEES_NAME,
        "kind": "EXPENSE",
        "color": "chart-3",
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(categories_tables.categories).values(**values))
    return str(values["id"])


async def add_fee_charge(
    connection: AsyncConnection,
    household_id: str,
    account_id: str,
    *,
    on: date,
    category_id: str,
    excluded_from_reports: bool = False,
    amount_minor: int = THE_FEE_MINOR,
) -> str:
    """`ACC-R18`, `INS-R20`: one charge of the fees category, written as the real row it is."""
    transaction_id = new_id()
    await connection.execute(
        sa.insert(accounts_tables.transactions).values(
            id=transaction_id,
            household_id=household_id,
            account_id=account_id,
            posted_date=on,
            amount_minor=amount_minor,
            description="MONTHLY ACCOUNT FEE",
            payee=None,
            note=None,
            category_id=category_id,
            category_source="MEMBER",
            origin="MANUAL",
            source_id=None,
            fingerprint=None,
            excluded_from_reports=excluded_from_reports,
            created_at=NOW,
            deleted_at=None,
        )
    )
    return transaction_id


async def a_household_with_fees(database: TestDatabase) -> TheHousehold:
    """`IDN-R02`, `ACC-R01`, `CAT-R37`: a household, one of its accounts, and its fees category.

    The category carries the setup name as well as its own, because `INS-R20` finds the rule's
    category by what setup recorded (`CAT-R37`) rather than by what the household calls it today.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        member_id = await add_member(connection, household_id)
        account_id = await add_account(connection, household_id, member_id)
        fees = await add_category(
            connection, household_id, name=THE_FEES_NAME, default_name=THE_FEES_NAME
        )
    return TheHousehold(
        household_id=household_id, member_id=member_id, account_id=account_id, fees_id=fees
    )


async def the_charges(
    database: TestDatabase,
    household: TheHousehold,
    *,
    out_of_reports: bool = False,
    months: Sequence[date] = THE_MONTHS,
    amount_minor: int = THE_FEE_MINOR,
) -> None:
    """`ACC-R18`, `INS-R20`: the one charge a month the fees category has been made of."""
    async with committed(database) as connection:
        for when in months:
            await add_fee_charge(
                connection,
                household.household_id,
                household.account_id,
                on=when,
                category_id=household.fees_id,
                excluded_from_reports=out_of_reports,
                amount_minor=amount_minor,
            )


async def add_connection(
    connection: AsyncConnection,
    household_id: str,
    member_id: str,
    *,
    last_successful_sync_at: datetime | None,
) -> str:
    """`SYN-R07`, `SYN-R09`: the household's bank connection, as the row the sync area writes.

    It is written here rather than claimed and validated through the sync area's routes, because the
    subject is what the insights area makes of one fact on it: `INS-R30` has every insight name the
    last successful sync, and nothing else about a connection is ever read by this area. The row is
    a real one over the real migration, so the instant the answer names is one a database held —
    which is also why a credential has to be written with it: `SYN-R12`'s check holds that a
    connection which is not removed holds one.
    """
    connection_id = new_id()
    await connection.execute(
        sa.insert(sync_tables.connections).values(
            id=connection_id,
            household_id=household_id,
            name="Everyday Checking",
            encrypted_access_url="ciphertext no test reads",
            state=ConnectionState.ACTIVE.value,
            created_by_member_id=member_id,
            created_at=NOW,
            last_successful_sync_at=last_successful_sync_at,
            last_attempt_at=None,
            last_attempt_outcome=None,
        )
    )
    return connection_id


def readable_bills_for_the_insights(connection: AsyncConnection) -> ReadableBillsForTheInsights:
    """`INS-R13`: the bills area's answer, with the accounts area's reader handed in.

    The composition root is the only layer that may join two areas (`PLAN.md` section 3), so the
    reader that says which accounts a member may read is handed *to* the bills adapter rather than
    built inside it — which is what `tests/unit/test_layering.py` enforces, and what this function
    stands in for where a test builds this area's database itself.
    """
    return ReadableBillsForTheInsights(connection, readable=SqlReadableAccounts(connection))


@asynccontextmanager
async def the_last_sync(database: TestDatabase) -> AsyncIterator[LastSyncForTheInsights]:
    """`INS-R30`, `SYN-R07`: the sync area's answer about the household's last successful sync.

    `INS-R30` has every insight name when the data behind it was last written, and that fact is the
    sync area's own: the connections are its rows and the read is its own use case over its own
    database. So what a test needs is a sync database built as the composition root builds it, over
    this test's own url, with the cipher and the trail the root hands in, and the crossing that area
    hands out (`spendle.sync.adapters.insights`). The database is disposed with the block, so a test
    that reads a sync leaves no engine behind it.
    """
    synced = create_sync_database(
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
    try:
        yield LastSyncForTheInsights(last_sync=ReadTheLastSuccessfulSync(database=synced))
    finally:
        await synced.dispose()


@asynccontextmanager
async def the_run(database: TestDatabase) -> AsyncIterator[RunTheInsights]:
    """`INS-R07`: the run over these real databases (`PLAN.md` section 3)."""
    held = identity_database(
        database.url,
        starting=lambda connection: SqlStartingCategories(connection, clock=FixedClock(NOW)),
        exporting=SqlTheHouseholdFiles,
    )
    named = categories_database(
        database.url,
        trail=SqlAuditTrail,
        categorised=SqlCategorisedRows,
        billed=SqlBillsForCategories,
        accounts=SqlKnownAccounts,
        rule_transactions=SqlRuleCandidates,
        waiting_transactions=SqlWaitingTransactions,
        counted_transactions=SqlCountedTransactions,
        exporting=SqlTheCategoryFiles,
        tied_tags=SqlTiedTags,
        chosen_rows_tags=SqlChosenRowsTags,
    )
    rows = create_accounts_database(
        database.url,
        trail=SqlAuditTrail,
        rules=SqlRuleCategories,
        matching=SqlBillMatching,
        reported_names=SqlReportedNames,
        exporting=SqlTheAccountFiles,
        transaction_tags=SqlTransactionTags,
    )
    async with the_last_sync(database) as last_sync:
        mine = insights_database(
            database.url,
            trail=SqlAuditTrail,
            fees_categories=SqlSetupCategories,
            readable_transactions=ReadableTransactionsForTheInsights,
            readable_bills=readable_bills_for_the_insights,
            last_sync=last_sync,
            clock=FixedClock(NOW),
        )
        try:
            yield RunTheInsights(
                household=TheHouseholdForTheInsights(database=held),
                survey=ReadTheSurvey(
                    household=TheHouseholdForTheInsights(database=held),
                    bills=NoBillsForTheInsights(),
                    transactions=SiftedTransactionsForTheInsights(
                        sifted=ReadSiftedTransactions(database=rows)
                    ),
                    categories=TheCategoriesForTheInsights(database=named),
                    database=mine,
                    clock=FixedClock(NOW),
                ),
                database=mine,
                clock=FixedClock(NOW),
            )
        finally:
            await held.dispose()
            await named.dispose()
            await rows.dispose()
            await mine.dispose()


def the_finding(outcome: RunOutcome) -> Insight:
    """`INS-R01`, `INS-R20`: the fees insight a run answered with, which is the only one."""
    found = [one for one in outcome.insights if one.rule is RuleName.BANK_FEES]
    assert len(outcome.insights) == 1, [one.rule for one in outcome.insights]
    assert outcome.failures == (), "a rule failed over a household with nothing wrong with it"
    return found[0]


async def a_finding_to_act_on(database: TestDatabase) -> tuple[TheHousehold, Insight]:
    """`INS-S20`, `INS-S23`: one household with fees, run once, and the finding it now holds."""
    household = await a_household_with_fees(database)
    await the_charges(database, household)
    async with the_run(database) as run:
        outcome = await run()
        assert outcome is not None
        return household, the_finding(outcome)


@asynccontextmanager
async def our_database(
    database: TestDatabase, *, now: datetime = NOW
) -> AsyncIterator[tuple[Database, Clock]]:
    """`SPD-R26`: this area's own database and the clock, as the composition root hands them over.

    The trail is handed in exactly as the root hands it (`IDN-R51`), so an act a test makes is
    recorded where the application records it. The instant is a parameter because a state turns on
    it: `INS-R24` has a snooze expire with no data changing at all, so a test reads the same rows
    through a clock that has moved rather than writing anything to make the window pass. The sync
    area's reader comes with it (`INS-R30`), because every read that answers with a finding names
    the last successful sync and no test should have to hand one in to read a list.
    """
    clock = FixedClock(now)
    async with the_last_sync(database) as last_sync:
        mine = insights_database(
            database.url,
            trail=SqlAuditTrail,
            fees_categories=SqlSetupCategories,
            readable_transactions=ReadableTransactionsForTheInsights,
            readable_bills=readable_bills_for_the_insights,
            last_sync=last_sync,
            clock=clock,
        )
        try:
            yield mine, clock
        finally:
            await mine.dispose()


async def stored_rows(database: TestDatabase, table: sa.Table) -> int:
    """How many rows one of this area's tables holds, counted by the database itself."""
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(table))
        return int(found.scalar_one())


async def the_acts_of_kind(database: TestDatabase, kind: str) -> list[dict[str, Any]]:
    """`IDN-R51`: the trail's records of one kind, newest first, as the trail itself reads them."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(identity_tables.audit_events)
            .where(identity_tables.audit_events.c.kind == kind)
            .order_by(identity_tables.audit_events.c.at.desc())
        )
        return [dict(row) for row in found.mappings()]


def the_viewer(household: TheHousehold, member_id: str, role: Role = Role.OWNER) -> Viewer:
    """`IDN-R13`, `INS-R25`: who is asking, as a request scopes them."""
    return Viewer(
        household_id=household.household_id,
        member_id=member_id,
        role=role,
        time_zone="America/New_York",
    )


def a_finding(
    household_id: str,
    *,
    rule: RuleName = RuleName.BANK_FEES,
    severity: Severity = Severity.INFO,
    raised_at: datetime = NOW,
    reference: str = "the one finding",
    evidence: tuple[Evidence, ...] | None = None,
    estimate: Estimate | None = None,
    withdrawn_at: datetime | None = None,
) -> Insight:
    """`INS-R01`: one finding of the shape the store holds, for a read that is about many of them.

    `INS-R26` and `INS-R27` are read over a whole household's findings, and no honest arrangement of
    one set of charges makes five of them: what matters to a total and an order is the severity, the
    instant raised and the state, so the list's tests arrange findings rather than rules. They are
    written through the real store (`store_findings` below), so a row a test reads is one `save`
    wrote, and every fact on it is the engine's own vocabulary rather than a hardcoded string.

    The reference settles the deduplication key (`SPD-R19`), which is one per household: two
    findings of one test differ by it, as two findings of one run differ by what they found.

    Evidence defaults to one month row, because `INS-R02` refuses a finding without any and the
    table refuses a blank fingerprint with it. A month is the row `INS-R13` never has to judge: it
    is one period of one category, in no account, so a finding resting on it alone is in every
    member's reach and a scope test can say what it is testing.
    """
    if evidence is None:
        evidence = (
            month_evidence(
                month=YearMonth(NOW.year, NOW.month), amount=Money.from_minor(THE_FEE_MINOR)
            ),
        )
    return Insight(
        id=new_id(),
        household_id=household_id,
        rule=rule,
        severity=severity,
        confidence=Confidence.HIGH,
        confidence_measure="the arrangement names it",
        explanation="A finding the list's tests arranged, with the rows it names.",
        evidence=evidence,
        estimate=estimate,
        dedup_key=the_dedup_key(rule=rule, identifies=[reference]),
        evidence_fingerprint=the_evidence_fingerprint(evidence),
        raised_at=raised_at,
        updated_at=raised_at,
        withdrawn_at=withdrawn_at,
    )


async def store_findings(
    database: TestDatabase, household_id: str, findings: Sequence[Insight]
) -> None:
    """`INS-R07`, `INS-R12`: findings written through this area's store, as a run writes them."""
    async with (
        our_database(database) as (mine, _clock),
        mine.repositories() as repositories,
    ):
        await repositories.insights.save(
            RunOutcome(reports=(), raised=tuple(findings), updated=(), unchanged=(), withdrawn=())
        )


#: `INS-R27`, `INS-R28`: the address a screen reads the list from, named once so a test says the
#: address and nothing else — the shape `tests.support.forecast.FORECAST_PATH` has.
INSIGHTS_PATH = "/api/insights"


def the_path_of(insight_id: str) -> str:
    """`INS-R22`: one finding's address, which the read and the two acts hang under."""
    return f"{INSIGHTS_PATH}/{insight_id}"


async def read_the_list(
    client: httpx.AsyncClient, *, limit: int, offset: int = 0, **filters: str
) -> httpx.Response:
    """`GET /api/insights`: one page of the findings this member may read (`INS-S29` to `S34`).

    The window is named rather than defaulted, because no requirement sets a page size
    (`spendle.shared.domain.pagination`) and the route invents none: a test that wants a page says
    which page, and a test about the window itself sends a window that cannot mean anything.
    """
    return await client.get(INSIGHTS_PATH, params={"limit": limit, "offset": offset, **filters})


async def read_the_finding(client: httpx.AsyncClient, insight_id: str) -> httpx.Response:
    """`GET /api/insights/{id}`: one finding as this member sees it (`INS-R22`, `INS-R30`)."""
    return await client.get(the_path_of(insight_id))


async def dismiss_the_finding(
    client: httpx.AsyncClient, insight_id: str, *, token: str | None, reason: str | None = None
) -> httpx.Response:
    """`POST /api/insights/{id}/dismiss`: a member says this finding is not for them (`INS-R25`).

    The token is the session's own (`IDN-R41`), so a request that changes data proves it came from
    this application — and a test that leaves it out is asking what happens without one.
    """
    headers = {} if token is None else {api.CSRF_HEADER: token}
    return await client.post(
        f"{the_path_of(insight_id)}/dismiss", json={"reason": reason}, headers=headers
    )


async def snooze_the_finding(
    client: httpx.AsyncClient, insight_id: str, *, token: str | None, days: int
) -> httpx.Response:
    """`POST /api/insights/{id}/snooze`: not now, for a window the member names (`INS-R24`)."""
    headers = {} if token is None else {api.CSRF_HEADER: token}
    return await client.post(
        f"{the_path_of(insight_id)}/snooze", json={"days": days}, headers=headers
    )


#: `INS-R09`: the address a member asks for the engine to run again, named once so a test says the
#: address and nothing else. It hangs under the list because it is about the household's findings
#: rather than about one of them.
THE_RUN_PATH = f"{INSIGHTS_PATH}/run"


async def run_the_insights(client: httpx.AsyncClient, *, token: str | None) -> httpx.Response:
    """`POST /api/insights/run`: a member's ask for the engine to run now (`INS-R09`).

    The token is the session's own (`IDN-R41`), because the ask writes rows: a request that cannot
    prove it came from this application is refused before it reaches the engine.
    """
    return await client.post(THE_RUN_PATH, headers=api.headers(token))
