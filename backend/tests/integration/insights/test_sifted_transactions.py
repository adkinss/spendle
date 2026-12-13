"""The rows the insights rules read, crossed from the accounts area: `INS-R17`, `INS-R21`.

`INS-R07` has the engine compute the rules over the household's stored data, and a category's
month is made of transactions — another area's rows. So the insights area declares a port and
the accounts area answers it
(`spendle.accounts.adapters.insights.SiftedTransactionsForTheInsights`), and what crosses is
`spendle.shared.domain.categorisation.SiftedTransaction`: the row the categories area's own
totals are made of (`CAT-R29`) with the three facts a finding needs.

**What this file proves is the crossing, not the arithmetic.** The rows are written through
the real metadata against a database built by the real migrations, the read is this area's
real use case over its own repository, and every assertion is about which rows arrive and what
they carry. `INS-R21`'s four exclusions are the subject of four of these tests, because they
are the one place where a rule's answer depends on the read rather than on the rule: a row
marked "leave out of reports", either half of a transfer, the funding of a paid-through pair and a
row whose delete is in force are `ACC-R23`, `ACC-R28`, `ACC-R74` and `ACC-R20`, and each is made
before a row crosses.

**The span's two ends are the caller's, and the file proves both are in.** `INS-R17` reads
this month up to a day and three months read the 1st to that same day, so a read that dropped
either end would quietly shorten a baseline.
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
from spendle.accounts.adapters.database import create_database as create_accounts_database
from spendle.accounts.adapters.exporting import SqlTheAccountFiles
from spendle.accounts.application.insights import ReadSiftedTransactions
from spendle.bills.adapters.matching import SqlBillMatching
from spendle.categories.adapters import tables as categories_tables
from spendle.categories.adapters.choosing import SqlRuleCategories
from spendle.identity.adapters import tables as identity_tables
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.shared.domain.categorisation import SiftedTransaction
from spendle.sync.adapters.reported import SqlReportedNames
from spendle.tags.adapters.on_transactions import SqlTransactionTags
from tests.support import identity
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 16, 13, 0, tzinfo=UTC)
#: `INS-R17`'s own span, as the read is asked for it: September the first to December the sixteenth.
SINCE = date(2026, 9, 1)
UNTIL = date(2026, 12, 16)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends.

    The parts of a split and the one-to-one rule about a transfer are deferred constraint
    triggers, so their checks fire at the commit rather than at the statement that wrote the
    rows.
    """
    async with database.connect() as connection, connection.begin():
        yield connection


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


@asynccontextmanager
async def the_read(database: TestDatabase) -> AsyncIterator[ReadSiftedTransactions]:
    """The read under test, over this area's own database, built as the composition root builds
    it."""
    made = create_accounts_database(
        database.url,
        trail=SqlAuditTrail,
        rules=SqlRuleCategories,
        matching=SqlBillMatching,
        reported_names=SqlReportedNames,
        exporting=SqlTheAccountFiles,
        transaction_tags=SqlTransactionTags,
    )
    try:
        yield ReadSiftedTransactions(database=made)
    finally:
        await made.dispose()


async def the_rows(database: TestDatabase, *, household_id: str) -> list[SiftedTransaction]:
    """What the read answers with for `INS-R17`'s own span."""
    async with the_read(database) as read:
        return await read(household_id=household_id, since=SINCE, until=UNTIL)


async def add_household(connection: AsyncConnection, **overrides: Any) -> str:
    """`IDN-R02`: the household these rows belong to."""
    values: dict[str, Any] = {
        "id": new_id(),
        "name": "The Smiths",
        "currency": "USD",
        "time_zone": "America/New_York",
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(identity_tables.households).values(**values))
    return str(values["id"])


async def add_member(connection: AsyncConnection, household_id: str, **overrides: Any) -> str:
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
    values.update(overrides)
    await connection.execute(sa.insert(identity_tables.members).values(**values))
    return str(values["id"])


