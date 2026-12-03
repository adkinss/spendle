"""Support for the bills area's tests: rows written to the schema, and the acts driven over them.

`PLAN.md` section 4 asks for the real database and the real tables, so a test that needs a stored
bill, candidate or dismissal writes it the way the application does — through the area's own acts
— and reads it back through `spendle.bills.adapters.tables`, the metadata the repositories use. A
file that reads a row back through that metadata fails the moment the migration and it disagree.

Four of the acts read another area's own answer, and all four are handed in exactly as the
composition root hands them (`PLAN.md` section 3): the recurring rows detection runs over, which are
the accounts area's `transactions` (`BIL-R01`); which of the household's categories are the income
kind's (`BIL-R06`), which is the categories area's table; the rows matching reads when a bill's due
dates are recomputed (`BIL-R22`, `BIL-R25`), which are that same table seen whole; and which
accounts a member may read (`BIL-R36`), which is `ACC-R09` with `ACC-R11` — the accounts area's own
rule, answered for a member rather than decided here. The household a test's acts are made by comes
from `tests.support.categories`, because a member is a member whichever area is asking (`IDN-R12`).
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import sqlalchemy as sa

from spendle.accounts.adapters import tables as account_tables
from spendle.accounts.adapters.matchable import SqlMatchableTransactions
from spendle.accounts.adapters.recurring import SqlRecurringTransactions
from spendle.accounts.adapters.scope import SqlReadableAccounts
from spendle.bills.adapters import tables
from spendle.bills.adapters.database import create_database
from spendle.bills.application.bills import (
    AddBill,
    ChangeBill,
    ConfirmCandidate,
    DismissCandidate,
    PauseBill,
    ReadBills,
    ReadOccurrences,
    RestoreCandidate,
    ResumeBill,
)
from spendle.bills.application.detection import RunDetection
from spendle.bills.application.matching import UnlinkTransaction
from spendle.bills.application.prices import AcceptPriceChange, LinkTransaction, ReadPriceHistory
from spendle.bills.application.states import ReadOccurrenceStates, ReadUpcoming, SkipOccurrence
from spendle.categories.adapters.income import SqlIncomeCategories
from spendle.identity.adapters.audit import SqlAuditTrail
from tests.support import accounts as accounts_api
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

# The six tables of `005` by name, so a helper can count or clear one without building SQL from a
# string. `BIL-R10` to `BIL-R13` are what the first two hold; `BIL-R07` and `BIL-R12` the next
# two; `BIL-R34` the fifth, which slice 5.6 fills; and `BIL-R27` the sixth, which slice 5.4
# writes.
TABLES: dict[str, sa.Table] = {
    "bills": tables.bills,
    "bill_occurrences": tables.bill_occurrences,
    "bill_candidates": tables.bill_candidates,
    "bill_dismissals": tables.bill_dismissals,
    "bill_price_history": tables.bill_price_history,
    "bill_unmatches": tables.bill_unmatches,
}


def new_id() -> str:
    """An id, shaped like the one the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


async def rows(database: TestDatabase, table: sa.Table) -> list[dict[str, Any]]:
    """Every row of `table` as the database holds it."""
    async with database.connect() as connection:
        result = await connection.execute(sa.select(table))
        return [dict(row) for row in result.mappings()]


async def count_of(database: TestDatabase, table: str) -> int:
    """How many rows one of this area's tables holds, counted by the database."""
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(TABLES[table]))
        return int(found.scalar_one())


async def bill_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored bill, oldest first, so a list read twice holds the same order (`BIL-R10`)."""
    held = await rows(database, tables.bills)
    return sorted(held, key=lambda row: (row["created_at"], str(row["id"])))


async def bill_row(database: TestDatabase, bill_id: str) -> dict[str, Any] | None:
    """One bill as the database holds it, or nothing when it is gone."""
    held = [row for row in await rows(database, tables.bills) if str(row["id"]) == bill_id]
    assert len(held) <= 1, f"{len(held)} bills share the id {bill_id}"
    return held[0] if held else None


async def candidate_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored candidate, by merchant and then id (`BIL-R07`)."""
    held = await rows(database, tables.bill_candidates)
    return sorted(held, key=lambda row: (str(row["merchant"]), str(row["id"])))


