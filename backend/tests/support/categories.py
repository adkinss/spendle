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

import httpx
import sqlalchemy as sa

from spendle.accounts.adapters.candidates import SqlRuleCandidates
from spendle.accounts.adapters.categorised import SqlCategorisedRows
from spendle.accounts.adapters.known import SqlKnownAccounts
from spendle.accounts.adapters.totals import SqlCountedTransactions
from spendle.accounts.adapters.waiting import SqlWaitingTransactions
from spendle.bills.adapters.categorised import SqlBillsForCategories
from spendle.categories.adapters import tables
from spendle.categories.adapters.database import create_database
from spendle.categories.adapters.exporting import SqlTheCategoryFiles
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
from spendle.tags.adapters.on_categories import SqlChosenRowsTags, SqlTiedTags
from tests.support import identity
from tests.support.api import headers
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


# The routes slice 4.7 adds, in one place, so a test names an act rather than a path. They are the
# acts of `Acts` above, over HTTP: the same use cases, reached the way a screen reaches them.
CATEGORIES_PATH = "/api/categories"
CATEGORY_TOTALS_PATH = f"{CATEGORIES_PATH}/totals"
CATEGORY_RULES_PATH = "/api/category-rules"
RULE_FROM_TRANSACTION_PATH = f"{CATEGORY_RULES_PATH}/from-transaction"
REVIEW_QUEUE_PATH = "/api/review-queue"
#: `CAT-R40`: one press that answers several chosen rows of the queue at once.
REVIEW_QUEUE_BULK_PATH = f"{REVIEW_QUEUE_PATH}/bulk"


def category_path(category_id: str) -> str:
    """`CAT-R08`, `CAT-R09`: one category, which is also where its delete is asked for."""
    return f"{CATEGORIES_PATH}/{category_id}"


def category_rename_path(category_id: str) -> str:
    """`CAT-R02`, `CAT-R06`: the act that changes a category's name."""
    return f"{CATEGORIES_PATH}/{category_id}/rename"


def category_recolor_path(category_id: str) -> str:
    """`CAT-R05`, `CAT-R06`: the act that changes a category's colour."""
    return f"{CATEGORIES_PATH}/{category_id}/recolor"


def rule_path(rule_id: str) -> str:
    """`CAT-R12`: one rule, which is also where its edit and its delete are asked for."""
    return f"{CATEGORY_RULES_PATH}/{rule_id}"


def rule_state_path(rule_id: str) -> str:
    """`CAT-R19`, `CAT-S21`: the act that pauses a rule or resumes it."""
    return f"{CATEGORY_RULES_PATH}/{rule_id}/state"


def rule_applications_path(rule_id: str) -> str:
    """`CAT-R20`: applying a rule to what already exists — the report, then the application."""
    return f"{CATEGORY_RULES_PATH}/{rule_id}/applications"


def rule_application_path(rule_id: str, application_id: str) -> str:
    """`CAT-R21`: one application, which is what the undo is asked about."""
    return f"{CATEGORY_RULES_PATH}/{rule_id}/applications/{application_id}"


def leave_uncategorized_path(transaction_id: str) -> str:
    """`CAT-R27`: the act that takes one transaction out of the queue on purpose."""
    return f"{REVIEW_QUEUE_PATH}/{transaction_id}/leave-uncategorized"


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
        billed=SqlBillsForCategories,
        accounts=SqlKnownAccounts,
        rule_transactions=SqlRuleCandidates,
        waiting_transactions=SqlWaitingTransactions,
        counted_transactions=SqlCountedTransactions,
        exporting=SqlTheCategoryFiles,
        tied_tags=SqlTiedTags,
        chosen_rows_tags=SqlChosenRowsTags,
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


def of_name(held: list[dict[str, Any]], *, name: str) -> dict[str, Any]:
    """One category of an answer's set by name, which is how a test says which one it means."""
    found = [one for one in held if one["name"] == name]
    assert len(found) == 1, f"the set holds {len(found)} categories named {name!r}"
    return found[0]


