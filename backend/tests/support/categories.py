"""Support for the categories area's tests: rows written to the schema, and read back from it.

`PLAN.md` section 4 asks for the real database and the real tables, so a test that needs a stored
category or rule writes it through `spendle.categories.adapters.tables` — the metadata the
repositories use — and the file fails the moment the migration and that metadata disagree. The
identity and accounts rows those tables point at are written through their own areas' metadata, as
`tests/support/accounts` does, because an area's metadata cannot name another area's table
(`tests/unit/test_layering.py`).
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa

from spendle.accounts.adapters.candidates import SqlRuleCandidates
from spendle.accounts.adapters.categorised import SqlCategorisedRows
from spendle.accounts.adapters.known import SqlKnownAccounts
from spendle.accounts.adapters.totals import SqlCountedTransactions
from spendle.accounts.adapters.waiting import SqlWaitingTransactions
from spendle.categories.adapters import tables
from spendle.categories.adapters.database import create_database
from spendle.categories.application.applications import (
    ApplyRule,
    CreateRuleFromATransaction,
    UndoRuleApplication,
)
from spendle.categories.application.categories import (
    CreateCategory,
    DeleteCategory,
    ReadCategories,
    RecolorCategory,
    RenameCategory,
)
from spendle.categories.application.queue import LeaveUncategorized, ReadReviewQueue
from spendle.categories.application.rules import (
    CreateRule,
    DeleteRule,
    ReadRules,
    SetRuleState,
)
from spendle.categories.application.totals import ReadMonthlyTotals
from spendle.categories.domain.categories import NAME_MAX_LENGTH as CATEGORY_NAME_MAX
from spendle.categories.domain.categories import CategoryColor, CategoryKind
from spendle.identity.adapters import tables as identity_tables
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def new_id() -> str:
    """An id, shaped like the one the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


async def rows(database: TestDatabase, table: sa.Table) -> list[dict[str, Any]]:
    """Every row of `table` as the database holds it."""
    async with database.connect() as connection:
        result = await connection.execute(sa.select(table))
        return [dict(row) for row in result.mappings()]


async def category_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored category, by name and then id (`CAT-R11`).

    The order is the one the repository reads in — the generated name key, so the order does not
    depend on when a row happened to be made — which is what a list read twice has to hold.
    """
    held = await rows(database, tables.categories)
    return sorted(held, key=lambda row: (row["name_key"], str(row["id"])))


async def category_row(database: TestDatabase, category_id: str) -> dict[str, Any] | None:
    """One category as the database holds it, or nothing when it is gone (`CAT-R08`)."""
    held = [row for row in await rows(database, tables.categories) if str(row["id"]) == category_id]
    assert len(held) <= 1, f"{len(held)} categories share the id {category_id}"
    return held[0] if held else None


async def rule_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored rule, by priority (`CAT-R15`)."""
    held = await rows(database, tables.category_rules)
    return sorted(held, key=lambda row: (row["priority"], str(row["id"])))


async def rule_application_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every row an application of a rule changed, by transaction (`CAT-R20`, `CAT-R21`).

    Read straight from the table, because what an application did is what the undo restores from: a
    test that asserts only the act's answer would not see a record the act failed to write.
    """
    held = await rows(database, tables.rule_application_changes)
    return sorted(held, key=lambda row: (str(row["application_id"]), str(row["transaction_id"])))


async def count_of(database: TestDatabase, table: str) -> int:
    """How many rows one of this area's tables holds, counted by the database."""
    counted = {"categories": tables.categories, "category_rules": tables.category_rules}[table]
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(counted))
        return int(found.scalar_one())


async def add_category(
    database: TestDatabase,
    *,
    household_id: str,
    name: str,
    kind: CategoryKind | str = CategoryKind.EXPENSE,
    color: CategoryColor | str = CategoryColor.CHART_3,
    created_at: datetime = NOW,
    category_id: str | None = None,
) -> str:
    """A category written straight to the schema, for the state a test needs to start from.

    The row is written the way a migration's own column list allows, one statement and one commit,
    so a caller can ask what the schema does with a row no rule would have made — a name of 41
    characters, a colour outside the palette — rather than only the ones the application writes.

    `category_id` is settable because a test that was written before this table existed names its
    categories with ids of its own (`tests/support/accounts`' `new_id`): what it labels a row with
    is a category, and now that the column has a key (`0011`) the row has to exist.
    """
    made_id = new_id() if category_id is None else category_id
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.categories).values(
                id=made_id,
                household_id=household_id,
                name=name,
                kind=CategoryKind(kind).value,
                color=CategoryColor(color).value,
                created_at=created_at,
            )
        )
    return made_id


async def label_categories(database: TestDatabase, *rows: tuple[str, str]) -> None:
    """Write the categories a test labels its transactions with, by id and name (`CAT-R01`).

    A test written before the categories table existed used ids nothing holds, which was enough
    while `transactions.category_id` was a column and nothing more. Slice 4.2's key holds it to a
    real row (`0011`), so those ids have to be rows: this writes each of them into the one household
    the instance holds (`IDN-R01`), through this area's own metadata.
    """
    household_id = str((await identity.the_household(database))["id"])
    for category_id, name in rows:
        await add_category(database, category_id=category_id, household_id=household_id, name=name)


