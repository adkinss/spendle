"""The tags on a transaction, over real HTTP — slice 16.5's half of `TAG-R09` to `TAG-R17`.

The routes are the accounts area's, because the row is: `/api/transactions/{id}/tags` is the
editor's own Tags row, and the read of one transaction carries its tags (`ACC-R67`, `TAG-R17`). The
rules behind them are the tags area's, reached through slice 16.5's port
(`spendle.accounts.application.ports.TransactionTags`), so what these tests drive is a request, its
refusals and its answer — the store, the rules and the trail are all real.

Four of these tests could not be written before the routes existed. `TAG-S16`'s Viewer reads a row's
tags and is refused both acts, which is a fact about three responses; `TAG-S17`'s sync runs twice
against the fake bank of `003` section 4, so "no sync adds or removes a tag" is a fact about a row
rather than about a rule; `TAG-S19`'s confirmation is an answer that changed nothing, which is read
from the database afterwards; and `TAG-S18`'s and `S20`'s removals are read from the trail, because
a record an act failed to write is invisible in an answer.

**What `TAG-R17` is read as.** "A transaction's tags SHALL be readable wherever the transaction
itself is readable" is read here as the *row's own* answers: the read of one row, and the acts that
answer one row. The list of `ACC-R35` and the other reads of many rows carry no tags, because no
scenario reads a list for them and the approved mocks draw a tag on the editor and the split screen
alone (`docs/mocks/phase-16-tags`, whose `transactions-review.html` says "Nothing else on the page
changes"). The reading is written down in `PLAN.md` with this slice's note, so it can be widened
deliberately rather than by accident.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest

from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_support
from tests.support import identity, sync
from tests.support import tags as tag_support
from tests.support.api import app_on, joined, signed_in
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank
from tests.support.tags import (
    add_tag_to_transaction,
    carry_in_order,
    carrying_rows,
    count_of,
    create_tag,
    of_name,
    read_transaction_tags,
    remove_tag_from_transaction,
    tags_carried_by,
)

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
POSTED = date(2026, 11, 20)
#: The bank of `003` section 4: one connection, one reported account, one reported transaction.
NAME = "Northfield Bank"
CHECKING = ("1291-8823", "Everyday Checking", "USD")
REPORTED_AT = datetime(2026, 11, 30, 14, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


def names(held: list[dict[str, Any]]) -> list[str]:
    """The names of a set of tags an answer holds, in the answer's own order (`TAG-R13`)."""
    return [str(one["name"]) for one in held]


def carried(answer: dict[str, Any]) -> list[str]:
    """`TAG-R09`: the tags an answer says one transaction carries, in the order it gave them."""
    held: list[dict[str, Any]] = answer["tags"]
    return names(held)


def addable(answer: dict[str, Any]) -> list[str]:
    """`TAG-R13`: the tags an answer offers, in the order it gave them."""
    held: list[dict[str, Any]] = answer["addable"]
    return names(held)


def coming_off(answer: dict[str, Any]) -> list[str]:
    """`TAG-R15`: the tags an answer says a category change would take off."""
    held: list[dict[str, Any]] = answer["coming_off"]
    return names(held)


async def the_categories(browser: httpx.AsyncClient) -> dict[str, str]:
    """The household's categories by name, which is how a test says which one it means."""
    listed = (await browser.get("/api/categories")).json()["categories"]
    return {str(one["name"]): str(one["id"]) for one in listed}


async def an_account_of(database: TestDatabase) -> str:
    """One account of the household, owned by the member every test signs in as (`ACC-R01`)."""
    household_id = await tag_support.household_of(database)
    founder = str((await identity.member_row(database, "sam"))["id"])
    return await accounts_support.add_account(
        database, household_id=household_id, owner_member_id=founder
    )


async def a_row(
    database: TestDatabase,
    *,
    account_id: str,
    category_id: str | None = None,
    amount_minor: int = -4120,
) -> str:
    """One transaction of the household, written straight to the schema (`ACC-R18`)."""
    return await accounts_support.add_transaction(
        database,
        account_id=account_id,
        amount_minor=amount_minor,
        posted_date=POSTED,
        category_id=category_id,
    )


async def a_tag(
    database: TestDatabase, *, household_id: str, name: str, category_id: str | None = None
) -> str:
    """One tag of the household, written straight to the schema (`TAG-R01`)."""
    return await tag_support.add_tag(
        database, household_id=household_id, name=name, category_id=category_id
    )


