"""The tag set and its acts over real HTTP — slice 16.4's half of `TAG-R05` to `TAG-R08`.

The contracts are slice 16.2's rules and slice 16.3's tables; what is new here is that a screen can
reach them. The tests drive the real application (`tests/support/api`, which is the entrypoint's own
`build`) over a database the migrations made, so what they assert is a request, its refusals and its
answer rather than a use case's value. Everything behind the routes is real: the store, the rules
and the trail.

Four of these tests could not be written before the routes existed. `TAG-S05`'s three members read
the set through three signed-in browsers, which is the only way to say that what is scoped is the
*request* and not the answer; `TAG-S07`'s Viewer is refused four acts and leaves no row and no
record, which is a fact about four responses; `TAG-S06`'s refusal names the limit a form has to
show; and `TAG-S08`'s count is read from the answer a member confirms from rather than from a rule.
The trail is read from its table, because a record an act failed to write is invisible in an answer.

**The set is the read a delete is confirmed from.** `TAG-R08` asks that read to report how many
transactions carry the tag, and it does: every row of `GET /api/tags` carries its count. That is the
shape the approved `settings-tags.html` draws — a *Transactions* column beside each tag — and it is
why no route of this slice answers one tag on its own. The delete's own act re-reads the count
inside its transaction and records it in the trail, so the number a member was told and the number
the act removed are both written down.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from spendle.shared.domain.viewer import Role
from spendle.tags.domain.tags import TAG_LIMIT, TagColor
from tests.support import accounts as accounts_support
from tests.support import identity
from tests.support import tags as tag_support
from tests.support.api import app_on, joined, signed_in
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.tags import (
    carrying_rows,
    count_of,
    create_tag,
    delete_tag,
    of_name,
    read_tags,
    recolor_tag,
    rename_tag,
    what_is_the_same_for_every_member,
)

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


def made_tag(answer: dict[str, Any]) -> dict[str, Any]:
    """The one tag an act answers with, which is the shape every act of this slice answers with."""
    tag: dict[str, Any] = answer["tag"]
    return tag


def a_set(answer: dict[str, Any]) -> list[dict[str, Any]]:
    """The rows of the set an answer holds, in the order the answer gave them (`TAG-R06`)."""
    held: list[dict[str, Any]] = answer["tags"]
    return held


@pytest.mark.anyio
async def test_TAG_S10_a_household_with_no_tags_reads_no_rows_and_then_reads_its_tag(
    database: TestDatabase,
) -> None:
    """`TAG-S10`, `TAG-R01`, `TAG-R06`: the empty set is no rows rather than an error."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        nothing_yet = await read_tags(browser)
        made = await create_tag(browser, name="Horse", color="chart-3", token=token)
        afterwards = await read_tags(browser)

    assert nothing_yet.status_code == 200
    assert nothing_yet.json() == {"tags": []}
    assert made.status_code == 201
    assert made_tag(made.json())["name"] == "Horse"
    assert [one["name"] for one in a_set(afterwards.json())] == ["Horse"]
    horse = of_name(a_set(afterwards.json()), name="Horse")
    assert horse["color"] == TagColor.CHART_3.value
    assert horse["category_id"] is None
    assert horse["category_name"] is None
    assert horse["transactions"] == 0
    assert horse["created_at"] == NOW.isoformat()
    assert len(await tag_support.tag_rows(database)) == 1


