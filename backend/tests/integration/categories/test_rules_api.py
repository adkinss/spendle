"""A rule's acts over real HTTP — slice 4.7's half of `CAT-S10` to `CAT-S21`.

Slices 4.3 and 4.4 decided every rule of a rule: which conditions it may hold, how a description is
compared, which priority wins, what an application may change and what it may not. What is new here
is that a screen can reach those acts — and one act no use case held: `CAT-R19` says a Viewer may
not "create, **change**, pause or delete a rule", and until this slice nothing in the code changed
a rule. The mock had drawn an Edit control and a Save since its first render, so the gap was the
page's rather than the spec's, and the folder's README records it.

Every request here is a real one, through the entrypoint's own composition, so a refusal arrives as
the code a form branches on (`SPD-R27`) and an application's report is read the way the
apply-to-existing screen reads it.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest

from spendle.shared.domain.viewer import Role
from tests.support import identity
from tests.support.accounts import create_account, create_transaction, read_transaction
from tests.support.api import app_on, joined, signed_in
from tests.support.categories import (
    apply_rule,
    create_rule,
    create_rule_from_transaction,
    delete_rule,
    edit_rule,
    of_name,
    read_categories,
    read_rule,
    read_rules,
    set_rule_state,
    undo_application,
)
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
DECEMBER = "2026-12"
WHOLE_FOODS: dict[str, object] = {
    "description_test": "CONTAINS",
    "description_value": "WHOLE FOODS",
}


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


async def two_categories(client: httpx.AsyncClient) -> tuple[str, str]:
    """Groceries and Dining, by id, which are the two categories a rule's tests assign."""
    held = (await read_categories(client)).json()["categories"]
    return str(of_name(held, name="Groceries")["id"]), str(of_name(held, name="Dining")["id"])


async def an_account(client: httpx.AsyncClient, *, token: str | None) -> str:
    """One account of the household's (`ACC-R05`), which a transaction and a condition need."""
    made = await create_account(client, token=token, name="Everyday Checking")
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


@pytest.mark.anyio
async def test_CAT_R12_and_R15_rules_are_read_in_the_order_they_are_tried(
    database: TestDatabase,
) -> None:
    """`CAT-R12`, `CAT-R15`: a rule carries its conditions, and the order is the priority's."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        groceries, dining = await two_categories(browser)
        second = await create_rule(
            browser, category_id=dining, priority=20, token=token, **WHOLE_FOODS
        )
        first = await create_rule(
            browser, category_id=groceries, priority=10, token=token, **WHOLE_FOODS
        )
        read = await read_rules(browser)

    assert second.status_code == first.status_code == 201
    made = first.json()["rule"]
    assert made["priority"] == 10
    assert made["state"] == "ACTIVE"
    assert made["category_id"] == groceries
    assert made["description_test"] == "CONTAINS"
    assert made["description_value"] == "WHOLE FOODS"
    assert made["account_id"] is None
    assert [(one["priority"], one["category_id"]) for one in read.json()["rules"]] == [
        (10, groceries),
        (20, dining),
    ]


@pytest.mark.anyio
async def test_CAT_S21_a_taken_priority_and_a_rule_with_no_condition_are_refused(
    database: TestDatabase,
) -> None:
    """`CAT-R12`: a priority is unique in the household, and a rule has at least one condition."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        groceries, dining = await two_categories(browser)
        await create_rule(browser, category_id=groceries, priority=10, token=token, **WHOLE_FOODS)
        taken = await create_rule(
            browser, category_id=dining, priority=10, token=token, **WHOLE_FOODS
        )
        empty = await create_rule(browser, category_id=dining, priority=30, token=token)

    assert taken.status_code == 409
    assert taken.json()["error"]["code"] == "rule_priority_taken"
    assert empty.status_code == 422
    assert empty.json()["error"]["code"] == "rule_needs_a_condition"


