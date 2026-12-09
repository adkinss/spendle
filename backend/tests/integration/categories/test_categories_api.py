"""The set and its acts over real HTTP — slice 4.7's half of `CAT-S01` to `CAT-S09`.

The contracts are slices 4.1 to 4.6's; what is new here is that a screen can reach them. The tests
drive the real application (`tests/support/api`, which is the entrypoint's own `build`) over a
database the migrations made, so what they assert is a request, its refusals and its answer rather
than a use case's value. Everything behind the routes is real: the store, the rules and the trail.

Two of these tests could not be written before the routes existed. `CAT-S09`'s three members read
the set through three signed-in browsers, which is the only way to say that what is scoped is the
*request* and not the answer; and `CAT-S02`'s refusal is read as a code a form can mark, which is a
fact about a response (`SPD-R27`) rather than about an exception. The trail is read from its table
too, because a record an act failed to write is invisible in an answer.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest

from spendle.categories.domain.categories import DEFAULT_CATEGORIES
from spendle.shared.domain.viewer import Role
from tests.support import identity
from tests.support.api import app_on, joined, signed_in
from tests.support.categories import (
    create_category,
    delete_category,
    of_name,
    read_categories,
    read_category,
    recolor_category,
    rename_category,
)
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


def names_and_colours(held: list[dict[str, object]]) -> list[tuple[object, object]]:
    """What `CAT-R11` says is the same for every member, in the order the answer gave it."""
    return [(one["name"], one["color"]) for one in held]


@pytest.mark.anyio
async def test_CAT_S01_setup_creates_the_fourteen_and_the_endpoint_reads_them(
    database: TestDatabase,
) -> None:
    """`CAT-R03`, `CAT-R11`: the set setup makes is the set the endpoint answers with."""
    app = app_on(database)
    async with signed_in(app) as (browser, _token):
        read = await read_categories(browser)

    assert read.status_code == 200
    held = read.json()["categories"]
    assert len(held) == len(DEFAULT_CATEGORIES) == 14
    assert len({one["id"] for one in held}) == 14
    assert [one["name"] for one in held] == sorted(
        (one.name for one in DEFAULT_CATEGORIES), key=str.casefold
    )
    assert of_name(held, name="Salary")["kind"] == "INCOME"
    assert of_name(held, name="Other Income")["kind"] == "INCOME"
    assert of_name(held, name="Groceries")["kind"] == "EXPENSE"
    assert all(str(one["color"]).startswith("chart-") for one in held)


@pytest.mark.anyio
async def test_CAT_S02_a_name_already_in_use_is_refused_and_the_count_is_unchanged(
    database: TestDatabase,
) -> None:
    """`CAT-R02`: the refusal is a code a form can mark, and no row is written."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        refused = await create_category(browser, name="groceries", token=token)
        held = await read_categories(browser)

        assert refused.status_code == 409
        assert refused.json()["error"]["code"] == "duplicate_category_name"
        assert len(held.json()["categories"]) == 14


@pytest.mark.anyio
async def test_CAT_S03_a_viewer_creates_nothing(database: TestDatabase) -> None:
    """`CAT-R06`: the role is refused by the act, and the set does not move."""
    app = app_on(database)
    async with signed_in(app) as (_owner, _owner_token):
        pass
    await identity.add_member(database, login_name="jordan", created_at=NOW, role=Role.VIEWER)

    async with joined(app, login_name="jordan") as (browser, token):
        refused = await create_category(browser, name="Travel", token=token)
        held = await read_categories(browser)

        assert refused.status_code == 403
        assert refused.json()["error"]["code"] == "forbidden"
        assert len(held.json()["categories"]) == 14


