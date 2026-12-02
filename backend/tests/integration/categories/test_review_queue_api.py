"""The review queue over real HTTP — slice 4.7's half of `CAT-S22` to `CAT-S25`.

Slice 4.5 decided what the queue holds and what the one act writes; what is new here is the two
routes, and the fact `CAT-S23` needs from a *route that already existed*: setting a category from a
queue row is the transactions screen's own edit (`ACC-R22`), so this file drives that act through
`PATCH /api/transactions/{id}` and watches the queue answer the change. That is the whole point of
`CAT-R25`'s "one action in the queue" — the queue itself invents no way to set a category.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest

from spendle.shared.domain.viewer import Role
from tests.support import identity
from tests.support.accounts import create_account, create_transaction, edit_transaction
from tests.support.api import app_on, joined, signed_in
from tests.support.categories import (
    leave_uncategorized,
    of_name,
    read_categories,
    read_review_queue,
)
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


async def a_household_with_a_queue(
    client: httpx.AsyncClient, *, token: str
) -> tuple[str, list[str]]:
    """One account and three rows: two waiting for a category, one already carrying one."""
    made = await create_account(client, token=token, name="Everyday Checking")
    assert made.status_code == 201, made.text
    account_id = str(made.json()["account"]["id"])
    held = (await read_categories(client)).json()["categories"]
    groceries = str(of_name(held, name="Groceries")["id"])
    waiting: list[str] = []
    for day, description in ((6, "Corner shop"), (3, "Coffee bar")):
        written = await create_transaction(
            client,
            token=token,
            account_id=account_id,
            posted_date=f"2026-12-{day:02d}",
            amount="-9.00",
            description=description,
        )
        assert written.status_code == 201, written.text
        waiting.append(str(written.json()["transaction"]["id"]))
    categorized = await create_transaction(
        client,
        token=token,
        account_id=account_id,
        posted_date="2026-12-01",
        amount="-40.00",
        description="WHOLE FOODS",
        category_id=groceries,
    )
    assert categorized.status_code == 201, categorized.text
    return account_id, waiting


@pytest.mark.anyio
async def test_CAT_S22_the_queue_holds_the_uncategorized_newest_first_with_the_count(
    database: TestDatabase,
) -> None:
    """`CAT-R24`, `CAT-R26`: the two rows that wait, the order, and the count beside them."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        _account_id, waiting = await a_household_with_a_queue(browser, token=token)
        answer = await read_review_queue(browser)

    assert answer.status_code == 200, answer.text
    facts = answer.json()
    assert facts["count"] == 2
    assert [one["id"] for one in facts["transactions"]] == waiting
    assert facts["transactions"][0]["posted_date"] == "2026-12-06"
    assert facts["transactions"][0]["account_name"] == "Everyday Checking"
    assert facts["transactions"][0]["amount_minor"] == -900


@pytest.mark.anyio
async def test_CAT_S23_setting_a_category_from_the_queue_takes_the_row_out_of_it(
    database: TestDatabase,
) -> None:
    """`CAT-R25` with `ACC-R22`: the act is the transactions screen's edit, and the row leaves."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        _account_id, waiting = await a_household_with_a_queue(browser, token=token)
        held = (await read_categories(browser)).json()["categories"]
        dining = str(of_name(held, name="Dining")["id"])

        changed = await edit_transaction(browser, waiting[1], token=token, category_id=dining)
        after = await read_review_queue(browser)

    assert changed.status_code == 200, changed.text
    assert after.json()["count"] == 1
    assert [one["id"] for one in after.json()["transactions"]] == [waiting[0]]


@pytest.mark.anyio
async def test_CAT_S24_a_member_leaves_one_uncategorized_and_it_leaves_the_queue(
    database: TestDatabase,
) -> None:
    """`CAT-R27`, `CAT-R36`: the act writes the one value that keeps a rule away, and no category.

    The row keeps no category, and the act run a second time is the same answer: what it writes is a
    value about a state, not a change to one.
    """
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        _account_id, waiting = await a_household_with_a_queue(browser, token=token)

        left = await leave_uncategorized(browser, waiting[0], token=token)
        after = await read_review_queue(browser)
        row = (await browser.get(f"/api/transactions/{waiting[0]}")).json()["transaction"]
        refused = await leave_uncategorized(browser, waiting[0], token=token)

    assert left.status_code == 204
    assert after.json()["count"] == 1
    assert [one["id"] for one in after.json()["transactions"]] == [waiting[1]]
    assert row["category_id"] is None
    assert refused.status_code == 204, "the act is idempotent: the row is still uncategorized"


@pytest.mark.anyio
async def test_CAT_S25_a_viewer_reads_the_queue_and_is_refused_the_act(
    database: TestDatabase,
) -> None:
    """`CAT-R28`: the read takes no role, and the act asks for one before anything is written."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        _account_id, waiting = await a_household_with_a_queue(browser, token=token)
    await identity.add_member(database, login_name="jordan", created_at=NOW, role=Role.VIEWER)

    async with joined(app, login_name="jordan") as (viewer, viewer_token):
        read = await read_review_queue(viewer)
        refused = await leave_uncategorized(viewer, waiting[0], token=viewer_token)
        still = await read_review_queue(viewer)

    assert read.status_code == 200
    assert read.json()["count"] == 2
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "forbidden"
    assert still.json()["count"] == 2
