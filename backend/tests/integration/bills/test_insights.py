"""The bills area's rows the insights rules read, crossed from where they live: `INS-R07`,
`INS-R15`, `INS-R18`.

`INS-R07` has the engine compute every rule over the household's stored data, and five of the
eight record types a survey holds are bills rows: a bill as a rule reads it, one price it
moved to, the dates it falls due on with the payments inside them, and the proposals nobody
has answered. So the insights area declares a port and the bills area answers it
(`spendle.bills.adapters.insights.BillsForTheInsights`), and what crosses is
`spendle.shared.domain.billing`, whose records arrive with the part of the crossing that reads
them.

**What this file proves is the crossing, not the arithmetic.** The rows are written through
the real metadata against a database built by the real migrations, the read is this area's
real use case over its own repositories, and every assertion is about which rows arrive and
what they carry. The three facts a survey does *not* carry in another area's vocabulary are
the point of three of these tests: a bill's cadence crosses as `times_a_year`, its kind as
`is_a_subscription` and its state as `is_confirmed`, because `007` names no cadence and no
kind of its own (`PLAN.md` section 3).

**`INS-R21`'s paused bill is left out where the state lives.** A paused bill is `BIL-R21`'s,
and the rule excluding it is the same whichever of the six would have read it, so the read
leaves it out — with the prices and the dates of it, which nothing could name without the bill
they belong to. The merchant a price is labelled by is `ACC-R24`'s form of the paying row's
description, read from the same adapter detection uses, so the two areas hold one reading of
it rather than two.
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
from spendle.accounts.adapters.matchable import SqlMatchableTransactions
from spendle.accounts.adapters.recurring import SqlRecurringTransactions
from spendle.accounts.adapters.scope import SqlReadableAccounts
from spendle.bills.adapters import tables
from spendle.bills.adapters.database import create_database
from spendle.bills.adapters.exporting import SqlTheBillFiles
from spendle.bills.application.insights import ReadTheBillsForTheInsights
from spendle.categories.adapters import tables as categories_tables
from spendle.categories.adapters.income import SqlIncomeCategories
from spendle.identity.adapters import tables as identity_tables
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.shared.domain.billing import (
    BillAsRead,
    BillsAsRead,
    CandidateAsRead,
    DueDateAsRead,
    PaymentAsRead,
    PriceAsRecorded,
    SpendingAsRead,
)
from spendle.shared.domain.timezone import Zone
from tests.support import identity
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 16, 13, 0, tzinfo=UTC)
#: `SPD-R05`: the household's own zone, which is the zone a detection instant becomes a day in.
HOME_ZONE = "America/New_York"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends."""
    async with database.connect() as connection, connection.begin():
        yield connection


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


@asynccontextmanager
async def the_read(database: TestDatabase) -> AsyncIterator[ReadTheBillsForTheInsights]:
    """The read under test, over this area's own database, built as the composition root builds
    it."""
    made = create_database(
        database.url,
        recurring=SqlRecurringTransactions,
        matchable_transactions=SqlMatchableTransactions,
        income_categories=SqlIncomeCategories,
        readable_accounts=SqlReadableAccounts,
        trail=SqlAuditTrail,
        exporting=SqlTheBillFiles,
    )
    try:
        yield ReadTheBillsForTheInsights(database=made)
    finally:
        await made.dispose()