@pytest.mark.anyio
async def test_CAT_S21_pausing_keeps_a_rule_in_the_list_and_resuming_puts_it_back(
    database: TestDatabase,
) -> None:
    """`CAT-R15`, `CAT-R19`: pausing is an act, and what it matched before keeps its category."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        groceries, _dining = await two_categories(browser)
        made = await create_rule(
            browser, category_id=groceries, priority=10, token=token, **WHOLE_FOODS
        )
        rule_id = str(made.json()["rule"]["id"])

        paused = await set_rule_state(browser, rule_id, state="PAUSED", token=token)
        still_listed = await read_rules(browser)
        resumed = await set_rule_state(browser, rule_id, state="ACTIVE", token=token)

    assert paused.status_code == 200
    assert paused.json()["rule"]["state"] == "PAUSED"
    assert [(one["id"], one["state"]) for one in still_listed.json()["rules"]] == [
        (rule_id, "PAUSED")
    ]
    assert resumed.json()["rule"]["state"] == "ACTIVE"


@pytest.mark.anyio
async def test_CAT_R19_a_rule_can_be_changed_without_giving_up_its_own_priority(
    database: TestDatabase,
) -> None:
    """`CAT-R19`'s "change": the same rules a create meets, with the rule's own row left out."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        groceries, dining = await two_categories(browser)
        made = await create_rule(
            browser, category_id=groceries, priority=10, token=token, **WHOLE_FOODS
        )
        rule_id = str(made.json()["rule"]["id"])

        kept = await edit_rule(
            browser,
            rule_id,
            category_id=dining,
            priority=10,
            token=token,
            description_test="STARTS_WITH",
            description_value="WHOLE",
        )
        emptied = await edit_rule(
            browser, rule_id, category_id=dining, priority=5, token=token, description_value=None
        )
        one = await read_rule(browser, rule_id)

    assert kept.status_code == 200, kept.text
    assert kept.json()["rule"]["category_id"] == dining
    assert kept.json()["rule"]["priority"] == 10
    assert kept.json()["rule"]["description_test"] == "STARTS_WITH"
    assert emptied.status_code == 422
    assert emptied.json()["error"]["code"] == "rule_needs_a_condition"
    assert one.json()["rule"]["priority"] == 10
    assert one.json()["rule"]["description_value"] == "WHOLE"


@pytest.mark.anyio
async def test_CAT_R19_and_S15_a_viewer_creates_pauses_deletes_and_applies_nothing(
    database: TestDatabase,
) -> None:
    """`CAT-R19`: the role is refused by every act of a rule, before anything is read."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        groceries, dining = await two_categories(browser)
        made = await create_rule(
            browser, category_id=groceries, priority=10, token=token, **WHOLE_FOODS
        )
        rule_id = str(made.json()["rule"]["id"])
    await identity.add_member(database, login_name="jordan", created_at=NOW, role=Role.VIEWER)

    async with joined(app, login_name="jordan") as (viewer, viewer_token):
        read = await read_rules(viewer)
        refused = [
            await create_rule(
                viewer, category_id=dining, priority=40, token=viewer_token, **WHOLE_FOODS
            ),
            await set_rule_state(viewer, rule_id, state="PAUSED", token=viewer_token),
            await delete_rule(viewer, rule_id, token=viewer_token),
            await apply_rule(viewer, rule_id, token=viewer_token),
        ]

    assert read.status_code == 200, "a Viewer reads the rules; what it may not do is change one"
    assert [one.status_code for one in refused] == [403, 403, 403, 403]
    assert all(one.json()["error"]["code"] == "forbidden" for one in refused)


@pytest.mark.anyio
async def test_CAT_S16_a_rule_from_a_transaction_prefills_the_description_payee_and_account(
    database: TestDatabase,
) -> None:
    """`CAT-R18`: what a member starts from is the row's own description, payee and account."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        groceries, _dining = await two_categories(browser)
        written = await create_transaction(
            browser,
            token=token,
            account_id=account_id,
            posted_date="2026-12-05",
            amount="-52.10",
            description="Whole Foods, Mkt",
            payee="Whole Foods",
        )
        assert written.status_code == 201, written.text

        made = await create_rule_from_transaction(
            browser,
            transaction_id=str(written.json()["transaction"]["id"]),
            category_id=groceries,
            priority=10,
            token=token,
        )

    assert made.status_code == 201, made.text
    rule = made.json()["rule"]
    assert rule["description_test"] == "CONTAINS"
    assert rule["description_value"] == "Whole Foods, Mkt"
    assert rule["payee_test"] == "EQUALS"
    assert rule["payee_value"] == "Whole Foods"
    assert rule["account_id"] == account_id
    assert rule["priority"] == 10