async def a_dining_row_carrying_horse_and_takeout(
    browser: httpx.AsyncClient, database: TestDatabase
) -> tuple[str, str, str]:
    """`TAG-S18`'s starting state: a row counted in Dining, carrying Horse and Takeout.

    The row is arranged rather than driven, because the scenario is about what a *category change*
    does to tags that are already there; every test that uses this then makes its act over HTTP.
    """
    household_id = await tag_support.household_of(database)
    account_id = await an_account_of(database)
    categories = await the_categories(browser)
    row = await a_row(database, account_id=account_id, category_id=categories["Dining"])
    horse = await a_tag(database, household_id=household_id, name="Horse")
    takeout = await a_tag(
        database, household_id=household_id, name="Takeout", category_id=categories["Dining"]
    )
    await carry_in_order(database, transaction_id=row, tag_ids=[horse, takeout])
    return row, horse, takeout


@pytest.mark.anyio
async def test_TAG_S11_two_tags_are_added_in_the_order_they_were_added(
    database: TestDatabase,
) -> None:
    """`TAG-S11`, `TAG-R09`, `TAG-R12`: both land, in order, and a second add leaves one of each.

    The clock moves between the two adds, because the order the pills are drawn in is `added_at`'s:
    two acts at one instant have an order the id's random tail decides, and that is not the order a
    member made them in.
    """
    clock = FixedClock(NOW)
    app = app_on(database, clock=clock)
    async with signed_in(app) as (browser, token):
        household_id = await tag_support.household_of(database)
        row = await a_row(database, account_id=await an_account_of(database))
        horse = await a_tag(database, household_id=household_id, name="Horse")
        streaming = await a_tag(database, household_id=household_id, name="Streaming")

        before = await accounts_support.read_transaction(browser, row)
        first = await add_tag_to_transaction(browser, row, tag_id=horse, token=token)
        clock.advance(timedelta(seconds=1))
        second = await add_tag_to_transaction(browser, row, tag_id=streaming, token=token)
        clock.advance(timedelta(seconds=1))
        again = await add_tag_to_transaction(browser, row, tag_id=horse, token=token)
        after = await accounts_support.read_transaction(browser, row)

    assert before.status_code == 200
    assert carried(before.json()) == []
    assert first.status_code == 201
    assert carried(first.json()) == ["Horse"]
    assert second.status_code == 201
    assert carried(second.json()) == ["Horse", "Streaming"]
    # `TAG-R12`: a tag it already carries is not stored twice, and the answer is the row as it is.
    assert again.status_code == 201
    assert carried(again.json()) == ["Horse", "Streaming"]
    assert carried(after.json()) == ["Horse", "Streaming"]
    assert await tags_carried_by(database, row) == ["Horse", "Streaming"]
    assert len(await carrying_rows(database)) == 2


