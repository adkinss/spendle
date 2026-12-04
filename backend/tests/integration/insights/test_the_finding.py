"""The run's stored finding: a rule that finds something, and what the store keeps (`INS-S07`).

Slice 7.3's nineteenth task, and the other half of `test_the_run.py`. That file proved the chain is
reachable and that a run over a household with nothing to find writes nothing; this one gives the
household rows a rule looks at and watches what appears: the fees category charged what the drawn
reading shows (`INS-S20`, `INS-S23`), the insight stored under the key its own rule built, and a
second run raising no new row (`INS-S07`).

**The accounts crossing is the real one here.** `test_the_run.py` answered the rules with a stair,
because its subject was a household with no rows. This file's subject is rows, so the run is handed
`SiftedTransactionsForTheInsights` over the accounts area's own `ReadSiftedTransactions`, reading
rows written through the real metadata: four charges of the one amount across four months, which is
the shape `docs/mocks/phase-07-insights` drew and `INS-S20`'s own scenario settles.

**Why the charges start in September.** The read day is the 16th of December, so the ninety days
`INS-R20` keeps are counted back from it and the three complete months behind it are September,
October and November. A charge on the 10th of each of those months is inside a baseline, and the
September one falls outside the ninety days -- so the window holds exactly three charges over
ninety days, which is the drawn `$90.00` and its `$30.00` a month, and the current month is not
above the three months behind it, so `CATEGORY_ABOVE_USUAL` has nothing to say and `BANK_FEES` is
the only finding a run over these rows makes.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from typing import Any

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables as accounts_tables
from spendle.accounts.adapters.candidates import SqlRuleCandidates
from spendle.accounts.adapters.categorised import SqlCategorisedRows
from spendle.accounts.adapters.database import create_database as create_accounts_database
from spendle.accounts.adapters.insights import SiftedTransactionsForTheInsights
from spendle.accounts.adapters.known import SqlKnownAccounts
from spendle.accounts.adapters.totals import SqlCountedTransactions
from spendle.accounts.adapters.waiting import SqlWaitingTransactions
from spendle.accounts.application.insights import ReadSiftedTransactions
from spendle.bills.adapters.matching import SqlBillMatching
from spendle.categories.adapters import tables as categories_tables
from spendle.categories.adapters.choosing import SqlRuleCategories
from spendle.categories.adapters.database import create_database as categories_database
from spendle.categories.adapters.defaults import SqlSetupCategories
from spendle.categories.adapters.insights import TheCategoriesForTheInsights
from spendle.categories.adapters.starting import SqlStartingCategories
from spendle.identity.adapters import tables as identity_tables
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.identity.adapters.database import create_database as identity_database
from spendle.identity.adapters.insights import TheHouseholdForTheInsights
from spendle.insights.adapters import tables
from spendle.insights.adapters.database import create_database as insights_database
from spendle.insights.application.run import RunTheInsights
from spendle.insights.application.survey import ReadTheSurvey
from spendle.insights.domain.engine import RunOutcome
from spendle.insights.domain.insight import (
    Confidence,
    Insight,
    RuleName,
    Severity,
    the_dedup_key,
)
from spendle.shared.domain.billing import BillsAsRead
from spendle.shared.domain.timezone import Zone
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

#: `SPD-R05`: the instant both runs are made at, which is the 16th where this household is.
NOW = datetime(2026, 12, 16, 13, 0, tzinfo=UTC)
#: `CAT-R03`, `INS-R20`: the name setup gives the fees category, which is how the rule finds it.
THE_FEES_NAME = "Fees"
#: `INS-S20`: the four months the one charge is made in, and the day of each of them.
THE_MONTHS = (date(2026, 9, 10), date(2026, 10, 10), date(2026, 11, 10), date(2026, 12, 10))
#: `INS-S20`: the amount of each charge, which is the drawn figure's own third.
THE_FEE_MINOR = -3000
#: `INS-S20`, `INS-S23`: the three charges the ninety days hold.
IN_THE_WINDOW = 3


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends, as the rows a test arranges are."""
    async with database.connect() as connection, connection.begin():
        yield connection


class BillsOfTheHousehold:
    """The bills crossing, answering with nothing: this file is about the fees category alone."""

    async def all_for_the_insights(self, *, household_id: str, zone: Zone) -> BillsAsRead:
        """`INS-R07`: no bill, no price, no candidate and no due date to read."""
        return BillsAsRead()


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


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