async def the_bills(
    database: TestDatabase, *, household_id: str, zone: Zone = HOME_ZONE
) -> BillsAsRead:
    """What the read answers with for one household, in the household's own zone (`SPD-R05`)."""
    async with the_read(database) as read:
        return await read(household_id=household_id, zone=zone)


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
    """A member of that household, who made the bills (`BIL-R10`)."""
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
    """A manual account of the household, which the paying rows sit in."""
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
    """A category, which a bill of `INS-R16`'s pair sits on."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "name": f"Streaming {uuid.uuid4().hex[:6]}",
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
    """One stored transaction, which is what a price change was recorded from (`BIL-R34`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "account_id": account_id,
        "posted_date": date(2026, 11, 5),
        "amount_minor": -1999,
        "description": "NETFLIX INC",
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


async def add_bill(
    connection: AsyncConnection, household_id: str, member_id: str, **overrides: Any
) -> str:
    """One stored bill (`BIL-R10`), with the facts a test does not name left at their defaults."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "description": "Netflix",
        "kind": "SUBSCRIPTION",
        "expected_amount_minor": -1999,
        "cadence": "MONTHLY",
        "next_due_date": date(2026, 12, 5),
        "account_id": None,
        "category_id": None,
        "match_text": "NETFLIX INC",
        "amount_tolerance_percent": 10,
        "state": "CONFIRMED",
        "candidate_id": None,
        "created_at": NOW,
        "created_by_member_id": member_id,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.bills).values(**values))
    return str(values["id"])


async def add_price(
    connection: AsyncConnection,
    household_id: str,
    bill_id: str,
    transaction_id: str,
    **overrides: Any,
) -> str:
    """One price a bill moved to (`BIL-R34`), accepted or merely recorded."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "bill_id": bill_id,
        "previous_amount_minor": -1999,
        "new_amount_minor": -2499,
        "changed_on": date(2026, 11, 5),
        "transaction_id": transaction_id,
        "recorded_at": NOW,
        "accepted_at": None,
        "accepted_by_member_id": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.bill_price_history).values(**values))
    return str(values["id"])


async def add_occurrence(
    connection: AsyncConnection,
    bill_id: str,
    **overrides: Any,
) -> str:
    """One date a bill falls due on (`BIL-R16`), paid, skipped or open."""
    values: dict[str, Any] = {
        "id": new_id(),
        "bill_id": bill_id,
        "due_date": date(2026, 12, 5),
        "expected_amount_minor": -1999,
        "paid_transaction_id": None,
        "skipped_at": None,
        "skipped_by_member_id": None,
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.bill_occurrences).values(**values))
    return str(values["id"])