@pytest.mark.anyio
async def test_TAG_S12_the_twenty_first_tag_is_refused_naming_the_limit(
    database: TestDatabase,
) -> None:
    """`TAG-S12`, `TAG-R09`: the limit is refused by the act, and the twenty it had stay."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        household_id = await tag_support.household_of(database)
        row = await a_row(database, account_id=await an_account_of(database))
        twenty = await tag_support.add_tags(database, household_id=household_id, count=20)
        await carry_in_order(database, transaction_id=row, tag_ids=twenty)
        one_too_many = await a_tag(database, household_id=household_id, name="One_too_many")

        refused = await add_tag_to_transaction(browser, row, tag_id=one_too_many, token=token)
        held = await read_transaction_tags(browser, row)

    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "too_many_tags_on_a_transaction"
    assert "20" in refused.json()["error"]["message"]
    assert len(carried(held.json())) == 20
    assert await tags_carried_by(database, row) == [f"Tag_{number}" for number in range(20)]
    assert await identity.audit_rows(database, kind="transaction_tag_added") == []


@pytest.mark.anyio
async def test_TAG_S13_the_rows_own_category_and_a_global_tag_are_added_and_anothers_is_refused(
    database: TestDatabase,
) -> None:
    """`TAG-S13`, `TAG-R11`, `TAG-R15`: scope decides, and a refusal changes nothing at all.

    The clock moves between the two adds, because `TAG-R09`'s pills are drawn in the order the tags
    were added and two acts at one instant have an order the names decide rather than the order a
    member made them in.
    """
    clock = FixedClock(NOW)
    app = app_on(database, clock=clock)
    async with signed_in(app) as (browser, token):
        household_id = await tag_support.household_of(database)
        categories = await the_categories(browser)
        row = await a_row(
            database,
            account_id=await an_account_of(database),
            category_id=categories["Dining"],
        )
        horse = await a_tag(database, household_id=household_id, name="Horse")
        takeout = await a_tag(
            database, household_id=household_id, name="Takeout", category_id=categories["Dining"]
        )
        weekly = await a_tag(
            database,
            household_id=household_id,
            name="Weekly",
            category_id=categories["Groceries"],
        )

        tied = await add_tag_to_transaction(browser, row, tag_id=takeout, token=token)
        clock.advance(timedelta(seconds=1))
        everywhere = await add_tag_to_transaction(browser, row, tag_id=horse, token=token)
        refused = await add_tag_to_transaction(browser, row, tag_id=weekly, token=token)
        held = await read_transaction_tags(browser, row)

    assert tied.status_code == 201
    assert everywhere.status_code == 201
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "tag_not_in_scope"
    assert refused.json()["error"]["field"] == "tag_id"
    assert carried(held.json()) == ["Takeout", "Horse"]
    assert await tags_carried_by(database, row) == ["Takeout", "Horse"]
    assert len(await carrying_rows(database)) == 2


@pytest.mark.anyio
async def test_TAG_S14_the_picker_offers_the_globals_and_the_rows_categorys_tags(
    database: TestDatabase,
) -> None:
    """`TAG-S14`, `TAG-R13`: what is in scope and not carried, by name, and nothing else."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, _token):
        household_id = await tag_support.household_of(database)
        categories = await the_categories(browser)
        row = await a_row(
            database,
            account_id=await an_account_of(database),
            category_id=categories["Dining"],
        )
        horse = await a_tag(database, household_id=household_id, name="Horse")
        await a_tag(database, household_id=household_id, name="Streaming")
        await a_tag(
            database, household_id=household_id, name="Takeout", category_id=categories["Dining"]
        )
        await a_tag(
            database,
            household_id=household_id,
            name="Weekly",
            category_id=categories["Groceries"],
        )
        await carry_in_order(database, transaction_id=row, tag_ids=[horse])

        held = await read_transaction_tags(browser, row)

    assert held.status_code == 200
    assert carried(held.json()) == ["Horse"]
    # The order is `TAG-R13`'s own: by name, so two reads of the picker agree.
    assert addable(held.json()) == ["Streaming", "Takeout"]
    assert coming_off(held.json()) == []


@pytest.mark.anyio
async def test_TAG_S15_a_row_with_no_category_may_be_given_only_the_global_tags(
    database: TestDatabase,
) -> None:
    """`TAG-S15`, `TAG-R13`: a row counted nowhere holds no category's tags in scope."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, _token):
        household_id = await tag_support.household_of(database)
        categories = await the_categories(browser)
        row = await a_row(database, account_id=await an_account_of(database))
        await a_tag(database, household_id=household_id, name="Horse")
        await a_tag(
            database, household_id=household_id, name="Takeout", category_id=categories["Dining"]
        )

        held = await read_transaction_tags(browser, row)

    assert addable(held.json()) == ["Horse"]


@pytest.mark.anyio
async def test_TAG_R13_a_request_that_names_no_category_is_answered_about_no_category(
    database: TestDatabase,
) -> None:
    """`TAG-R13`, `TAG-R15`, `TAG-S15`: the editor's *No category*, which is `ACC-R36`'s own word.

    The form of the editor holds a category the row does not have yet, and *No category* is one of
    the things it can hold. `none` is the word the list's own filter already uses for the rows that
    carry no category at all (`ACC-R36`), so a read that names it is answered about the row the act
    would leave: the picker is the global tags, and every tag tied to a category is coming off. The
    row itself is untouched — asking writes nothing (`TAG-S19`).
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, _token):
        household_id = await tag_support.household_of(database)
        categories = await the_categories(browser)
        row = await a_row(
            database,
            account_id=await an_account_of(database),
            category_id=categories["Dining"],
        )
        horse = await a_tag(database, household_id=household_id, name="Horse")
        await a_tag(database, household_id=household_id, name="Streaming")
        takeout = await a_tag(
            database, household_id=household_id, name="Takeout", category_id=categories["Dining"]
        )
        await carry_in_order(database, transaction_id=row, tag_ids=[horse, takeout])

        held = await read_transaction_tags(browser, row, category_id="none")
        after = await read_transaction_tags(browser, row)

    assert held.status_code == 200
    assert carried(held.json()) == ["Horse", "Takeout"]
    assert addable(held.json()) == ["Streaming"]
    assert coming_off(held.json()) == ["Takeout"]
    # Nothing has changed: the row still carries the tag its own category ties, and a read of the
    # row as it stands says nothing would come off it.
    assert carried(after.json()) == ["Horse", "Takeout"]
    assert coming_off(after.json()) == []