@pytest.mark.anyio
async def test_CAT_S17_S18_and_S19_an_application_reports_then_changes_then_undoes(
    database: TestDatabase,
) -> None:
    """`CAT-R20` to `CAT-R23`: the report changes nothing, the confirmation does, the undo restores.

    Three of the four rows are written before the rule exists, because `CAT-R16` applies a rule at
    the moment a transaction is made: what an application over existing rows is *for* is the rows
    that were stored while the rule was not there. The fourth row does not match, and must not move.
    """
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        groceries, dining = await two_categories(browser)
        matching: list[str] = []
        for description in ("WHOLE FOODS MKT 104", "WHOLE FOODS MKT 220"):
            written = await create_transaction(
                browser,
                token=token,
                account_id=account_id,
                posted_date="2026-12-07",
                amount="-30.00",
                description=description,
            )
            matching.append(str(written.json()["transaction"]["id"]))
        set_by_a_member = await create_transaction(
            browser,
            token=token,
            account_id=account_id,
            posted_date="2026-12-07",
            amount="-31.00",
            description="WHOLE FOODS MKT 330",
            category_id=dining,
        )
        untouched = await create_transaction(
            browser,
            token=token,
            account_id=account_id,
            posted_date="2026-12-07",
            amount="-32.00",
            description="Corner shop",
        )

        made = await create_rule(
            browser,
            category_id=groceries,
            priority=10,
            token=token,
            account_id=account_id,
            **WHOLE_FOODS,
        )
        rule_id = str(made.json()["rule"]["id"])

        report = await apply_rule(browser, rule_id, token=token)
        after_the_report = (await read_transaction(browser, matching[0])).json()["transaction"]
        confirmed = await apply_rule(browser, rule_id, token=token, confirm=True)
        application_id = str(confirmed.json()["application"]["application_id"])
        after_change = (await read_transaction(browser, matching[0])).json()["transaction"]
        undone = await undo_application(browser, rule_id, application_id, token=token)
        after_undo = (await read_transaction(browser, matching[0])).json()["transaction"]
        member_set = (
            await read_transaction(browser, str(set_by_a_member.json()["transaction"]["id"]))
        ).json()["transaction"]
        never_matched = (
            await read_transaction(browser, str(untouched.json()["transaction"]["id"]))
        ).json()["transaction"]

    assert report.status_code == 200, report.text
    first = report.json()["application"]
    assert first["changed"] == 2
    assert first["accounts_looked_at"] == 1
    assert first["skipped_a_member_set"] == 1
    assert first["skipped_a_split"] == 0
    assert first["application_id"] is None, "the report names no application (CAT-R20)"
    assert first["already_carried"] == []
    assert after_the_report["category_id"] is None, "the report changed nothing (CAT-R20)"

    assert confirmed.status_code == 200, confirmed.text
    ran = confirmed.json()["application"]
    assert ran["application_id"] == application_id
    assert ran["changed"] == 2
    assert after_change["category_id"] == groceries
    assert after_undo["category_id"] is None, "the undo restores what the row had (CAT-R21)"
    assert member_set["category_id"] == dining, "a category a member set is never overwritten"

    assert undone.status_code == 200, undone.text
    assert undone.json()["restored"] == 2
    assert never_matched["category_id"] is None