async def candidate_row(database: TestDatabase, candidate_id: str) -> dict[str, Any] | None:
    """One candidate as the database holds it, or nothing once a dismissal took it away."""
    held = [
        row
        for row in await rows(database, tables.bill_candidates)
        if str(row["id"]) == candidate_id
    ]
    assert len(held) <= 1, f"{len(held)} candidates share the id {candidate_id}"
    return held[0] if held else None


async def dismissal_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every recorded dismissal, oldest first (`BIL-R11`, `BIL-R12`)."""
    held = await rows(database, tables.bill_dismissals)
    return sorted(held, key=lambda row: (row["dismissed_at"], str(row["id"])))


async def occurrence_rows(database: TestDatabase, *, bill_id: str) -> list[dict[str, Any]]:
    """One bill's occurrences, by date — what slice 5.3 computes and slice 5.4 pays."""
    held = await rows(database, tables.bill_occurrences)
    return sorted(
        (row for row in held if str(row["bill_id"]) == bill_id), key=lambda row: row["due_date"]
    )


async def due_dates(database: TestDatabase, *, bill_id: str) -> list[date]:
    """One bill's due dates in order, which is what most of slice 5.3's assertions read."""
    return [row["due_date"] for row in await occurrence_rows(database, bill_id=bill_id)]


async def keep_only_the_occurrences(
    database: TestDatabase, *, bill_id: str, due_dates: list[date]
) -> None:
    """Arrange the state a scenario names: the bill holds these dates and no others.

    `BIL-S17` speaks of a bill with one paid occurrence and three open ones, which a schedule of
    twelve does not hold on its own, so a test that starts there arranges it by dropping the rest.
    """
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.delete(tables.bill_occurrences).where(
                tables.bill_occurrences.c.bill_id == bill_id,
                tables.bill_occurrences.c.due_date.not_in(due_dates),
            )
        )


async def mark_paid(database: TestDatabase, *, occurrence_id: str, transaction_id: str) -> None:
    """`BIL-R22`: the transaction that pays a date, written through this area's own metadata.

    A test that needs a paid date to *start* from — slice 5.3's `BIL-S17`, and slice 5.5's
    `BIL-S32`, which is about the text a state is read as — writes the one column a match writes,
    because the act that finds a payment is the wiring's (`BIL-R25`) and is driven over HTTP where
    the payment is what a test is about.
    """
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.update(tables.bill_occurrences)
            .where(tables.bill_occurrences.c.id == occurrence_id)
            .values(paid_transaction_id=transaction_id)
        )


async def mark_skipped(
    database: TestDatabase, *, occurrence_id: str, member_id: str, at: datetime
) -> None:
    """`BIL-R30`: a member's own skip, written through this area's own metadata.

    The act itself is `SkipOccurrence`, and a test that is about the skip drives that; this writes
    the two columns the act writes, for a test that starts from a date nobody has answered.
    """
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.update(tables.bill_occurrences)
            .where(tables.bill_occurrences.c.id == occurrence_id)
            .values(skipped_at=at, skipped_by_member_id=member_id)
        )