@pytest.mark.anyio
async def test_TAG_S04_a_tag_tied_to_a_category_and_a_global_one_read_back_with_their_scope(
    database: TestDatabase,
) -> None:
    """`TAG-S04`, `TAG-R04`: the scope is the one the tag was made with, and it is drawn by name."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        categories = (await browser.get("/api/categories")).json()["categories"]
        dining = str(of_name(categories, name="Dining")["id"])

        tied = await create_tag(
            browser, name="Takeout", color="chart-6", category_id=dining, token=token
        )
        everywhere = await create_tag(browser, name="Horse", color="chart-3", token=token)
        held = a_set((await read_tags(browser)).json())

        renamed = await rename_tag(
            browser, str(made_tag(tied.json())["id"]), name="Takeaway", token=token
        )
        recoloured = await recolor_tag(
            browser, str(made_tag(renamed.json())["id"]), color="chart-5", token=token
        )
        after = a_set((await read_tags(browser)).json())

    assert made_tag(tied.json())["category_id"] == dining
    assert made_tag(tied.json())["category_name"] == "Dining"
    assert made_tag(everywhere.json())["category_id"] is None
    assert made_tag(everywhere.json())["category_name"] is None
    assert what_is_the_same_for_every_member(held) == [
        ("Horse", TagColor.CHART_3.value, None),
        ("Takeout", TagColor.CHART_6.value, "Dining"),
    ]
    # `TAG-R04`: the scope is settled at creation, so a rename and a recolour leave it alone.
    assert made_tag(recoloured.json())["category_name"] == "Dining"
    assert made_tag(recoloured.json())["name"] == "Takeaway"
    assert made_tag(recoloured.json())["color"] == TagColor.CHART_5.value
    assert what_is_the_same_for_every_member(after) == [
        ("Horse", TagColor.CHART_3.value, None),
        ("Takeaway", TagColor.CHART_5.value, "Dining"),
    ]


@pytest.mark.anyio
async def test_TAG_S05_three_members_read_one_set_of_names_colours_and_scopes(
    database: TestDatabase,
) -> None:
    """`TAG-S05`, `TAG-R06`: a tag belongs to the household, so the request is all that differs."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (owner, _token):
        household_id = await tag_support.household_of(database)
        await tag_support.add_tag(database, household_id=household_id, name="Horse")
        for login_name, role in (("alex", Role.MEMBER), ("jordan", Role.VIEWER)):
            await identity.add_member(database, login_name=login_name, created_at=NOW, role=role)
        by_owner = a_set((await read_tags(owner)).json())
    async with joined(app, login_name="alex") as (member, _token):
        by_member = a_set((await read_tags(member)).json())
    async with joined(app, login_name="jordan") as (viewer, _token):
        by_viewer = a_set((await read_tags(viewer)).json())

    same_as_the_owners = what_is_the_same_for_every_member(by_owner)
    assert same_as_the_owners == [("Horse", TagColor.CHART_3.value, None)]
    assert what_is_the_same_for_every_member(by_member) == same_as_the_owners
    assert what_is_the_same_for_every_member(by_viewer) == same_as_the_owners


@pytest.mark.anyio
async def test_TAG_S06_the_two_hundred_and_first_tag_is_refused_naming_the_limit(
    database: TestDatabase,
) -> None:
    """`TAG-S06`, `TAG-R05`: the limit is refused by the act, and no row is stored."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        household_id = await tag_support.household_of(database)
        await tag_support.add_tags(database, household_id=household_id, count=TAG_LIMIT)
        refused = await create_tag(browser, name="One_too_many", token=token)
        held = a_set((await read_tags(browser)).json())

    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "tag_limit_reached"
    assert str(TAG_LIMIT) in refused.json()["error"]["message"]
    assert len(held) == TAG_LIMIT
    assert await count_of(database, "tags") == TAG_LIMIT


@pytest.mark.anyio
async def test_TAG_S07_a_viewer_reads_the_set_and_is_refused_all_four_acts(
    database: TestDatabase,
) -> None:
    """`TAG-S07`, `TAG-R07`: the role is refused by each act, and nothing is stored or recorded."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (_owner, _owner_token):
        household_id = await tag_support.household_of(database)
        horse = await tag_support.add_tag(database, household_id=household_id, name="Horse")
    await identity.add_member(database, login_name="jordan", created_at=NOW, role=Role.VIEWER)

    async with joined(app, login_name="jordan") as (browser, token):
        read = await read_tags(browser)
        created = await create_tag(browser, name="Streaming", token=token)
        renamed = await rename_tag(browser, horse, name="Pony", token=token)
        recoloured = await recolor_tag(browser, horse, color="chart-7", token=token)
        deleted = await delete_tag(browser, horse, token=token)
        after = a_set((await read_tags(browser)).json())

    assert read.status_code == 200
    assert [one["name"] for one in a_set(read.json())] == ["Horse"]
    for refused in (created, renamed, recoloured, deleted):
        assert refused.status_code == 403
        assert refused.json()["error"]["code"] == "forbidden"
    assert [one["name"] for one in after] == ["Horse"]
    still_there = await tag_support.tag_row(database, horse)
    assert still_there is not None
    assert still_there["name"] == "Horse"
    everything = await identity.audit_rows(database)
    assert [row for row in everything if row["kind"].startswith("tag")] == []