async def add_account(
    connection: AsyncConnection, household_id: str, owner_member_id: str, **overrides: Any
) -> str:
    """A manual account of the household."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "name": "Everyday Checking",
        "type": "CHECKING",
        "institution_name": None,
        "owner_member_id": owner_member_id,
        "visibility": "SHARED",
        "status": "ACTIVE",
        "opening_balance_minor": 0,
        "created_at": NOW,
        "connection_id": None,
        "source_account_id": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(accounts_tables.accounts).values(**values))
    return str(values["id"])


async def add_category(connection: AsyncConnection, household_id: str, **overrides: Any) -> str:
    """A category, which `INS-R17`'s rows and a split part both name."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "name": f"Shopping {uuid.uuid4().hex[:6]}",
        "kind": "EXPENSE",
        "color": "chart-3",
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(categories_tables.categories).values(**values))
    return str(values["id"])


async def add_transaction(
    connection: AsyncConnection, household_id: str, account_id: str, **overrides: Any
) -> str:
    """One stored transaction, which is what a rule's evidence is made of."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "account_id": account_id,
        "posted_date": date(2026, 11, 20),
        "amount_minor": -2500,
        "description": "COFFEE",
        "payee": None,
        "note": None,
        "category_id": None,
        "origin": "MANUAL",
        "source_id": None,
        "fingerprint": None,
        "excluded_from_reports": False,
        "created_at": NOW,
        "deleted_at": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(accounts_tables.transactions).values(**values))
    return str(values["id"])


async def a_household_with_an_account(database: TestDatabase) -> tuple[str, str]:
    """A household and one account of it, which every row in a test points at."""
    async with committed(database) as connection:
        household_id = await add_household(connection)
        member_id = await add_member(connection, household_id)
        account_id = await add_account(connection, household_id, member_id)
    return household_id, account_id


async def a_household_with_a_wallet(database: TestDatabase) -> tuple[str, str, str]:
    """A household, the account that pays, and the wallet its purchases sit in (`ACC-R72`)."""
    async with committed(database) as connection:
        household_id = await add_household(connection)
        member_id = await add_member(connection, household_id)
        checking = await add_account(connection, household_id, member_id)
        wallet = await add_account(
            connection, household_id, member_id, name="PayPal", type="WALLET"
        )
    return household_id, checking, wallet


@pytest.mark.anyio
async def test_INS_R17_and_R02_a_row_carries_what_a_finding_needs(database: TestDatabase) -> None:
    """`INS-R17`, `INS-R02`: the id, the day, the name, the amount and the category it sits on."""
    household_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        groceries = await add_category(connection, household_id, name="Groceries")
        coffee = await add_transaction(
            connection,
            household_id,
            account_id,
            posted_date=date(2026, 11, 20),
            amount_minor=-2500,
            description="COFFEE",
            category_id=groceries,
        )

    rows = await the_rows(database, household_id=household_id)

    assert len(rows) == 1
    assert rows[0].transaction_id == coffee
    assert rows[0].posted_date == date(2026, 11, 20)
    assert rows[0].description == "COFFEE"
    assert rows[0].amount_minor == -2500
    assert rows[0].category_id == groceries
    assert rows[0].parts == ()


@pytest.mark.anyio
async def test_INS_R21_a_row_marked_leave_out_of_reports_never_reaches_a_rule(
    database: TestDatabase,
) -> None:
    """`INS-R21`, `ACC-R23`: a flagged row is in the list and the balance and out of every
    figure."""
    household_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        counted = await add_transaction(connection, household_id, account_id, amount_minor=-1000)
        await add_transaction(
            connection,
            household_id,
            account_id,
            amount_minor=-2000,
            description="LEFT OUT",
            excluded_from_reports=True,
        )

    rows = await the_rows(database, household_id=household_id)

    assert [row.transaction_id for row in rows] == [counted]


@pytest.mark.anyio
async def test_INS_R21_either_half_of_a_transfer_never_reaches_a_rule(
    database: TestDatabase,
) -> None:
    """`INS-R21`, `ACC-R28`: money moved between the household's own accounts is not spending."""
    household_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        counted = await add_transaction(connection, household_id, account_id, amount_minor=-1000)
        out = await add_transaction(connection, household_id, account_id, amount_minor=-5000)
        into = await add_transaction(connection, household_id, account_id, amount_minor=5000)
        await connection.execute(
            sa.insert(accounts_tables.transfer_links).values(
                id=new_id(),
                transaction_a_id=out,
                transaction_b_id=into,
                created_at=NOW,
            )
        )

    rows = await the_rows(database, household_id=household_id)

    assert [row.transaction_id for row in rows] == [counted]