async def add_candidate(
    connection: AsyncConnection, household_id: str, account_id: str, **overrides: Any
) -> str:
    """One proposal detection stored (`BIL-R07`), with the facts a test does not name defaulted."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "merchant": "NETFLIX INC",
        "account_id": account_id,
        "cadence": "MONTHLY",
        "day": 5,
        "expected_amount_minor": -1999,
        "occurrences": 3,
        "last_posted_date": date(2026, 11, 5),
        "first_seen_at": NOW,
        "last_seen_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.bill_candidates).values(**values))
    return str(values["id"])


async def a_household_with_an_account(database: TestDatabase) -> tuple[str, str, str]:
    """A household, one member of it and one account, which every row in a test points at."""
    async with committed(database) as connection:
        household_id = await add_household(connection)
        member_id = await add_member(connection, household_id)
        account_id = await add_account(connection, household_id, member_id)
    return household_id, member_id, account_id


@pytest.mark.anyio
async def test_INS_R07_and_R15_a_bill_carries_the_facts_a_rule_reads(
    database: TestDatabase,
) -> None:
    """`INS-R07`, `INS-R15`, `INS-R16`, `INS-R20`: a bill, in this area's own vocabulary.

    `007` names no cadence and no kind of its own, so the three facts arrive as a count of a
    year, a yes or a no about the kind, and a yes or a no about the state — and the two the
    sentences need, the description and the expected amount, arrive as they stand.
    """
    household_id, member_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        streaming = await add_category(connection, household_id)
        netflix = await add_bill(
            connection,
            household_id,
            member_id,
            description="Netflix",
            expected_amount_minor=-1999,
            cadence="MONTHLY",
            category_id=streaming,
            account_id=account_id,
        )

    crossed = await the_bills(database, household_id=household_id)

    assert crossed.bills == (
        BillAsRead(
            bill_id=netflix,
            label="Netflix",
            expected_amount_minor=-1999,
            is_confirmed=True,
            times_a_year=12,
            category_id=streaming,
            is_a_subscription=True,
        ),
    )


@pytest.mark.anyio
async def test_INS_R15_a_one_off_bill_crosses_with_no_count_of_a_year(
    database: TestDatabase,
) -> None:
    """`INS-R15`, `BIL-R13`: a bill with no cadence has no count, which is what a rule refuses
    on."""
    household_id, member_id, _ = await a_household_with_an_account(database)
    async with committed(database) as connection:
        await add_bill(
            connection,
            household_id,
            member_id,
            kind="BILL",
            cadence=None,
            description="A new sofa",
            expected_amount_minor=-89900,
        )

    crossed = await the_bills(database, household_id=household_id)

    assert [(one.label, one.times_a_year, one.is_a_subscription) for one in crossed.bills] == [
        ("A new sofa", None, False)
    ]


@pytest.mark.anyio
async def test_INS_R21_a_paused_bill_and_the_prices_of_it_never_reach_a_rule(
    database: TestDatabase,
) -> None:
    """`INS-R21`, `BIL-R21`: the exclusion is made where the state lives, and takes its prices."""
    household_id, member_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        playing = await add_transaction(connection, household_id, account_id)
        paused = await add_bill(
            connection,
            household_id,
            member_id,
            description="Paused gym",
            state="PAUSED",
        )
        await add_price(connection, household_id, paused, playing)
        still_read = await add_bill(connection, household_id, member_id, description="Netflix")

    crossed = await the_bills(database, household_id=household_id)

    assert [one.bill_id for one in crossed.bills] == [still_read]
    assert crossed.prices == ()


@pytest.mark.anyio
async def test_INS_R15_a_recorded_price_carries_its_facts_and_the_merchant(
    database: TestDatabase,
) -> None:
    """`INS-R15`, `BIL-R34`, `ACC-R24`: both amounts, the day, the transaction and the merchant.

    The merchant is `ACC-R24`'s form of the paying row's own description, read from the
    adapter detection reads the same rows through, so a sentence names the price the way the
    row does.
    """
    household_id, member_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        paid = await add_transaction(
            connection, household_id, account_id, description="SQ *NETFLIX CO."
        )
        netflix = await add_bill(connection, household_id, member_id)
        await add_price(connection, household_id, netflix, paid)

    crossed = await the_bills(database, household_id=household_id)

    assert crossed.prices == (
        PriceAsRecorded(
            bill_id=netflix,
            previous_amount_minor=-1999,
            new_amount_minor=-2499,
            changed_on=date(2026, 11, 5),
            transaction_id=paid,
            is_accepted=False,
            merchant="SQ NETFLIX CO",
        ),
    )


@pytest.mark.anyio
async def test_INS_R15_and_BIL_R35_an_accepted_price_crosses_as_accepted(
    database: TestDatabase,
) -> None:
    """`INS-R15`, `BIL-R35`: a member's acceptance is on the row, and the rule reads both alike."""
    household_id, member_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        paid = await add_transaction(connection, household_id, account_id)
        netflix = await add_bill(connection, household_id, member_id)
        await add_price(
            connection,
            household_id,
            netflix,
            paid,
            accepted_at=NOW,
            accepted_by_member_id=member_id,
        )

    crossed = await the_bills(database, household_id=household_id)

    assert [one.is_accepted for one in crossed.prices] == [True]


@pytest.mark.anyio
async def test_INS_R15_a_bill_that_has_moved_no_price_contributes_none(
    database: TestDatabase,
) -> None:
    """`INS-R15`: the prices are the entries that exist, and a bill without one adds nothing."""
    household_id, member_id, _ = await a_household_with_an_account(database)
    async with committed(database) as connection:
        await add_bill(connection, household_id, member_id)

    crossed = await the_bills(database, household_id=household_id)

    assert len(crossed.bills) == 1
    assert crossed.prices == ()


@pytest.mark.anyio
async def test_INS_R15_and_SPD_R36_one_bill_s_prices_come_oldest_first(
    database: TestDatabase,
) -> None:
    """`INS-R15`, `SPD-R36`: one bill's history in one order, so two runs read the latest alike."""
    household_id, member_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        first_payment = await add_transaction(connection, household_id, account_id)
        second_payment = await add_transaction(
            connection, household_id, account_id, posted_date=date(2026, 12, 5)
        )
        netflix = await add_bill(connection, household_id, member_id)
        await add_price(
            connection,
            household_id,
            netflix,
            second_payment,
            new_amount_minor=-2999,
            changed_on=date(2026, 12, 5),
        )
        await add_price(connection, household_id, netflix, first_payment)

    crossed = await the_bills(database, household_id=household_id)

    assert [one.changed_on for one in crossed.prices] == [date(2026, 11, 5), date(2026, 12, 5)]
    assert [one.transaction_id for one in crossed.prices] == [first_payment, second_payment]
    assert [one.new_amount_minor for one in crossed.prices] == [-2499, -2999]