@pytest.mark.anyio
async def test_TAG_S07_a_members_four_acts_land_and_the_trail_names_the_member(
    database: TestDatabase,
) -> None:
    """`TAG-S07`, `TAG-R07`, `IDN-R51`: four acts, four records, one member named in each."""
    clock = FixedClock(NOW)
    app = app_on(database, clock=clock)
    async with signed_in(app) as (_owner, _owner_token):
        pass
    alex = await identity.add_member(database, login_name="alex", created_at=NOW, role=Role.MEMBER)

    async with joined(app, login_name="alex") as (browser, token):
        made = await create_tag(browser, name="Horse", color="chart-3", token=token)
        horse = str(made_tag(made.json())["id"])
        # The clock moves between the acts so that they are four instants rather than four records
        # of one. The trail is ordered by the instant and then by the id (`IDN-R51`), so four acts
        # at one instant have one order but not necessarily the order they happened in.
        clock.advance(timedelta(seconds=1))
        renamed = await rename_tag(browser, horse, name="Pony", token=token)
        clock.advance(timedelta(seconds=1))
        recoloured = await recolor_tag(browser, horse, color="chart-7", token=token)
        clock.advance(timedelta(seconds=1))
        deleted = await delete_tag(browser, horse, token=token)

    assert [made.status_code, renamed.status_code, recoloured.status_code] == [201, 200, 200]
    assert deleted.status_code == 204
    assert made_tag(renamed.json())["name"] == "Pony"
    assert made_tag(recoloured.json())["color"] == TagColor.CHART_7.value
    assert await tag_support.tag_row(database, horse) is None

    records = [row for row in await identity.audit_rows(database) if row["kind"].startswith("tag")]
    assert [row["kind"] for row in records] == [
        "tag_created",
        "tag_renamed",
        "tag_recolored",
        "tag_deleted",
    ]
    assert {str(row["acting_member_id"]) for row in records} == {alex}
    assert records[0]["details"]["name"] == "Horse"
    assert records[1]["details"] == {"tag_id": horse, "from": "Horse", "to": "Pony"}
    assert records[2]["details"] == {"tag_id": horse, "from": "chart-3", "to": "chart-7"}


@pytest.mark.anyio
async def test_TAG_S08_the_count_comes_first_and_the_delete_keeps_every_other_tag(
    database: TestDatabase,
) -> None:
    """`TAG-S08`, `TAG-R08`: three transactions carry the tag, and each keeps what else it had."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        household_id = await tag_support.household_of(database)
        founder = str((await identity.member_row(database, "sam"))["id"])
        account_id = await accounts_support.add_account(
            database, household_id=household_id, owner_member_id=founder
        )
        horse = await tag_support.add_tag(database, household_id=household_id, name="Horse")
        streaming = await tag_support.add_tag(database, household_id=household_id, name="Streaming")
        carried = [
            await accounts_support.add_transaction(
                database, account_id=account_id, amount_minor=-1000 * number
            )
            for number in (1, 2, 3)
        ]
        await tag_support.carried_by(database, tag_id=horse, transaction_ids=carried)
        await tag_support.carry(database, transaction_id=carried[0], tag_id=streaming)

        before = a_set((await read_tags(browser)).json())
        deleted = await delete_tag(browser, horse, token=token)
        after = a_set((await read_tags(browser)).json())

    assert of_name(before, name="Horse")["transactions"] == 3
    assert of_name(before, name="Streaming")["transactions"] == 1
    assert deleted.status_code == 204
    assert [one["name"] for one in after] == ["Streaming"]
    assert await tag_support.tag_row(database, horse) is None
    left = await carrying_rows(database)
    assert [(str(row["transaction_id"]), str(row["tag_id"])) for row in left] == [
        (carried[0], streaming)
    ]
    records = await identity.audit_rows(database, kind="tag_deleted")
    assert len(records) == 1
    assert records[0]["details"]["name"] == "Horse"
    assert records[0]["details"]["transactions"] == 3
    assert str(records[0]["acting_member_id"]) == founder


@pytest.mark.anyio
async def test_TAG_S09_a_delete_of_an_id_no_tag_holds_is_refused_and_nothing_changes(
    database: TestDatabase,
) -> None:
    """`TAG-S09`, `TAG-R08`: absence is refused by the act, and the set does not move."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        household_id = await tag_support.household_of(database)
        await tag_support.add_tag(database, household_id=household_id, name="Horse")
        refused = await delete_tag(browser, str(uuid.uuid4()), token=token)
        held = a_set((await read_tags(browser)).json())

    assert refused.status_code == 404
    assert refused.json()["error"]["code"] == "unknown_tag"
    assert [one["name"] for one in held] == ["Horse"]
    assert await count_of(database, "tags") == 1
    assert await identity.audit_rows(database, kind="tag_deleted") == []