@pytest.mark.anyio
async def test_INS_R21_the_funding_of_a_paid_through_pair_never_reaches_a_rule(
    database: TestDatabase,
) -> None:
    """`INS-R21`, `ACC-R74`: the row that paid for a purchase is out of the figures, the purchase
    is in them."""
    household_id, checking, wallet = await a_household_with_a_wallet(database)
    async with committed(database) as connection:
        purchase = await add_transaction(connection, household_id, wallet, amount_minor=-2500)
        funding = await add_transaction(connection, household_id, checking, amount_minor=-2500)
        await connection.execute(
            sa.insert(accounts_tables.paid_through_links).values(
                id=new_id(),
                purchase_transaction_id=purchase,
                funding_transaction_id=funding,
                created_at=NOW,
            )
        )

    rows = await the_rows(database, household_id=household_id)

    assert [row.transaction_id for row in rows] == [purchase]


@pytest.mark.anyio
async def test_INS_R21_a_row_whose_delete_is_in_force_never_reaches_a_rule(
    database: TestDatabase,
) -> None:
    """`INS-R21`, `ACC-R20`: a deleted row is out of the list, the balance and the figures."""
    household_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        counted = await add_transaction(connection, household_id, account_id, amount_minor=-1000)
        await add_transaction(
            connection,
            household_id,
            account_id,
            amount_minor=-3000,
            description="DELETED",
            deleted_at=NOW,
        )

    rows = await the_rows(database, household_id=household_id)

    assert [row.transaction_id for row in rows] == [counted]


@pytest.mark.anyio
async def test_INS_R17_a_rows_parts_come_with_it_and_in_one_order(database: TestDatabase) -> None:
    """`INS-R17`, `ACC-R33`: a split row's value is in its parts, which name their own
    categories.

    The parts are ordered by amount and then by id, which is the order the accounts area's own
    read of one row's parts gives them, so a figure built from them is the same figure twice
    (`SPD-R36`).
    """
    household_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        first = await add_category(connection, household_id, name="Groceries")
        second = await add_category(connection, household_id, name="Dining")
        whole = await add_transaction(
            connection, household_id, account_id, amount_minor=-9000, description="SUPERMARKET"
        )
        await connection.execute(
            sa.insert(accounts_tables.transaction_splits).values(
                [
                    {
                        "id": new_id(),
                        "transaction_id": whole,
                        "category_id": second,
                        "amount_minor": -4000,
                    },
                    {
                        "id": new_id(),
                        "transaction_id": whole,
                        "category_id": first,
                        "amount_minor": -5000,
                    },
                ]
            )
        )

    rows = await the_rows(database, household_id=household_id)

    assert [row.transaction_id for row in rows] == [whole]
    assert rows[0].category_id is None, "a row with parts carries no category of its own (ACC-R33)"
    assert [(part.category_id, part.amount_minor) for part in rows[0].parts] == [
        (first, -5000),
        (second, -4000),
    ]


@pytest.mark.anyio
async def test_INS_R17_the_span_takes_both_its_ends_in(database: TestDatabase) -> None:
    """`INS-R17`: the month read up to the same day, so the day itself is one of its rows."""
    household_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        first_day = await add_transaction(
            connection, household_id, account_id, posted_date=SINCE, description="ON THE FIRST DAY"
        )
        last_day = await add_transaction(
            connection, household_id, account_id, posted_date=UNTIL, description="ON THE LAST DAY"
        )
        before = await add_transaction(
            connection,
            household_id,
            account_id,
            posted_date=date(2026, 8, 31),
            description="THE DAY BEFORE",
        )
        after = await add_transaction(
            connection,
            household_id,
            account_id,
            posted_date=date(2026, 12, 17),
            description="THE DAY AFTER",
        )

    rows = await the_rows(database, household_id=household_id)

    assert {row.transaction_id for row in rows} == {first_day, last_day}
    assert {before, after}.isdisjoint({row.transaction_id for row in rows})


@pytest.mark.anyio
async def test_INS_R17_the_rows_come_back_in_one_order(database: TestDatabase) -> None:
    """`INS-R17`, `SPD-R36`: one span answers in one order, by the day and then the id."""
    household_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        later = await add_transaction(
            connection, household_id, account_id, posted_date=date(2026, 11, 20)
        )
        earlier = await add_transaction(
            connection, household_id, account_id, posted_date=date(2026, 9, 2)
        )

    rows = await the_rows(database, household_id=household_id)

    assert [row.transaction_id for row in rows] == [earlier, later]