@pytest.mark.anyio
async def test_TAG_S16_a_viewer_reads_the_tags_and_is_refused_both_acts(
    database: TestDatabase,
) -> None:
    """`TAG-S16`, `TAG-R10`, `TAG-R11`: the role is refused by each act, and nothing is stored."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, _owner_token):
        household_id = await tag_support.household_of(database)
        row = await a_row(database, account_id=await an_account_of(database))
        horse = await a_tag(database, household_id=household_id, name="Horse")
        streaming = await a_tag(database, household_id=household_id, name="Streaming")
        await carry_in_order(database, transaction_id=row, tag_ids=[horse])
    await identity.add_member(database, login_name="jordan", created_at=NOW, role=Role.VIEWER)

    async with joined(app, login_name="jordan") as (browser, token):
        read = await accounts_support.read_transaction(browser, row)
        held = await read_transaction_tags(browser, row)
        added = await add_tag_to_transaction(browser, row, tag_id=streaming, token=token)
        removed = await remove_tag_from_transaction(browser, row, horse, token=token)

    assert read.status_code == 200
    assert carried(read.json()) == ["Horse"]
    assert held.status_code == 200
    assert carried(held.json()) == ["Horse"]
    for refused in (added, removed):
        assert refused.status_code == 403
        assert refused.json()["error"]["code"] == "forbidden"
    assert await tags_carried_by(database, row) == ["Horse"]
    assert len(await carrying_rows(database)) == 1
    assert await identity.audit_rows(database, kind="transaction_tag_added") == []
    assert await identity.audit_rows(database, kind="transaction_tag_removed") == []


@pytest.mark.anyio
async def test_TAG_S17_a_member_tags_a_synced_row_and_an_imported_one_and_a_sync_keeps_them(
    database: TestDatabase,
) -> None:
    """`TAG-S17`, `TAG-R10`, `TAG-R17`: both origins take a tag, and no sync takes one off.

    The sync is the real one, against the fake bank of `003` section 4, run twice over the same
    reported transaction: the second run finds the row it already has and writes its source facts
    again, and what this asserts is that it left the tag alone (`SPD-R18`).
    """
    clock = FixedClock(NOW)
    app = app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")
    async with signed_in(app) as (browser, token):
        made = await create_tag(browser, name="Horse", token=token)
        horse = str(made.json()["tag"]["id"])
        with FakeBank() as bank:
            bank.account_set = sync.an_account_set_of(
                sync.a_reported_account(
                    *CHECKING,
                    transactions=(
                        sync.a_reported_transaction(
                            "1291-8823-1",
                            posted=sync.epoch_of(REPORTED_AT),
                            amount="-4.50",
                            description="COFFEE BAR",
                        ),
                    ),
                )
            )
            connection_id = await sync.a_claimed_connection(
                browser, token=token, bank=bank, name=NAME
            )
            answered = await sync.validate_connection(browser, connection_id, token=token)
            assert answered.status_code == 200, answered.text
            listed = await sync.read_reported_accounts(browser, connection_id, token=token)
            reported = sync.reported_account_id_for(listed, CHECKING[0])
            mapped = await sync.map_reported_account(
                browser, connection_id, reported, token=token, name="Everyday Checking"
            )
            assert mapped.status_code == 200, mapped.text
            account_id = str(mapped.json()["reported_account"]["spendle_account_id"])

            first = await sync.sync_connection(browser, connection_id, token=token)
            assert first.status_code == 200, first.text
            synced = await accounts_support.transaction_rows(database, account_id=account_id)
            assert len(synced) == 1
            synced_row = str(synced[0]["id"])

            imported = await accounts_support.import_csv(
                browser,
                token=token,
                account_id=account_id,
                content=accounts_support.a_csv("2026-11-21,FARMERS MARKET,-32.10"),
            )
            assert imported.status_code == 201, imported.text
            every_row = await accounts_support.transaction_rows(database, account_id=account_id)
            imported_row = str(next(row for row in every_row if str(row["id"]) != synced_row)["id"])

            on_the_synced_row = await add_tag_to_transaction(
                browser, synced_row, tag_id=horse, token=token
            )
            on_the_imported_row = await add_tag_to_transaction(
                browser, imported_row, tag_id=horse, token=token
            )
            again = await sync.sync_an_hour_later(browser, connection_id, clock=clock, token=token)

        assert again.status_code == 200, again.text
        read_back = await accounts_support.read_transaction(browser, synced_row)
        imported_back = await accounts_support.read_transaction(browser, imported_row)

    assert on_the_synced_row.status_code == 201
    assert on_the_imported_row.status_code == 201
    assert carried(read_back.json()) == ["Horse"]
    assert carried(imported_back.json()) == ["Horse"]
    assert await tags_carried_by(database, synced_row) == ["Horse"]
    assert await tags_carried_by(database, imported_row) == ["Horse"]
    assert len(await carrying_rows(database)) == 2


@pytest.mark.anyio
async def test_TAG_S18_a_category_change_takes_off_the_tag_that_category_does_not_tie(
    database: TestDatabase,
) -> None:
    """`TAG-S18`, `TAG-R15`: the tags in scope for the category it is left with, and the record."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        row, _horse, takeout = await a_dining_row_carrying_horse_and_takeout(browser, database)
        categories = await the_categories(browser)
        founder = str((await identity.member_row(database, "sam"))["id"])

        changed = await accounts_support.edit_transaction(
            browser, row, token=token, category_id=categories["Groceries"]
        )
        read_back = await accounts_support.read_transaction(browser, row)

    assert changed.status_code == 200
    assert changed.json()["transaction"]["category_id"] == categories["Groceries"]
    assert carried(read_back.json()) == ["Horse"]
    assert await tags_carried_by(database, row) == ["Horse"]
    assert len(await carrying_rows(database)) == 1
    records = await identity.audit_rows(database, kind="transaction_category_tags_removed")
    assert len(records) == 1
    assert str(records[0]["acting_member_id"]) == founder
    assert records[0]["details"]["transaction_id"] == row
    assert records[0]["details"]["category_id"] == categories["Groceries"]
    assert records[0]["details"]["removed"] == [{"tag_id": takeout, "name": "Takeout"}]


