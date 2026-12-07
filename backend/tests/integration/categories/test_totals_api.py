"""The month's figures, read from the endpoint `CAT-R34` names — slice 4.7's half of `CAT-S30`.

The arithmetic is slice 4.6's, and its own test file proves it over the real schema. What is new
here is the route: `CAT-R34` says a category's monthly figure is reproducible from the API, and
`CAT-R35` says the categories endpoint, the dashboard and the forecast return the same figures for
the same viewer. Two of those three readers do not exist until phases 6 and 8 — what this file
proves is the one that does, reached through a real request, and that two members who may read the
same accounts are answered identically because the *request* is scoped and not the answer.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from spendle.shared.domain.viewer import Role
from tests.support import identity
from tests.support.accounts import (
    change_visibility,
    create_account,
    create_transaction,
    read_accounts,
)
from tests.support.api import app_on, joined, signed_in
from tests.support.categories import of_name, read_categories, read_totals
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
DECEMBER = "2026-12"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


async def an_account(client: httpx.AsyncClient, *, token: str | None) -> str:
    """One account of the household's, made the way a member makes one (`ACC-R05`)."""
    made = await create_account(client, token=token, name="Everyday Checking")
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


@pytest.mark.anyio
async def test_CAT_S26_a_month_is_reproduced_from_the_endpoint(database: TestDatabase) -> None:
    """`CAT-R34`: the figure a screen shows is the figure the API answers with."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        held = (await read_categories(browser)).json()["categories"]
        groceries = str(of_name(held, name="Groceries")["id"])
        for amount in ("-50.00", "-25.00"):
            written = await create_transaction(
                browser,
                token=token,
                account_id=account_id,
                posted_date="2026-12-04",
                amount=amount,
                description="WHOLE FOODS",
                category_id=groceries,
            )
            assert written.status_code == 201, written.text

        answer = await read_totals(browser, month=DECEMBER)

    assert answer.status_code == 200, answer.text
    facts = answer.json()
    assert facts["month"] == DECEMBER
    assert facts["time_zone"] == "America/New_York"
    assert facts["currency"] == "USD"
    assert facts["counted"] == 2
    assert facts["spending_minor"] == -7500
    assert of_name(facts["categories"], name="Groceries")["amount_minor"] == -7500
    assert of_name(facts["categories"], name="Dining")["amount_minor"] == 0
    assert facts["uncategorized"] == {"amount_minor": 0, "income_minor": 0, "counted": 0}
    assert facts["accounts_without_rows"] == []


@pytest.mark.anyio
async def test_CAT_S29_the_answer_names_the_month_the_count_and_what_is_uncategorized(
    database: TestDatabase,
) -> None:
    """`CAT-R32`, `CAT-R33`: an incomplete categorisation is visible rather than hidden."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        written = await create_transaction(
            browser,
            token=token,
            account_id=account_id,
            posted_date="2026-12-06",
            amount="-12.00",
            description="Corner shop",
        )
        assert written.status_code == 201, written.text

        facts = (await read_totals(browser, month=DECEMBER)).json()

    assert facts["month"] == DECEMBER
    assert facts["time_zone"] == "America/New_York"
    assert facts["counted"] == 1
    assert facts["uncategorized"] == {"amount_minor": -1200, "income_minor": 0, "counted": 1}
    assert facts["spending_minor"] == 0, "uncategorized money is not part of spending (CAT-R33)"


@pytest.mark.anyio
async def test_CAT_S36_the_endpoint_answers_money_in_with_no_category_on_its_own(
    database: TestDatabase,
) -> None:
    """`CAT-S36`, `CAT-R33`: -40.00 out and +500.00 in with no category, answered apart."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        rows = (("-40.00", "Corner shop"), ("500.00", "Transfer from a friend"))
        for amount, description in rows:
            written = await create_transaction(
                browser,
                token=token,
                account_id=account_id,
                posted_date="2026-12-06",
                amount=amount,
                description=description,
            )
            assert written.status_code == 201, written.text

        facts = (await read_totals(browser, month=DECEMBER)).json()

    assert facts["uncategorized"] == {"amount_minor": -4000, "income_minor": 50000, "counted": 2}
    assert facts["spending_minor"] == 0, "uncategorized money is not part of spending (CAT-R33)"
    assert facts["income_minor"] == 0, "uncategorized money is not part of income (CAT-R33)"
    assert facts["counted"] == 2


@pytest.mark.anyio
async def test_CAT_S30_two_members_who_may_read_the_same_accounts_read_the_same_figures(
    database: TestDatabase,
) -> None:
    """`CAT-R35`: identical figures for identical access."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        shared = await an_account(browser, token=token)
        held = (await read_categories(browser)).json()["categories"]
        groceries = str(of_name(held, name="Groceries")["id"])
        written = await create_transaction(
            browser,
            token=token,
            account_id=shared,
            posted_date="2026-12-08",
            amount="-40.00",
            description="WHOLE FOODS",
            category_id=groceries,
        )
        assert written.status_code == 201, written.text
        as_owner = (await read_totals(browser, month=DECEMBER)).json()

    await identity.add_member(database, login_name="alex", created_at=NOW, role=Role.MEMBER)

    async with joined(app, login_name="alex") as (member, _member_token):
        as_member = (await read_totals(member, month=DECEMBER)).json()

    def held_figures(facts: dict[str, Any]) -> list[tuple[str, str, int]]:
        return [
            (str(one["category_id"]), str(one["kind"]), int(one["amount_minor"]))
            for one in facts["categories"]
        ]

    assert as_member["counted"] == as_owner["counted"] == 1
    assert as_member["spending_minor"] == as_owner["spending_minor"] == -4000
    assert as_member["uncategorized"] == as_owner["uncategorized"]
    assert held_figures(as_member) == held_figures(as_owner)


@pytest.mark.anyio
async def test_CAT_S30_a_private_account_is_in_its_owners_figures_and_no_others(
    database: TestDatabase,
) -> None:
    """`CAT-R35` with `ACC-R11`: what a member may not read is not in their figure either."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        private = await an_account(browser, token=token)
        hidden = await change_visibility(browser, private, visibility="PRIVATE", token=token)
        assert hidden.status_code == 200, hidden.text
        held = (await read_categories(browser)).json()["categories"]
        groceries = str(of_name(held, name="Groceries")["id"])
        written = await create_transaction(
            browser,
            token=token,
            account_id=private,
            posted_date="2026-12-09",
            amount="-30.00",
            description="WHOLE FOODS",
            category_id=groceries,
        )
        assert written.status_code == 201, written.text
        as_owner = (await read_totals(browser, month=DECEMBER)).json()

    await identity.add_member(database, login_name="alex", created_at=NOW, role=Role.MEMBER)

    async with joined(app, login_name="alex") as (member, _member_token):
        seen = await read_accounts(member)
        as_member = (await read_totals(member, month=DECEMBER)).json()

    assert seen.json()["accounts"] == []
    assert as_owner["spending_minor"] == -3000
    assert as_member["counted"] == 0
    assert as_member["spending_minor"] == 0


@pytest.mark.anyio
async def test_the_month_is_a_query_word_a_request_must_state(database: TestDatabase) -> None:
    """`CAT-R32`: the answer names the month, so the request has to say which one."""
    app = app_on(database)
    async with signed_in(app) as (browser, _token):
        asked = await browser.get("/api/categories/totals")

    assert asked.status_code == 422
    assert asked.json()["error"]["code"] == "invalid_date"