@pytest.mark.anyio
async def test_TAG_R02_a_taken_name_and_a_name_outside_the_alphabet_are_refused(
    database: TestDatabase,
) -> None:
    """`TAG-R02`: the three refusals are codes a form can mark, and none of them stores a row.

    A space is a character of a name, so a name holding one is created rather than refused; two in
    a row are a third refusal of their own, and a tab is a character outside the five kinds.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        assert (await create_tag(browser, name="horse", token=token)).status_code == 201
        taken = await create_tag(browser, name="Horse", token=token)
        padded = await create_tag(browser, name="  horse  ", token=token)
        doubled = await create_tag(browser, name="horse  2", token=token)
        shouted = await create_tag(browser, name="horse!", token=token)
        tabbed = await create_tag(browser, name="horse\t2", token=token)
        too_long = await create_tag(browser, name="h" * 31, token=token)
        nothing_at_all = await create_tag(browser, name="", token=token)
        hyphen = await create_tag(browser, name="horse-2", token=token)
        underscore = await create_tag(browser, name="horse_2", token=token)
        spaced = await create_tag(browser, name="horse 2", token=token)
        held = a_set((await read_tags(browser)).json())

    assert taken.status_code == 409
    assert taken.json()["error"]["code"] == "duplicate_tag_name"
    # The space around a name is removed before the comparison, so this is `horse` again.
    assert padded.status_code == 409
    assert padded.json()["error"]["code"] == "duplicate_tag_name"
    assert doubled.status_code == 422
    assert doubled.json()["error"]["code"] == "invalid_tag_name_spacing"
    assert shouted.status_code == 422
    assert shouted.json()["error"]["code"] == "invalid_tag_name_characters"
    assert tabbed.json()["error"]["code"] == "invalid_tag_name_characters"
    assert too_long.status_code == 422
    assert too_long.json()["error"]["code"] == "invalid_tag_name"
    assert nothing_at_all.json()["error"]["code"] == "invalid_tag_name"
    assert hyphen.status_code == 201
    assert underscore.status_code == 201
    assert spaced.status_code == 201
    assert [one["name"] for one in held] == ["horse", "horse 2", "horse-2", "horse_2"]


@pytest.mark.anyio
async def test_TAG_R03_a_colour_outside_the_palette_is_refused(database: TestDatabase) -> None:
    """`TAG-R03`: the eight chart slots are the whole of what a tag may be drawn in."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        ninth = await create_tag(browser, name="Horse", color="chart-9", token=token)
        hex_value = await create_tag(browser, name="Horse", color="#f472b6", token=token)
        held = a_set((await read_tags(browser)).json())

    assert ninth.status_code == 422
    assert ninth.json()["error"]["code"] == "unknown_tag_color"
    assert hex_value.json()["error"]["code"] == "unknown_tag_color"
    assert held == []


@pytest.mark.anyio
async def test_TAG_R04_a_scope_that_names_no_category_of_the_household_is_refused(
    database: TestDatabase,
) -> None:
    """`TAG-R04`: a tag is tied to a category of its own household, and to nothing else.

    The refusal is the act's own rather than the table's: the key would refuse the row as well, but
    a member would meet a failed statement instead of a sentence (`SPD-R27`).
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        nowhere = await create_tag(
            browser, name="Horse", category_id=str(uuid.uuid4()), token=token
        )
        held = a_set((await read_tags(browser)).json())

    assert nowhere.status_code == 422
    assert nowhere.json()["error"]["code"] == "unknown_tag_category"
    assert nowhere.json()["error"]["field"] == "category_id"
    assert held == []