@pytest.mark.anyio
async def test_CAT_S05_a_rename_and_a_recolour_change_both_and_the_trail_holds_each_act(
    database: TestDatabase,
) -> None:
    """`CAT-R02`, `CAT-R05`, `CAT-R10`: two acts, two records, one member named in each."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        held = (await read_categories(browser)).json()["categories"]
        groceries = str(of_name(held, name="Groceries")["id"])

        renamed = await rename_category(browser, groceries, name="Food", token=token)
        recoloured = await recolor_category(browser, groceries, color="chart-7", token=token)
        after = (await read_categories(browser)).json()["categories"]

    assert renamed.status_code == 200
    assert renamed.json()["category"]["name"] == "Food"
    assert recoloured.status_code == 200
    assert recoloured.json()["category"]["color"] == "chart-7"
    assert of_name(after, name="Food")["color"] == "chart-7"
    assert [one for one in after if one["name"] == "Groceries"] == []
    assert len(await identity.audit_rows(database, kind="category_renamed")) == 1
    assert len(await identity.audit_rows(database, kind="category_recolored")) == 1


@pytest.mark.anyio
async def test_CAT_R08_a_categorys_own_read_says_what_names_it(database: TestDatabase) -> None:
    """`CAT-R08`: what a delete would move is read before it is asked for.

    The four counts are the four kinds of row that can name a category, and the answer is checked as
    the whole object rather than field by field, so a count that stops being answered fails here.
    **`bills` was added on 2026-12-08** with Reading A of
    `docs/amendments/005-bills-and-a-category-delete.md`; before it the object held three.
    """
    app = app_on(database)
    async with signed_in(app) as (browser, _token):
        held = (await read_categories(browser)).json()["categories"]
        read = await read_category(browser, str(of_name(held, name="Groceries")["id"]))

    assert read.status_code == 200
    assert read.json()["category"]["name"] == "Groceries"
    assert read.json()["usage"] == {
        "transactions": 0,
        "split_parts": 0,
        "rules": 0,
        "bills": 0,
    }


@pytest.mark.anyio
async def test_CAT_S06_and_S08_a_delete_needs_a_target_of_the_same_kind(
    database: TestDatabase,
) -> None:
    """`CAT-R07` to `CAT-R09`: no target is refused, and a target of the other kind names both."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        held = (await read_categories(browser)).json()["categories"]
        groceries = str(of_name(held, name="Groceries")["id"])
        salary = str(of_name(held, name="Salary")["id"])

        with_no_target = await delete_category(browser, groceries, target=None, token=token)
        of_another_kind = await delete_category(browser, groceries, target=salary, token=token)
        still_there = await read_category(browser, groceries)
        held_after = await read_categories(browser)

    assert with_no_target.status_code == 422
    assert with_no_target.json()["error"]["code"] == "no_delete_target_given"
    assert of_another_kind.status_code == 409
    assert of_another_kind.json()["error"]["code"] == "target_of_another_kind"
    assert still_there.status_code == 200
    assert len(held_after.json()["categories"]) == 14


@pytest.mark.anyio
async def test_CAT_S08_a_delete_with_uncategorized_moves_the_rows_and_takes_the_row(
    database: TestDatabase,
) -> None:
    """`CAT-R08`: the row goes, and a category with nothing behind it can go to nowhere."""
    app = app_on(database)
    async with signed_in(app) as (browser, token):
        held = (await read_categories(browser)).json()["categories"]
        dining = str(of_name(held, name="Dining")["id"])

        gone = await delete_category(browser, dining, target="uncategorized", token=token)
        after = (await read_categories(browser)).json()["categories"]

    assert gone.status_code == 204
    assert [one for one in after if one["name"] == "Dining"] == []
    assert len(after) == 13
    records = await identity.audit_rows(database, kind="category_deleted")
    assert len(records) == 1
    assert records[0]["details"]["target_category_id"] is None
    assert records[0]["details"]["uncategorized"] is True


@pytest.mark.anyio
async def test_CAT_S09_three_members_read_the_same_set(database: TestDatabase) -> None:
    """`CAT-R11`: the read takes a viewer and answers every one of them the same thing."""
    app = app_on(database)
    async with signed_in(app) as (owner, _owner_token):
        from_owner = (await read_categories(owner)).json()["categories"]
    await identity.add_member(database, login_name="alex", created_at=NOW, role=Role.MEMBER)
    await identity.add_member(database, login_name="jordan", created_at=NOW, role=Role.VIEWER)

    async with joined(app, login_name="alex") as (member, _member_token):
        from_member = (await read_categories(member)).json()["categories"]
    async with joined(app, login_name="jordan") as (viewer, _viewer_token):
        from_viewer = (await read_categories(viewer)).json()["categories"]

    assert len(from_owner) == 14
    assert names_and_colours(from_member) == names_and_colours(from_owner)
    assert names_and_colours(from_viewer) == names_and_colours(from_owner)