@pytest.mark.anyio
async def test_INS_R07_and_R18_a_due_date_carries_its_window_and_the_payment_in_it(
    database: TestDatabase,
) -> None:
    """`INS-R07`, `INS-R18`, `BIL-R18`: the date, the days either side of it, and what paid it.

    The window is the bills area's own arithmetic, read through `the_window_of` so `007` holds no
    second copy of the seven days; the payment is the row the occurrence names, named by the
    merchant `ACC-R24` gives it and carrying the amount and day a finding is evidenced from.
    """
    household_id, member_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        paid = await add_transaction(
            connection,
            household_id,
            account_id,
            posted_date=date(2026, 12, 5),
            amount_minor=-2499,
        )
        netflix = await add_bill(connection, household_id, member_id, cadence="MONTHLY")
        await add_occurrence(
            connection,
            netflix,
            due_date=date(2026, 12, 5),
            paid_transaction_id=paid,
        )

    crossed = await the_bills(database, household_id=household_id)

    assert crossed.due_dates == (
        DueDateAsRead(
            bill_id=netflix,
            label="Netflix",
            due_date=date(2026, 12, 5),
            starts_on=date(2026, 11, 28),
            ends_on=date(2026, 12, 12),
            payments=(
                PaymentAsRead(
                    transaction_id=paid,
                    amount_minor=-2499,
                    posted_date=date(2026, 12, 5),
                    merchant="NETFLIX INC",
                ),
            ),
        ),
    )


@pytest.mark.anyio
async def test_INS_R18_a_fast_cadence_gets_the_narrow_window(
    database: TestDatabase,
) -> None:
    """`INS-R18`, `BIL-R18`: two days either side for a weekly or fortnightly bill, not seven."""
    household_id, member_id, _ = await a_household_with_an_account(database)
    async with committed(database) as connection:
        weekly = await add_bill(
            connection,
            household_id,
            member_id,
            description="Cleaner",
            cadence="WEEKLY",
            next_due_date=date(2026, 11, 5),
        )
        await add_occurrence(connection, weekly, due_date=date(2026, 11, 5))

    crossed = await the_bills(database, household_id=household_id)

    assert [(one.starts_on, one.ends_on) for one in crossed.due_dates] == [
        (date(2026, 11, 3), date(2026, 11, 7))
    ]


@pytest.mark.anyio
async def test_INS_R21_a_skipped_due_date_never_reaches_a_rule(
    database: TestDatabase,
) -> None:
    """`INS-R21`, `BIL-R30`: a member's skip is the exclusion, made where the row is."""
    household_id, member_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        paid = await add_transaction(connection, household_id, account_id)
        netflix = await add_bill(connection, household_id, member_id)
        await add_occurrence(
            connection, netflix, due_date=date(2026, 12, 5), paid_transaction_id=paid
        )
        await add_occurrence(
            connection,
            netflix,
            due_date=date(2026, 11, 5),
            skipped_at=NOW,
            skipped_by_member_id=member_id,
        )

    crossed = await the_bills(database, household_id=household_id)

    assert [one.due_date for one in crossed.due_dates] == [date(2026, 12, 5)]


@pytest.mark.anyio
async def test_INS_R18_a_payment_outside_the_window_is_not_attached(
    database: TestDatabase,
) -> None:
    """`INS-R18`: a member's own link is a link, and the window is what a rule counts inside.

    A date a member tied a payment to by hand can sit outside `BIL-R18`'s window, because a hand
    link is a member's answer rather than the rule's (`BIL-R26`) — so the read attaches the payments
    that fall inside and the rule is left with nothing to decide.
    """
    household_id, member_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        early = await add_transaction(
            connection,
            household_id,
            account_id,
            posted_date=date(2026, 11, 20),
        )
        netflix = await add_bill(connection, household_id, member_id)
        await add_occurrence(
            connection,
            netflix,
            due_date=date(2026, 12, 5),
            paid_transaction_id=early,
        )

    crossed = await the_bills(database, household_id=household_id)

    assert len(crossed.due_dates) == 1
    assert crossed.due_dates[0].payments == ()