@pytest.mark.anyio
async def test_TAG_S19_the_read_before_a_category_change_names_the_tags_it_would_take_off(
    database: TestDatabase,
) -> None:
    """`TAG-S19`, `TAG-R15`: the confirmation read names them, and nothing has changed yet."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, _token):
        row, _horse, _takeout = await a_dining_row_carrying_horse_and_takeout(browser, database)
        categories = await the_categories(browser)

        asked = await read_transaction_tags(browser, row, category_id=categories["Groceries"])
        as_it_stands = await read_transaction_tags(browser, row)
        after = await accounts_support.read_transaction(browser, row)

    assert asked.status_code == 200
    assert coming_off(asked.json()) == ["Takeout"]
    # The pills still show what the row carries: the act has not been made.
    assert carried(asked.json()) == ["Horse", "Takeout"]
    # `TAG-R13` again: the picker is asked for the category the form holds, so no Dining tag is
    # offered and the global tag the row carries is not either.
    assert addable(asked.json()) == []
    assert coming_off(as_it_stands.json()) == []
    assert after.json()["transaction"]["category_id"] == categories["Dining"]
    assert await tags_carried_by(database, row) == ["Horse", "Takeout"]
    assert await identity.audit_rows(database, kind="transaction_category_tags_removed") == []


@pytest.mark.anyio
async def test_TAG_S20_a_split_takes_off_the_category_tags_and_keeps_the_global_ones(
    database: TestDatabase,
) -> None:
    """`TAG-S20`, `TAG-R16`: a split clears the category, so its tags come off with it."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        row, _horse, takeout = await a_dining_row_carrying_horse_and_takeout(browser, database)
        categories = await the_categories(browser)

        split = await accounts_support.set_splits(
            browser,
            row,
            token=token,
            parts=[
                accounts_support.a_split(category_id=categories["Groceries"], amount="-24.00"),
                accounts_support.a_split(category_id=categories["Housing"], amount="-17.20"),
            ],
        )
        read_back = await accounts_support.read_transaction(browser, row)

    assert split.status_code == 201
    assert split.json()["transaction"]["category_id"] is None
    assert carried(read_back.json()) == ["Horse"]
    assert await tags_carried_by(database, row) == ["Horse"]
    records = await identity.audit_rows(database, kind="transaction_category_tags_removed")
    assert len(records) == 1
    assert records[0]["details"]["category_id"] is None
    assert records[0]["details"]["removed"] == [{"tag_id": takeout, "name": "Takeout"}]