async def add_rule(
    database: TestDatabase,
    *,
    household_id: str,
    category_id: str,
    priority: int,
    description_test: str | None = "CONTAINS",
    description_value: str | None = "WHOLE FOODS",
    payee_test: str | None = None,
    payee_value: str | None = None,
    amount_min_minor: int | None = None,
    amount_max_minor: int | None = None,
    account_id: str | None = None,
    state: str = "ACTIVE",
    created_at: datetime = NOW,
) -> str:
    """A rule written straight to the schema (`CAT-R12`, `CAT-R13`)."""
    rule_id = new_id()
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.category_rules).values(
                id=rule_id,
                household_id=household_id,
                category_id=category_id,
                priority=priority,
                state=state,
                description_test=description_test,
                description_value=description_value,
                payee_test=payee_test,
                payee_value=payee_value,
                amount_min_minor=amount_min_minor,
                amount_max_minor=amount_max_minor,
                account_id=account_id,
                created_at=created_at,
            )
        )
    return rule_id


#: The longest name `CAT-R02` allows, for a test that wants the boundary rather than a round number.
LONGEST_NAME = "n" * CATEGORY_NAME_MAX


@dataclass(frozen=True)
class Household:
    """A household and the three members a test's acts are made by (`IDN-R12`, `CAT-R06`)."""

    id: str
    owner: Viewer
    member: Viewer
    viewer: Viewer


@dataclass(frozen=True)
class Acts:
    """The area's acts over one application, which is what a test drives instead of a route."""

    create: CreateCategory
    read: ReadCategories
    rename: RenameCategory
    recolor: RecolorCategory
    delete: DeleteCategory
    create_rule: CreateRule
    read_rules: ReadRules
    set_rule_state: SetRuleState
    delete_rule: DeleteRule
    apply_rule: ApplyRule
    undo_application: UndoRuleApplication
    create_rule_from_a_transaction: CreateRuleFromATransaction
    read_queue: ReadReviewQueue
    leave_uncategorized: LeaveUncategorized
    read_totals: ReadMonthlyTotals


def _viewer(household_id: str, member_id: str, role: Role) -> Viewer:
    """A member of a household, as a request carries them (`SPD-R10`, `IDN-R48`)."""
    return Viewer(
        household_id=household_id, member_id=member_id, role=role, time_zone="America/New_York"
    )


async def a_household_of_three(database: TestDatabase) -> Household:
    """A household with an active Owner, Member and Viewer in it (`IDN-R12`, `CAT-R06`).

    The rows go through the identity area's own support, so what the acts are judged by is a real
    member of a real household rather than a value this module made up — and every act a test drives
    is one a request would have carried.
    """
    async with database.connect() as connection, connection.begin():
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
    return Household(
        id=household_id,
        owner=_viewer(
            household_id,
            await identity.add_member(database, login_name="sam", created_at=NOW, role=Role.OWNER),
            Role.OWNER,
        ),
        member=_viewer(
            household_id,
            await identity.add_member(
                database, login_name="alex", created_at=NOW, role=Role.MEMBER
            ),
            Role.MEMBER,
        ),
        viewer=_viewer(
            household_id,
            await identity.add_member(
                database, login_name="jordan", created_at=NOW, role=Role.VIEWER
            ),
            Role.VIEWER,
        ),
    )


@asynccontextmanager
async def acts_on(database: TestDatabase, *, now: datetime = NOW) -> AsyncIterator[Acts]:
    """The acts of this area, over a real application on this file's database (`PLAN.md` §3).

    A test drives the acts rather than a route, because the routes that carry them arrive with the
    screens (slice 4.7) and what slices 4.2 to 4.6 prove is a fact about the acts. Everything behind
    them is real: the store, the rules and the trail. The five the accounts area owns — the rows a
    delete moves, the rows a rule's act reads and writes, the rows the review queue holds, the rows
    a month's figures are made of, and the account a rule's condition may name — and the identity
    area's trail are handed in exactly as the composition root hands them, so a record commits with
    the act it records.
    """
    made = create_database(
        database.url,
        trail=SqlAuditTrail,
        categorised=SqlCategorisedRows,
        accounts=SqlKnownAccounts,
        rule_transactions=SqlRuleCandidates,
        waiting_transactions=SqlWaitingTransactions,
        counted_transactions=SqlCountedTransactions,
    )
    clock = FixedClock(now)
    try:
        yield Acts(
            create=CreateCategory(database=made, clock=clock),
            read=ReadCategories(database=made),
            rename=RenameCategory(database=made, clock=clock),
            recolor=RecolorCategory(database=made, clock=clock),
            delete=DeleteCategory(database=made, clock=clock),
            create_rule=CreateRule(database=made, clock=clock),
            read_rules=ReadRules(database=made),
            set_rule_state=SetRuleState(database=made),
            delete_rule=DeleteRule(database=made),
            apply_rule=ApplyRule(database=made, clock=clock),
            undo_application=UndoRuleApplication(database=made, clock=clock),
            create_rule_from_a_transaction=CreateRuleFromATransaction(database=made, clock=clock),
            read_queue=ReadReviewQueue(database=made),
            leave_uncategorized=LeaveUncategorized(database=made),
            read_totals=ReadMonthlyTotals(database=made),
        )
    finally:
        await made.dispose()