@pytest.mark.anyio
async def test_INS_R18_two_payments_inside_one_window_both_cross(
    database: TestDatabase,
) -> None:
    """`INS-R18`: a window holds every payment of its bill inside it, in date order.

    The rule counts *two* transactions paying one bill in one window, so a read that attached only
    the payment its own date names would leave the rule with one payment to see and nothing to say.
    """
    household_id, member_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        first = await add_transaction(
            connection, household_id, account_id, posted_date=date(2026, 11, 4)
        )
        second = await add_transaction(
            connection, household_id, account_id, posted_date=date(2026, 11, 6)
        )
        weekly = await add_bill(
            connection,
            household_id,
            member_id,
            description="Cleaner",
            cadence="WEEKLY",
            next_due_date=date(2026, 11, 5),
        )
        await add_occurrence(
            connection, weekly, due_date=date(2026, 11, 5), paid_transaction_id=first
        )
        await add_occurrence(
            connection, weekly, due_date=date(2026, 11, 12), paid_transaction_id=second
        )

    crossed = await the_bills(database, household_id=household_id)

    assert [one.transaction_id for one in crossed.due_dates[0].payments] == [first, second]
    assert crossed.due_dates[1].payments == ()


@pytest.mark.anyio
async def test_INS_R19_a_candidate_carries_its_facts_and_the_rows_it_was_found_among(
    database: TestDatabase,
) -> None:
    """`INS-R19`, `BIL-R01`, `BIL-R07`: the merchant, the amount, the cadence and the group.

    The group's rows are the ones `BIL-R01` grouped — this candidate's merchant and account, as
    detection reads them — so `INS-R19`'s "the candidate's transactions" is the evidence a finding
    is built from, and each row is named the way the group is.
    """
    household_id, _, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        first = await add_transaction(
            connection,
            household_id,
            account_id,
            posted_date=date(2026, 10, 5),
            description="NETFLIX INC",
        )
        second = await add_transaction(
            connection,
            household_id,
            account_id,
            posted_date=date(2026, 11, 5),
            description="NETFLIX INC",
        )
        candidate = await add_candidate(connection, household_id, account_id)

    crossed = await the_bills(database, household_id=household_id)

    assert crossed.candidates == (
        CandidateAsRead(
            candidate_id=candidate,
            label="NETFLIX INC",
            amount_minor=-1999,
            times_a_year=12,
            detected_on=date(2026, 12, 16),
            is_confirmed=False,
            transactions=(
                SpendingAsRead(
                    transaction_id=first,
                    label="NETFLIX INC",
                    posted_date=date(2026, 10, 5),
                    amount_minor=-1999,
                ),
                SpendingAsRead(
                    transaction_id=second,
                    label="NETFLIX INC",
                    posted_date=date(2026, 11, 5),
                    amount_minor=-1999,
                ),
            ),
        ),
    )


@pytest.mark.anyio
async def test_INS_R19_and_BIL_R11_a_confirmed_candidate_crosses_as_answered(
    database: TestDatabase,
) -> None:
    """`INS-R19`, `BIL-R11`: a confirmation makes a bill, so the answer is read from the bill.

    Confirming a candidate does not remove the proposal — it creates a bill naming it — so whether a
    member has answered one is that bill's own existence, read through this area's own lookup.
    """
    household_id, member_id, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        candidate = await add_candidate(connection, household_id, account_id)
        await add_bill(connection, household_id, member_id, candidate_id=candidate)

    crossed = await the_bills(database, household_id=household_id)

    assert [one.is_confirmed for one in crossed.candidates] == [True]