@pytest.mark.anyio
async def test_TAG_R11_a_tag_a_row_carries_is_removable_at_any_time(database: TestDatabase) -> None:
    """`TAG-R10`, `TAG-R11`: one tag comes off and the rest stay, and the act is recorded."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        household_id = await tag_support.household_of(database)
        row = await a_row(database, account_id=await an_account_of(database))
        horse = await a_tag(database, household_id=household_id, name="Horse")
        streaming = await a_tag(database, household_id=household_id, name="Streaming")
        await carry_in_order(database, transaction_id=row, tag_ids=[horse, streaming])
        founder = str((await identity.member_row(database, "sam"))["id"])

        taken_off = await remove_tag_from_transaction(browser, row, horse, token=token)
        read_back = await accounts_support.read_transaction(browser, row)

    assert taken_off.status_code == 204
    assert carried(read_back.json()) == ["Streaming"]
    assert await tags_carried_by(database, row) == ["Streaming"]
    records = await identity.audit_rows(database, kind="transaction_tag_removed")
    assert len(records) == 1
    assert str(records[0]["acting_member_id"]) == founder
    assert records[0]["details"]["transaction_id"] == row
    assert records[0]["details"]["tag_id"] == horse
    assert records[0]["details"]["name"] == "Horse"


@pytest.mark.anyio
async def test_TAG_R10_both_acts_are_recorded_with_the_member(database: TestDatabase) -> None:
    """`TAG-R10`, `IDN-R51`: the add and the removal are each in the trail, with the member."""
    clock = FixedClock(NOW)
    app = app_on(database, clock=clock)
    async with signed_in(app) as (browser, token):
        household_id = await tag_support.household_of(database)
        row = await a_row(database, account_id=await an_account_of(database))
        horse = await a_tag(database, household_id=household_id, name="Horse")
        founder = str((await identity.member_row(database, "sam"))["id"])

        await add_tag_to_transaction(browser, row, tag_id=horse, token=token)
        clock.advance(timedelta(seconds=1))
        await remove_tag_from_transaction(browser, row, horse, token=token)

    added = await identity.audit_rows(database, kind="transaction_tag_added")
    removed = await identity.audit_rows(database, kind="transaction_tag_removed")
    assert len(added) == 1
    assert len(removed) == 1
    assert added[0]["details"]["tag_id"] == horse
    assert added[0]["details"]["name"] == "Horse"
    assert {str(one["acting_member_id"]) for one in [*added, *removed]} == {founder}
    # The two acts are two instants, so the trail's own order for them is the order they happened
    # in. The sign-in that made the session is at the same instant as the first act, so the whole
    # trail's order is the ids' rather than the acts'; what this asserts is the two acts' own.
    kinds = [one["kind"] for one in await identity.audit_rows(database)]
    assert [one for one in kinds if one.startswith("transaction_tag")] == [
        "transaction_tag_added",
        "transaction_tag_removed",
    ]


@pytest.mark.anyio
async def test_TAG_R11_a_tag_the_household_does_not_hold_is_refused_by_both_acts(
    database: TestDatabase,
) -> None:
    """`TAG-R11`, `TAG-R17`: an id no tag of the household holds names nothing to put on a row."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        row = await a_row(database, account_id=await an_account_of(database))
        nowhere = str(uuid.uuid4())

        added = await add_tag_to_transaction(browser, row, tag_id=nowhere, token=token)
        removed = await remove_tag_from_transaction(browser, row, nowhere, token=token)

    assert added.status_code == 404
    assert added.json()["error"]["code"] == "unknown_tag"
    assert removed.status_code == 404
    assert removed.json()["error"]["code"] == "unknown_tag"
    assert await count_of(database, "transaction_tags") == 0
    assert await identity.audit_rows(database, kind="transaction_tag_added") == []
    assert await identity.audit_rows(database, kind="transaction_tag_removed") == []


@pytest.mark.anyio
async def test_TAG_R11_a_removal_of_a_tag_the_row_does_not_carry_changes_nothing(
    database: TestDatabase,
) -> None:
    """`TAG-R10`, `TAG-R11`: the row is already as the request asks, so this is not an act."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        household_id = await tag_support.household_of(database)
        row = await a_row(database, account_id=await an_account_of(database))
        horse = await a_tag(database, household_id=household_id, name="Horse")

        twice = await remove_tag_from_transaction(browser, row, horse, token=token)

    assert twice.status_code == 204
    assert await count_of(database, "transaction_tags") == 0
    assert await identity.audit_rows(database, kind="transaction_tag_removed") == []


@pytest.mark.anyio
async def test_TAG_R15_a_category_change_that_takes_nothing_off_records_nothing(
    database: TestDatabase,
) -> None:
    """`TAG-R15`: a record is about an act, so a change no tag answers to leaves the trail alone."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        household_id = await tag_support.household_of(database)
        categories = await the_categories(browser)
        row = await a_row(
            database,
            account_id=await an_account_of(database),
            category_id=categories["Dining"],
        )
        horse = await a_tag(database, household_id=household_id, name="Horse")
        await carry_in_order(database, transaction_id=row, tag_ids=[horse])

        changed = await accounts_support.edit_transaction(
            browser, row, token=token, category_id=categories["Groceries"]
        )
        read_back = await accounts_support.read_transaction(browser, row)

    assert changed.status_code == 200
    assert carried(read_back.json()) == ["Horse"]
    assert await tags_carried_by(database, row) == ["Horse"]
    assert await identity.audit_rows(database, kind="transaction_category_tags_removed") == []