async def add_member(connection: AsyncConnection, household_id: str) -> str:
    """An Owner of that household, who owns the account (`ACC-R01`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "login_name": f"member{uuid.uuid4().hex[:8]}",
        "display_name": "Sam",
        "password_hash": (
            "$argon2id$v=19$m=65536,t=3,p=4$c2FsdHNhbHRzYWx0c2FsdA$"
            "3mFpSHmZz0n1vB0SgH3zN7lYQ0dKQ2v6pLmHq4nD8yE"
        ),
        "role": "OWNER",
        "status": "ACTIVE",
        "time_zone": None,
        "created_at": NOW,
        "deactivated_at": None,
    }
    await connection.execute(sa.insert(identity_tables.members).values(**values))
    return str(values["id"])


async def add_account(connection: AsyncConnection, household_id: str, member_id: str) -> str:
    """A manual account of the household, which is what a charge is made on (`ACC-R01`)."""
    account_id = new_id()
    await connection.execute(
        sa.insert(accounts_tables.accounts).values(
            id=account_id,
            household_id=household_id,
            name="Everyday Checking",
            type="CHECKING",
            institution_name=None,
            owner_member_id=member_id,
            visibility="SHARED",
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
    excluded_from_reports: bool,
) -> str:
    """`ACC-R18`, `INS-R20`: one charge of the fees category, written as the real row it is."""
    transaction_id = new_id()
    await connection.execute(
        sa.insert(accounts_tables.transactions).values(
            id=transaction_id,
            household_id=household_id,
            account_id=account_id,
            posted_date=on,
            amount_minor=THE_FEE_MINOR,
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


async def a_household_with_fees(database: TestDatabase) -> tuple[str, str, str]:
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
    return household_id, account_id, fees


async def the_charges(
    database: TestDatabase,
    *,
    household_id: str,
    account_id: str,
    fees: str,
    out_of_reports: bool = False,
) -> None:
    """`ACC-R18`, `INS-R20`: the one charge a month the fees category has been made of."""
    async with committed(database) as connection:
        for when in THE_MONTHS:
            await add_fee_charge(
                connection,
                household_id,
                account_id,
                on=when,
                category_id=fees,
                excluded_from_reports=out_of_reports,
            )


@asynccontextmanager
async def the_run(database: TestDatabase) -> AsyncIterator[RunTheInsights]:
    """`INS-R07`: the run over this file's real database (`PLAN.md` section 3).

    Four databases are made, each by the real migrations and each with what the composition root
    hands it, and the accounts crossing is the real one over rows written to this same schema -- so
    what a rule reads here is what the application's own read would hand it.
    """
    held = identity_database(
        database.url,
        starting=lambda connection: SqlStartingCategories(connection, clock=FixedClock(NOW)),
    )
    named = categories_database(
        database.url,
        trail=SqlAuditTrail,
        categorised=SqlCategorisedRows,
        accounts=SqlKnownAccounts,
        rule_transactions=SqlRuleCandidates,
        waiting_transactions=SqlWaitingTransactions,
        counted_transactions=SqlCountedTransactions,
    )
    rows = create_accounts_database(
        database.url, trail=SqlAuditTrail, rules=SqlRuleCategories, matching=SqlBillMatching
    )
    mine = insights_database(
        database.url, fees_categories=SqlSetupCategories, clock=FixedClock(NOW)
    )
    try:
        yield RunTheInsights(
            household=TheHouseholdForTheInsights(database=held),
            survey=ReadTheSurvey(
                household=TheHouseholdForTheInsights(database=held),
                bills=BillsOfTheHousehold(),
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


async def stored_rows(database: TestDatabase, table: sa.Table) -> int:
    """How many rows one of this area's tables holds, counted by the database itself."""
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(table))
        return int(found.scalar_one())


@pytest.mark.anyio
async def test_INS_S23_a_finding_a_rule_makes_is_stored_under_its_own_key(
    database: TestDatabase,
) -> None:
    """`INS-R20`, `INS-S23`, `INS-R02`: the drawn quarter of fees, and the row it becomes.

    The window holds three charges of one amount over three months, which is the drawn reading's
    `HIGH` beside its `$30.00` a month under the requirement's bar, so the severity is `INFO`; and
    the key the finding is stored under is built from the category's own id rather than its name,
    so renaming the category keeps the rule working (`INS-R20`).
    """
    household_id, account_id, fees = await a_household_with_fees(database)
    await the_charges(database, household_id=household_id, account_id=account_id, fees=fees)

    async with the_run(database) as run:
        outcome = await run()

    assert outcome is not None
    finding = the_finding(outcome)
    assert len(finding.evidence) == IN_THE_WINDOW
    assert finding.dedup_key == the_dedup_key(rule=RuleName.BANK_FEES, identifies=[fees])
    assert finding.severity is Severity.INFO
    assert finding.confidence is Confidence.HIGH
    assert await stored_rows(database, tables.insights) == 1
    assert await stored_rows(database, tables.insight_evidence) == IN_THE_WINDOW


@pytest.mark.anyio
async def test_INS_S07_a_second_run_raises_no_second_row(database: TestDatabase) -> None:
    """`INS-S07`, `INS-R12`: a run does not record again what the store already holds.

    The second run reads what the first one wrote back out of the store (`INS-R11`), and a row a
    run has already raised is not raised a second time -- so one household run twice still holds
    one insight, and the two runs answer with one finding rather than with two.
    """
    household_id, account_id, fees = await a_household_with_fees(database)
    await the_charges(database, household_id=household_id, account_id=account_id, fees=fees)

    async with the_run(database) as run:
        first = await run()
        second = await run()

    assert first is not None
    assert second is not None
    assert [one.dedup_key for one in first.insights] == [one.dedup_key for one in second.insights]
    assert await stored_rows(database, tables.insights) == 1
    assert await stored_rows(database, tables.insight_evidence) == IN_THE_WINDOW


@pytest.mark.anyio
async def test_INS_R21_a_row_left_out_of_reports_is_no_finding_at_all(
    database: TestDatabase,
) -> None:
    """`INS-R21`, `ACC-R23`, `INS-R20`: the exclusion is made before a row reaches a rule.

    Four charges are arranged and every one of them is marked "leave out of reports", which is the
    state a member's own flag leaves. The fees category is still there and still named, so what
    makes this run silent is the read rather than the rule: the same charges unflagged are the
    finding the first two tests prove.
    """
    household_id, account_id, fees = await a_household_with_fees(database)
    await the_charges(
        database, household_id=household_id, account_id=account_id, fees=fees, out_of_reports=True
    )

    async with the_run(database) as run:
        outcome = await run()

    assert outcome is not None
    assert outcome.insights == ()
    assert await stored_rows(database, tables.insights) == 0
    assert await stored_rows(database, tables.insight_evidence) == 0