@pytest.mark.anyio
async def test_INS_R19_the_detection_day_is_the_households_own_day(
    database: TestDatabase,
) -> None:
    """`INS-R19`, `SPD-R05`: 60 days are counted from a day, so an instant crosses as a day.

    The run that first saw this candidate ran at 03:00 UTC, which is 22:00 the day before in New
    York — `INS-R19`'s sixtieth day is the household's, not the instant's, or a finding would appear
    a day early for everyone west of Greenwich.
    """
    household_id, _, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        await add_candidate(
            connection,
            household_id,
            account_id,
            first_seen_at=datetime(2026, 12, 5, 3, 0, tzinfo=UTC),
            last_seen_at=datetime(2026, 12, 5, 3, 0, tzinfo=UTC),
        )

    crossed = await the_bills(database, household_id=household_id)
    utc_days = await the_bills(database, household_id=household_id, zone="UTC")

    assert [one.detected_on for one in crossed.candidates] == [date(2026, 12, 4)]
    assert [one.detected_on for one in utc_days.candidates] == [date(2026, 12, 5)]


@pytest.mark.anyio
async def test_INS_R19_and_BIL_R08_a_row_detection_ignores_is_not_a_group_row(
    database: TestDatabase,
) -> None:
    """`INS-R19`, `BIL-R08`: the flag a group refuses a row for is read where the row is.

    A transfer's end and a row marked "leave out of reports" take no part in detection, so they are
    not among the rows a group is made of — which keeps the evidence of a finding the same rows the
    candidate was found among.
    """
    household_id, _, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        kept = await add_transaction(
            connection, household_id, account_id, description="NETFLIX INC"
        )
        await add_transaction(
            connection,
            household_id,
            account_id,
            description="NETFLIX INC",
            excluded_from_reports=True,
        )
        await add_candidate(connection, household_id, account_id)

    crossed = await the_bills(database, household_id=household_id)

    assert [one.transaction_id for one in crossed.candidates[0].transactions] == [kept]


@pytest.mark.anyio
async def test_INS_R19_the_group_is_one_merchant_and_one_account(
    database: TestDatabase,
) -> None:
    """`INS-R19`, `BIL-R01`: another merchant's rows are another group's, not this one's evidence.

    A group is one merchant and one account, so a row of another merchant is another candidate's own
    evidence and nothing this one's finding rests on.
    """
    household_id, _, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        mine = await add_transaction(
            connection, household_id, account_id, description="NETFLIX INC"
        )
        await add_transaction(connection, household_id, account_id, description="SPOTIFY AB")
        await add_candidate(connection, household_id, account_id)

    crossed = await the_bills(database, household_id=household_id)

    assert [one.transaction_id for one in crossed.candidates[0].transactions] == [mine]


@pytest.mark.anyio
async def test_INS_R19_and_BIL_R12_a_dismissed_candidate_is_a_row_that_is_not_there(
    database: TestDatabase,
) -> None:
    """`INS-R19`, `BIL-R12`, `INS-S22`: a dismissal removes the proposal, so nothing crosses.

    There is no flag to read and no row to leave out — a dismissed group has no candidate at all,
    which is why the rule's "no member has confirmed or dismissed" needs nothing of the read but its
    absence. `INS-S22`'s dismissed half is that absence.
    """
    household_id, _, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        await add_transaction(connection, household_id, account_id, description="NETFLIX INC")
        await add_candidate(connection, household_id, account_id)
        await connection.execute(
            sa.delete(tables.bill_candidates).where(
                tables.bill_candidates.c.household_id == household_id
            )
        )

    crossed = await the_bills(database, household_id=household_id)

    assert crossed.candidates == ()


@pytest.mark.anyio
async def test_INS_R19_two_candidates_cross_in_the_areas_own_order(
    database: TestDatabase,
) -> None:
    """`INS-R19`, `SPD-R36`: the candidates by merchant, so two runs over one household agree."""
    household_id, _, account_id = await a_household_with_an_account(database)
    async with committed(database) as connection:
        await add_candidate(connection, household_id, account_id, merchant="SPOTIFY AB")
        await add_candidate(connection, household_id, account_id, merchant="NETFLIX INC")

    crossed = await the_bills(database, household_id=household_id)

    assert [one.label for one in crossed.candidates] == ["NETFLIX INC", "SPOTIFY AB"]