# --- `002`'s own statements of the same five acts (`ACC-S67` to `S71`) ---
#
# `specs/002-accounts-transactions.md` states these five acts from the accounts area's side, because
# `ACC-R67` to `R70` are its requirements, and `scripts/check-scenarios.sh` requires a test named
# after every scenario of every spec. They are not copies of the `TAG-S*` tests above: each drives
# the same act and asserts it through the reads *that spec* names, so `ACC-R67`'s "readable wherever
# the row itself is readable" is held against the tags read and the set's own counts as well as
# against the row's answer.


@pytest.mark.anyio
async def test_ACC_S67_a_member_tags_a_synced_and_an_imported_row_and_a_sync_keeps_them(
    database: TestDatabase,
) -> None:
    """`ACC-S67`, `ACC-R67`, `ACC-R68`: the same scenario as `TAG-S17`, read the accounts way.

    `ACC-R67` is what is added here: the tag is read back through the *tags* read and through the
    set's own count as well as through the row, so "its tags are readable wherever the row itself is
    readable" is asserted of two reads rather than one.
    """
    clock = FixedClock(NOW)
    app = app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")
    async with signed_in(app) as (browser, token):
        made = await create_tag(browser, name="Horse", token=token)
        horse = str(made.json()["tag"]["id"])
        with FakeBank() as bank:
            bank.account_set = sync.an_account_set_of(
                sync.a_reported_account(
                    *CHECKING,
                    transactions=(
                        sync.a_reported_transaction(
                            "1291-8823-1",
                            posted=sync.epoch_of(REPORTED_AT),
                            amount="-4.50",
                            description="COFFEE BAR",
                        ),
                    ),
                )
            )
            connection_id = await sync.a_claimed_connection(
                browser, token=token, bank=bank, name=NAME
            )
            answered = await sync.validate_connection(browser, connection_id, token=token)
            assert answered.status_code == 200, answered.text
            listed = await sync.read_reported_accounts(browser, connection_id, token=token)
            reported = sync.reported_account_id_for(listed, CHECKING[0])
            mapped = await sync.map_reported_account(
                browser, connection_id, reported, token=token, name="Everyday Checking"
            )
            assert mapped.status_code == 200, mapped.text
            account_id = str(mapped.json()["reported_account"]["spendle_account_id"])

            first = await sync.sync_connection(browser, connection_id, token=token)
            assert first.status_code == 200, first.text
            synced = await accounts_support.transaction_rows(database, account_id=account_id)
            synced_row = str(synced[0]["id"])
            imported = await accounts_support.import_csv(
                browser,
                token=token,
                account_id=account_id,
                content=accounts_support.a_csv("2026-11-21,FARMERS MARKET,-32.10"),
            )
            assert imported.status_code == 201, imported.text
            every_row = await accounts_support.transaction_rows(database, account_id=account_id)
            imported_row = str(next(row for row in every_row if str(row["id"]) != synced_row)["id"])

            for row in (synced_row, imported_row):
                assert (
                    await add_tag_to_transaction(browser, row, tag_id=horse, token=token)
                ).status_code == 201
            again = await sync.sync_an_hour_later(browser, connection_id, clock=clock, token=token)

        assert again.status_code == 200, again.text
        by_the_tags_read = await read_transaction_tags(browser, synced_row)
        imported_by_the_tags_read = await read_transaction_tags(browser, imported_row)
        the_set = (await tag_support.read_tags(browser)).json()["tags"]

    assert carried(by_the_tags_read.json()) == ["Horse"]
    assert carried(imported_by_the_tags_read.json()) == ["Horse"]
    assert of_name(the_set, name="Horse")["transactions"] == 2