async def unmatch_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every refusal a member has recorded, oldest first (`BIL-R27`)."""
    held = await rows(database, tables.bill_unmatches)
    return sorted(held, key=lambda row: (row["unmatched_at"], str(row["id"])))


async def price_history_rows(database: TestDatabase, *, bill_id: str) -> list[dict[str, Any]]:
    """One bill's price history, by the day the price changed — slice 5.6's (`BIL-R34`)."""
    held = await rows(database, tables.bill_price_history)
    return sorted(
        (row for row in held if str(row["bill_id"]) == bill_id),
        key=lambda row: (row["changed_on"], str(row["id"])),
    )


async def transaction_row(database: TestDatabase, transaction_id: str) -> dict[str, Any] | None:
    """One transaction as the accounts area's own table holds it, for `BIL-R09`'s "unchanged"."""
    held = [
        row
        for row in await rows(database, account_tables.transactions)
        if str(row["id"]) == transaction_id
    ]
    assert len(held) <= 1, f"{len(held)} transactions share the id {transaction_id}"
    return held[0] if held else None


async def a_group_of(
    database: TestDatabase,
    *,
    account_id: str,
    description: str,
    amount_minor: int,
    dates: list[date],
    excluded_from_reports: bool = False,
    category_id: str | None = None,
) -> list[str]:
    """One row per date on one account, written through the accounts area's own support.

    The rows detection groups (`BIL-R01`) are the accounts area's table, so a test arranges them
    the way that area's own tests do rather than through this area's metadata — the same rule
    `tests/support/categories` follows for the rows a delete moves.
    """
    return [
        await accounts_api.add_transaction(
            database,
            account_id=account_id,
            amount_minor=amount_minor,
            description=description,
            posted_date=when,
            excluded_from_reports=excluded_from_reports,
            category_id=category_id,
        )
        for when in dates
    ]


def the_fifth_of(*months: int, year: int = 2026) -> list[date]:
    """The dates a monthly group falls on, for a test that names its months."""
    return [date(year, month, 5) for month in months]


@dataclass(frozen=True)
class Acts:
    """The area's acts over one application, which is what a test drives instead of a route.

    The routes that carry them arrive with the screens (slice 5.7), so what slices 5.2 to 5.6
    prove is a fact about the acts themselves (`CAT-S01`'s own note makes the same choice for
    `004`).
    """

    run_detection: RunDetection
    read_bills: ReadBills
    read_occurrences: ReadOccurrences
    read_states: ReadOccurrenceStates
    read_upcoming: ReadUpcoming
    confirm: ConfirmCandidate
    dismiss: DismissCandidate
    restore: RestoreCandidate
    add: AddBill
    change: ChangeBill
    pause: PauseBill
    resume: ResumeBill
    unlink: UnlinkTransaction
    skip: SkipOccurrence
    link: LinkTransaction
    read_prices: ReadPriceHistory
    accept_price: AcceptPriceChange


@asynccontextmanager
async def acts_on(database: TestDatabase, *, now: datetime = NOW) -> AsyncIterator[Acts]:
    """The acts of this area, over a real application on this file's database (`PLAN.md` section 3).

    Everything behind them is real: the store, the rules and the identity area's trail. The four
    answers that are another area's own — the recurring rows detection groups (`BIL-R01`), the
    income categories (`BIL-R06`), the transactions matching reads when a bill's dates are
    recomputed (`BIL-R25`) and the accounts a member may read (`BIL-R36`) — are that area's own
    adapters, handed in over this transaction's own connection, which is what makes a candidate and
    the rows it was found among one reading, a payment and the transaction it was found for one act,
    and a member's scope and the bills they read one answer.
    """
    made = create_database(
        database.url,
        recurring=SqlRecurringTransactions,
        income_categories=SqlIncomeCategories,
        matchable_transactions=SqlMatchableTransactions,
        readable_accounts=SqlReadableAccounts,
        trail=SqlAuditTrail,
    )
    clock = FixedClock(now)
    try:
        yield Acts(
            run_detection=RunDetection(database=made, clock=clock),
            read_bills=ReadBills(database=made),
            read_occurrences=ReadOccurrences(database=made),
            read_states=ReadOccurrenceStates(database=made, clock=clock),
            read_upcoming=ReadUpcoming(database=made, clock=clock),
            confirm=ConfirmCandidate(database=made, clock=clock),
            dismiss=DismissCandidate(database=made, clock=clock),
            restore=RestoreCandidate(database=made, clock=clock),
            add=AddBill(database=made, clock=clock),
            change=ChangeBill(database=made, clock=clock),
            pause=PauseBill(database=made, clock=clock),
            resume=ResumeBill(database=made, clock=clock),
            unlink=UnlinkTransaction(database=made, clock=clock),
            skip=SkipOccurrence(database=made, clock=clock),
            link=LinkTransaction(database=made, clock=clock),
            read_prices=ReadPriceHistory(database=made),
            accept_price=AcceptPriceChange(database=made, clock=clock),
        )
    finally:
        await made.dispose()