# The requests a screen makes, so a test names an act rather than a path and a body.
async def read_categories(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/categories`: the set, which every member reads the same (`CAT-R11`)."""
    return await client.get(CATEGORIES_PATH)


async def read_category(client: httpx.AsyncClient, category_id: str) -> httpx.Response:
    """`GET /api/categories/{id}`: one category, with what names it (`CAT-R08`)."""
    return await client.get(category_path(category_id))


async def create_category(
    client: httpx.AsyncClient,
    *,
    name: str,
    kind: str = "EXPENSE",
    color: str = "chart-5",
    token: str | None,
) -> httpx.Response:
    """`POST /api/categories`: an active member's new category (`CAT-R06`)."""
    body = {"name": name, "kind": kind, "color": color}
    return await client.post(CATEGORIES_PATH, json=body, headers=headers(token))


async def rename_category(
    client: httpx.AsyncClient, category_id: str, *, name: str, token: str | None
) -> httpx.Response:
    """`POST /api/categories/{id}/rename` (`CAT-R02`)."""
    return await client.post(
        category_rename_path(category_id), json={"name": name}, headers=headers(token)
    )


async def recolor_category(
    client: httpx.AsyncClient, category_id: str, *, color: str, token: str | None
) -> httpx.Response:
    """`POST /api/categories/{id}/recolor` (`CAT-R05`)."""
    return await client.post(
        category_recolor_path(category_id), json={"color": color}, headers=headers(token)
    )


async def delete_category(
    client: httpx.AsyncClient, category_id: str, *, target: str | None, token: str | None
) -> httpx.Response:
    """`DELETE /api/categories/{id}`: where its rows go is a query word, and it is required.

    `target` is another category's id or `uncategorized` (`CAT-R08`); `None` asks with no target at
    all, which is the request `CAT-R09` refuses rather than guesses.
    """
    params = {} if target is None else {"target": target}
    return await client.delete(category_path(category_id), params=params, headers=headers(token))


async def read_totals(client: httpx.AsyncClient, *, month: str) -> httpx.Response:
    """`GET /api/categories/totals?month=`: the month's figures (`CAT-R34`)."""
    return await client.get(CATEGORY_TOTALS_PATH, params={"month": month})


async def read_rules(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/category-rules`: the rules in the order they are tried (`CAT-R15`)."""
    return await client.get(CATEGORY_RULES_PATH)


async def read_rule(client: httpx.AsyncClient, rule_id: str) -> httpx.Response:
    """`GET /api/category-rules/{id}`: one rule, which is what the editor is shown."""
    return await client.get(rule_path(rule_id))


async def create_rule(
    client: httpx.AsyncClient,
    *,
    category_id: str,
    priority: int,
    token: str | None,
    **conditions: object,
) -> httpx.Response:
    """`POST /api/category-rules`: a rule written as its conditions (`CAT-R12`, `CAT-R13`)."""
    body = {"category_id": category_id, "priority": priority, **conditions}
    return await client.post(CATEGORY_RULES_PATH, json=body, headers=headers(token))


async def edit_rule(
    client: httpx.AsyncClient,
    rule_id: str,
    *,
    category_id: str,
    priority: int,
    token: str | None,
    **conditions: object,
) -> httpx.Response:
    """`PATCH /api/category-rules/{id}`: the rule as it is to stand (`CAT-R19`'s "change")."""
    body = {"category_id": category_id, "priority": priority, **conditions}
    return await client.patch(rule_path(rule_id), json=body, headers=headers(token))


async def set_rule_state(
    client: httpx.AsyncClient, rule_id: str, *, state: str, token: str | None
) -> httpx.Response:
    """`POST /api/category-rules/{id}/state` (`CAT-R19`, `CAT-S21`)."""
    return await client.post(
        rule_state_path(rule_id), json={"state": state}, headers=headers(token)
    )


async def delete_rule(
    client: httpx.AsyncClient, rule_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE /api/category-rules/{id}` (`CAT-R19`)."""
    return await client.delete(rule_path(rule_id), headers=headers(token))


async def create_rule_from_transaction(
    client: httpx.AsyncClient,
    *,
    transaction_id: str,
    category_id: str,
    priority: int,
    token: str | None,
) -> httpx.Response:
    """`POST /api/category-rules/from-transaction`: the three facts prefilled (`CAT-R18`)."""
    body = {"transaction_id": transaction_id, "category_id": category_id, "priority": priority}
    return await client.post(RULE_FROM_TRANSACTION_PATH, json=body, headers=headers(token))


async def apply_rule(
    client: httpx.AsyncClient, rule_id: str, *, token: str | None, confirm: bool = False
) -> httpx.Response:
    """`POST /api/category-rules/{id}/applications`: the report, or the application (`CAT-R20`)."""
    return await client.post(
        rule_applications_path(rule_id), json={"confirm": confirm}, headers=headers(token)
    )


async def undo_application(
    client: httpx.AsyncClient, rule_id: str, application_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE .../{id}/applications/{application_id}`: one application undone (`CAT-R21`)."""
    return await client.delete(
        rule_application_path(rule_id, application_id), headers=headers(token)
    )


async def read_review_queue(client: httpx.AsyncClient, **asked: str | int) -> httpx.Response:
    """`GET /api/review-queue`: the queue, one page of it, narrowed (`CAT-R24`, `CAT-R38`, `R39`).

    The page, the size and the five narrowings are the request's own words (`CAT-R38`, `CAT-R39`),
    so a test asks for a page the way a screen asks for one rather than reading the queue whole.
    """
    return await client.get(REVIEW_QUEUE_PATH, params=asked)


async def leave_uncategorized(
    client: httpx.AsyncClient, transaction_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/review-queue/{id}/leave-uncategorized` (`CAT-R27`)."""
    return await client.post(leave_uncategorized_path(transaction_id), headers=headers(token))


async def answer_review_queue_bulk(
    client: httpx.AsyncClient,
    *,
    action: str,
    transaction_ids: list[str],
    category_id: str | None = None,
    tag_ids: list[str] | None = None,
    token: str | None,
) -> httpx.Response:
    """`POST /api/review-queue/bulk`: several chosen rows answered in one press (`CAT-R40`).

    The action is one of the two a press makes — `SET_CATEGORY` with the category to set, or
    `LEAVE_UNCATEGORIZED` — and the rows are the ones a member ticked, so a test says what a member
    pressed rather than leaving the route to work it out. The tags are `TAG-R23`'s: what the bar
    held when the press was made, sent with it rather than in a request of their own.
    """
    body: dict[str, object] = {"action": action, "transaction_ids": list(transaction_ids)}
    if category_id is not None:
        body["category_id"] = category_id
    if tag_ids is not None:
        body["tag_ids"] = list(tag_ids)
    return await client.post(REVIEW_QUEUE_BULK_PATH, json=body, headers=headers(token))