@pytest.mark.anyio
async def test_ACC_S68_the_answer_of_the_change_shows_the_tags_it_left(
    database: TestDatabase,
) -> None:
    """`ACC-S68`, `ACC-R69`: the act's own answer, which is what the screen redraws.

    `TAG-S18` reads the row afterwards and the trail; this asserts the *answer* of the change — the
    one response a client gets — carries the row counted in Groceries and its tags without Takeout.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        row, _horse, _takeout = await a_dining_row_carrying_horse_and_takeout(browser, database)
        categories = await the_categories(browser)

        changed = await accounts_support.edit_transaction(
            browser, row, token=token, category_id=categories["Groceries"]
        )

    answer = changed.json()
    assert changed.status_code == 200
    assert answer["transaction"]["category_id"] == categories["Groceries"]
    assert [one["name"] for one in answer["tags"]] == ["Horse"]


@pytest.mark.anyio
async def test_ACC_S69_what_the_read_names_is_what_the_act_removes(database: TestDatabase) -> None:
    """`ACC-S69`, `ACC-R69`: the member is told which tags, and the act removes exactly those.

    The two halves of "SHALL be told which tags it would remove and SHALL confirm before the act
    takes effect": the confirmation read's list and the act's own record of what went are the same
    tags, which is what makes the sentence a member answered true rather than approximate.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        row, _horse, _takeout = await a_dining_row_carrying_horse_and_takeout(browser, database)
        categories = await the_categories(browser)

        named = await read_transaction_tags(browser, row, category_id=categories["Groceries"])
        await accounts_support.edit_transaction(
            browser, row, token=token, category_id=categories["Groceries"]
        )

    records = await identity.audit_rows(database, kind="transaction_category_tags_removed")
    assert coming_off(named.json()) == ["Takeout"]
    assert [one["name"] for one in records[0]["details"]["removed"]] == coming_off(named.json())


@pytest.mark.anyio
async def test_ACC_S70_a_split_leaves_the_global_tags_and_stores_the_parts(
    database: TestDatabase,
) -> None:
    """`ACC-S70`, `ACC-R70`: the global tag stays, the parts are stored, and the picker agrees.

    `TAG-S20` asserts the removal and the trail; this asserts the two halves of the act together —
    the parts a split is made of are stored and the row is left with its global tags and no
    category, so the tags read afterwards offers no category's tag.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        row, _horse, _takeout = await a_dining_row_carrying_horse_and_takeout(browser, database)
        categories = await the_categories(browser)

        split = await accounts_support.set_splits(
            browser,
            row,
            token=token,
            parts=[
                accounts_support.a_split(category_id=categories["Groceries"], amount="-24.00"),
                accounts_support.a_split(category_id=categories["Housing"], amount="-17.20"),
            ],
        )
        afterwards = await read_transaction_tags(browser, row)
        the_parts = await accounts_support.read_splits(browser, row)

    assert split.status_code == 201
    assert len(the_parts.json()["parts"]) == 2
    assert carried(afterwards.json()) == ["Horse"]
    assert addable(afterwards.json()) == []


@pytest.mark.anyio
async def test_ACC_S71_a_viewer_reads_the_tags_row_and_changes_nothing(
    database: TestDatabase,
) -> None:
    """`ACC-S71`, `ACC-R67`, `ACC-R68`: the Viewer's *tags* read is answered, and the acts are not.

    `TAG-S16` asserts the row's own read and the two refusals; this asserts the tags read — the
    pills and the picker — is answered to a Viewer as well, because `ACC-R67` makes the tags as
    readable as the row, and nothing about the role narrows what may be read.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, _owner_token):
        household_id = await tag_support.household_of(database)
        row = await a_row(database, account_id=await an_account_of(database))
        horse = await a_tag(database, household_id=household_id, name="Horse")
        streaming = await a_tag(database, household_id=household_id, name="Streaming")
        await carry_in_order(database, transaction_id=row, tag_ids=[horse])
    await identity.add_member(database, login_name="jordan", created_at=NOW, role=Role.VIEWER)

    async with joined(app, login_name="jordan") as (browser, token):
        held = await read_transaction_tags(browser, row)
        added = await add_tag_to_transaction(browser, row, tag_id=streaming, token=token)
        removed = await remove_tag_from_transaction(browser, row, horse, token=token)

    assert held.status_code == 200
    assert carried(held.json()) == ["Horse"]
    assert addable(held.json()) == ["Streaming"]
    for refused in (added, removed):
        assert refused.status_code == 403
        assert refused.json()["error"]["code"] == "forbidden"
    assert await tags_carried_by(database, row) == ["Horse"]
