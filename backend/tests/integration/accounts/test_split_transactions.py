"""Splits over HTTP: `ACC-S29` to `S31`, and the rules around them (`ACC-R31` to `ACC-R34`).

The rules are `ACC-R31` to `ACC-R34`, and what these tests hold is all four through the real HTTP
layer over a database the real migrations made. Every act is checked twice over: the response says
what happened, and the tables say what is left behind — the parts, the row's own category, the
month's figures and the trail.

The figures half of `ACC-S30` is asserted the way slice 2.5's note recorded for its own: there is no
route that returns a month's income and spending until `ACC-R38`'s list arrives in slice 2.7, so the
row is read back the way the application reads it — through `all_for` — and the figure is the
domain's own `month_figures` over it. Nothing of ours is doubled: the row is PostgreSQL's, and what
is called is the same function the list of 2.7 will call.

Two things in this file are decisions rather than quotations, and each is in the slice's note: a
split act is recorded in the trail, because setting or giving up parts destroys what the row held
before and nothing else could reconstruct it (`SPD-R28`); and giving up a split a row does not have
changes nothing rather than refusing, so a client that retries a removal needs to know nothing about
the state it was in.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.errors import TransactionIsBothCategorisedAndSplit
from spendle.accounts.domain.reporting import MonthFigures, month_figures
from spendle.accounts.domain.splits import RequestedPart, new_parts
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, categories, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
NOVEMBER = YearMonth(2026, 11)
#: `ACC-S29`'s whole, the two categories its parts are counted under, and the parts themselves.
#: A category is a UUID in the schema — the table itself belongs to phase 4 — so these are two the
#: way the application would name them, and the parts below are the whole's split.
WHOLE = "-100.00"
FOOD = accounts_api.new_id()
TRAVEL = accounts_api.new_id()
PARTS = [("-60.00", FOOD), ("-40.00", TRAVEL)]


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database, clock=clock)


async def an_account(
    client: httpx.AsyncClient, *, token: str | None, name: str = "Everyday Checking"
) -> str:
    """A manual account made through the route, by its id (`ACC-S01`)."""
    made = await accounts_api.create_account(client, token=token, name=name)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def a_row(
    database: TestDatabase,
    client: httpx.AsyncClient,
    *,
    token: str | None,
    account_id: str,
    amount: str = WHOLE,
) -> str:
    """`ACC-S29`'s hand-written row, by its id (`ACC-R19`).

    The two categories this file's parts and edits name are written first, because slice 4.2's key
    holds a category id to a real row (`0011`): `FOOD` and `TRAVEL` are ids this file chose before
    the table existed, so what they label is a row that has to be there.
    """
    await categories.label_categories(database, (FOOD, "Food"), (TRAVEL, "Travel"))
    made = await accounts_api.create_transaction(
        client, token=token, account_id=account_id, amount=amount, description="Weekly shop"
    )
    assert made.status_code == 201, made.text
    return str(made.json()["transaction"]["id"])


def the_parts(*amounts_and_categories: tuple[str, str]) -> list[dict[str, object]]:
    """The parts a request carries, from pairs of an amount and a category."""
    return [
        accounts_api.a_split(category_id=category, amount=amount)
        for amount, category in amounts_and_categories
    ]


async def the_month(database: TestDatabase, account_id: str) -> MonthFigures:
    """The month's figures over the rows the application reads (slice 2.5's note, and `ACC-R38`)."""
    async with accounts_api.database_on(database) as repositories:
        rows = await repositories.transactions.all_for(account_id)
    return month_figures(rows, month=NOVEMBER)


@pytest.mark.anyio
async def test_ACC_S29_a_split_of_two_parts_is_stored_and_one_that_does_not_sum_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S29`, `ACC-R31`, `ACC-R32`: the parts are the whole, and one that is not is refused.

    The whole is -100.00 and the two parts are -60.00 and -40.00, so the set is a split. The next
    request asks for -60.00 and -39.99, which is -99.99: nothing about it is stored, and the split
    that was there is untouched.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        whole = await a_row(database, sam, token=sam_token, account_id=account_id)

        made = await accounts_api.set_splits(sam, whole, token=sam_token, parts=the_parts(*PARTS))

        assert made.status_code == 201, made.text
        body = made.json()
        assert body["splits"]["transaction_id"] == whole
        assert [part["amount_minor"] for part in body["splits"]["parts"]] == [-6000, -4000]
        assert {part["category_id"] for part in body["splits"]["parts"]} == {FOOD, TRAVEL}
        # The whole is unchanged, and `ACC-R33`'s clearing left it with no category of its own.
        assert body["transaction"]["amount_minor"] == -10_000
        assert body["transaction"]["category_id"] is None

        stored = await accounts_api.split_rows(database, transaction_id=whole)
        assert [row["amount_minor"] for row in stored] == [-6000, -4000]
        assert sum(row["amount_minor"] for row in stored) == -10_000, "the parts are the whole"

        read = await accounts_api.read_splits(sam, whole)
        assert read.status_code == 200, read.text
        assert [part["id"] for part in read.json()["parts"]] == [
            part["id"] for part in body["splits"]["parts"]
        ]

        refused = await accounts_api.set_splits(
            sam,
            whole,
            token=sam_token,
            parts=the_parts(("-60.00", "category-food"), ("-39.99", "category-travel")),
        )

        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "split_parts_do_not_sum"
        assert refused.json()["error"]["field"] == "splits"

    held = await accounts_api.split_rows(database, transaction_id=whole)
    assert [row["amount_minor"] for row in held] == [-6000, -4000], "a refused split stored nothing"


@pytest.mark.anyio
async def test_ACC_S30_a_category_set_directly_clears_the_splits_and_the_row_counts_once(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S30`, `ACC-R33`: setting the category clears the parts, and the row counts one way."""
    async with api.signed_in(app) as (sam, sam_token):
        sam_id = str((await identity.member_row(database, "sam"))["id"])
        account_id = await an_account(sam, token=sam_token)
        whole = await a_row(database, sam, token=sam_token, account_id=account_id)
        assert (
            await accounts_api.set_splits(sam, whole, token=sam_token, parts=the_parts(*PARTS))
        ).status_code == 201

        # While it is split the row is still one row of the month: parts are not rows of their own.
        while_split = await the_month(database, account_id)
        assert while_split.counted == 1
        assert while_split.spending == Money.from_minor(-10_000)

        changed = await accounts_api.edit_transaction(sam, whole, token=sam_token, category_id=FOOD)

        assert changed.status_code == 200, changed.text
        assert changed.json()["transaction"]["category_id"] == FOOD
        assert await accounts_api.split_rows(database, transaction_id=whole) == [], "cleared"

        once = await the_month(database, account_id)
        assert once.counted == 1, "the transaction counts once, and this is once"
        assert once.spending == Money.from_minor(-10_000)

        # `ACC-R33` the other way: setting a split clears the category the row was given.
        again = await accounts_api.set_splits(
            sam,
            whole,
            token=sam_token,
            parts=the_parts(("-30.00", FOOD), ("-70.00", TRAVEL)),
        )

        assert again.status_code == 201, again.text
        assert again.json()["transaction"]["category_id"] is None
        household_id = str((await identity.the_household(database))["id"])
        async with accounts_api.database_on(database) as repositories:
            held = await repositories.transactions.find_by_id(whole, household_id=household_id)
        assert held is not None
        assert held.category_id is None, "the row keeps no category beside its parts"
        assert len(await accounts_api.split_rows(database, transaction_id=whole)) == 2

    # The clearing is an act of its own, and what it destroyed is in the trail (`SPD-R28`).
    records = await identity.audit_rows(database, "transaction_splits_removed")
    assert len(records) == 1, f"{len(records)} records of one clearing"
    assert str(records[0]["acting_member_id"]) == sam_id
    removed = records[0]["details"]["removed"]
    assert [one["amount_minor"] for one in removed] == [-6000, -4000]
    assert {one["category_id"] for one in removed} == {FOOD, TRAVEL}


@pytest.mark.anyio
async def test_ACC_S31_a_split_of_twenty_one_parts_names_the_twenty_part_limit(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S31`, `ACC-R31`: twenty-one parts are refused, and the refusal names the limit."""
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        whole = await a_row(database, sam, token=sam_token, account_id=account_id)

        refused = await accounts_api.set_splits(
            sam, whole, token=sam_token, parts=the_parts(*[("-5.00", FOOD) for _ in range(21)])
        )

        assert refused.status_code == 422, refused.text
        body = refused.json()["error"]
        assert body["code"] == "split_part_count_not_allowed"
        assert body["field"] == "parts"
        assert "20" in body["message"], (
            "the refusal names the limit a member has to come back under"
        )
        assert "21" in body["message"]
        assert await accounts_api.split_rows(database, transaction_id=whole) == []

        # Twenty parts that are the whole are the other side of the same limit.
        accepted = await accounts_api.set_splits(
            sam, whole, token=sam_token, parts=the_parts(*[("-5.00", FOOD) for _ in range(20)])
        )

        assert accepted.status_code == 201, accepted.text
        assert len(accepted.json()["splits"]["parts"]) == 20

    assert len(await accounts_api.split_rows(database, transaction_id=whole)) == 20


@pytest.mark.anyio
async def test_ACC_R34_a_row_of_any_origin_takes_a_split_and_gives_it_up(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R34`, `ACC-R32`: an imported row is split as freely as a hand-written one.

    The row is one a file gave — written straight to the schema, because the import that makes one
    through the application is slice 2.8's — and what a split does to it is what a split does to any
    row: the parts replace whatever was there, and giving them up leaves the row whole. `ACC-R21` is
    untouched by any of it, which is the last refusal here.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        # `0011`: the parts below name two categories, and a category id is a real row now.
        await categories.label_categories(database, (FOOD, "Food"), (TRAVEL, "Travel"))
        imported = await accounts_api.add_transaction(
            database,
            account_id=account_id,
            amount_minor=-10_000,
            description="SQ *MARKET",
            origin="IMPORT",
            source_id="fit-1",
            fingerprint="fingerprint-1",
        )

        first = await accounts_api.set_splits(
            sam, imported, token=sam_token, parts=the_parts(*PARTS)
        )
        assert first.status_code == 201, first.text

        replaced = await accounts_api.set_splits(
            sam,
            imported,
            token=sam_token,
            parts=the_parts(("-30.00", FOOD), ("-70.00", TRAVEL)),
        )

        assert replaced.status_code == 201, replaced.text
        assert [
            row["amount_minor"]
            for row in await accounts_api.split_rows(database, transaction_id=imported)
        ] == [-7000, -3000]

        removed = await accounts_api.remove_splits(sam, imported, token=sam_token)

        assert removed.status_code == 204, removed.text
        assert await accounts_api.split_rows(database, transaction_id=imported) == []

        # Giving up a split a row does not have changes nothing: a second removal stores nothing and
        # records nothing (the slice's decision).
        assert (await accounts_api.remove_splits(sam, imported, token=sam_token)).status_code == 204
        assert await accounts_api.split_rows(database, transaction_id=imported) == []

        refused = await accounts_api.edit_transaction(
            sam, imported, token=sam_token, amount="-110.00"
        )

        assert refused.status_code == 409, refused.text
        assert refused.json()["error"]["code"] == "source_fields_not_editable"

    # What each act replaced is in the trail, which is what `SPD-R28` asks for (`SPD-R28`'s second
    # half): a split written over another one leaves nothing else that could reconstruct it. Both
    # records are made at one instant, so they are asserted as a set, not in an order, and the parts
    # a record names are the request's own — the order a member entered them in, since the schema
    # keeps none.
    writes = await identity.audit_rows(database, "transaction_split")
    assert len(writes) == 2, f"{len(writes)} records of two splits written"
    replacements = sorted(
        (
            [one["amount_minor"] for one in write["details"]["replaced"]],
            [one["amount_minor"] for one in write["details"]["parts"]],
        )
        for write in writes
    )
    assert replacements == [([], [-6000, -4000]), ([-6000, -4000], [-3000, -7000])]
    record = (await identity.audit_rows(database, "transaction_splits_removed"))[0]
    assert [one["amount_minor"] for one in record["details"]["removed"]] == [-7000, -3000]


@pytest.mark.anyio
async def test_ACC_R32_a_change_to_the_amount_a_split_would_break_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R32`: the parts are the whole, so the whole does not move while they stand.

    A hand-written row's amount is its member's to change (`ACC-R21`), and this is the one edit it
    refuses: -110.00 is not what its two parts add up to, and letting it through would leave the row
    and its parts disagreeing — the state `ACC-R32` exists to make impossible.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        whole = await a_row(database, sam, token=sam_token, account_id=account_id)
        assert (
            await accounts_api.set_splits(sam, whole, token=sam_token, parts=the_parts(*PARTS))
        ).status_code == 201

        refused = await accounts_api.edit_transaction(sam, whole, token=sam_token, amount="-110.00")

        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "split_parts_do_not_sum"
        assert refused.json()["error"]["field"] == "amount"

        # A change the parts still add up to is a change like any other: the description moves.
        told_differently = await accounts_api.edit_transaction(
            sam, whole, token=sam_token, description="Weekly shop, corrected"
        )
        assert told_differently.status_code == 200, told_differently.text
        assert told_differently.json()["transaction"]["description"] == "Weekly shop, corrected"

    held = await accounts_api.transaction_row(database, whole)
    assert held is not None
    assert held["amount_minor"] == -10_000, "the refused edit left the amount alone"
    assert [
        row["amount_minor"] for row in await accounts_api.split_rows(database, transaction_id=whole)
    ] == [-6000, -4000]


@pytest.mark.anyio
async def test_ACC_R33_the_write_refuses_a_categorised_whole_at_the_database_boundary(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R33`: the schema is the backstop, so a write past the rule's own check is refused.

    `SetTransactionSplits` clears the row's category before it writes the parts, so the two states
    `ACC-R33` forbids never meet in the application. This writes parts for a categorised row
    straight through the repository — past that clearing — and what answers is the deferred
    constraint trigger of the migration, read back as the rule's own code rather than as a 500
    (`SPD-R27`).
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        whole = await a_row(database, sam, token=sam_token, account_id=account_id)
        assert (
            await accounts_api.edit_transaction(sam, whole, token=sam_token, category_id=FOOD)
        ).status_code == 200

    household_id = str((await identity.the_household(database))["id"])
    async with accounts_api.database_on(database) as repositories:
        held = await repositories.transactions.find_by_id(whole, household_id=household_id)
        assert held is not None
        assert held.category_id == FOOD
        parts = new_parts(
            ids=[accounts_api.new_id(), accounts_api.new_id()],
            whole=held,
            requested=[
                RequestedPart(category_id=FOOD, amount=Money.from_minor(-6000)),
                RequestedPart(category_id=TRAVEL, amount=Money.from_minor(-4000)),
            ],
        )

        with pytest.raises(TransactionIsBothCategorisedAndSplit) as refused:
            await repositories.splits.replace(whole=held, parts=parts)

        assert refused.value.code == "transaction_categorised_and_split"

    assert await accounts_api.split_rows(database, transaction_id=whole) == []


@pytest.mark.anyio
async def test_ACC_R13_a_viewer_reads_the_splits_and_sets_none(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R13`: a Viewer reads the parts of a row and is refused every act that changes them."""
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        whole = await a_row(database, sam, token=sam_token, account_id=account_id)
        assert (
            await accounts_api.set_splits(sam, whole, token=sam_token, parts=the_parts(*PARTS))
        ).status_code == 201
        await identity.add_member(database, login_name="vera", created_at=NOW, role=Role.VIEWER)

        async with api.joined(app, login_name="vera") as (vera, vera_token):
            read = await accounts_api.read_splits(vera, whole)
            assert read.status_code == 200, read.text
            assert len(read.json()["parts"]) == 2

            refused = (
                await accounts_api.set_splits(
                    vera,
                    whole,
                    token=vera_token,
                    parts=the_parts(("-30.00", FOOD), ("-70.00", TRAVEL)),
                ),
                await accounts_api.remove_splits(vera, whole, token=vera_token),
            )
            for response in refused:
                assert response.status_code == 403, response.text
                assert response.json()["error"]["code"] == "forbidden"

    assert [
        row["amount_minor"] for row in await accounts_api.split_rows(database, transaction_id=whole)
    ] == [-6000, -4000]


@pytest.mark.anyio
async def test_ACC_R12_a_row_nobody_holds_or_one_deleted_has_no_split(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R12`, `ACC-R20`: the split is reached through the row, so an absent row has none.

    A transaction id nobody holds, and one whose delete is in force, are answered the way every
    other read of a row answers them — as if they did not exist — and none of the three routes
    writes anything on the way to saying so.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        whole = await a_row(database, sam, token=sam_token, account_id=account_id)
        nobody_holds = accounts_api.new_id()

        absent = (
            await accounts_api.read_splits(sam, nobody_holds),
            await accounts_api.set_splits(
                sam, nobody_holds, token=sam_token, parts=the_parts(*PARTS)
            ),
            await accounts_api.remove_splits(sam, nobody_holds, token=sam_token),
        )
        for response in absent:
            assert response.status_code == 404, response.text
            assert response.json()["error"]["code"] == "transaction_not_found"

        assert (
            await accounts_api.delete_transaction(sam, whole, token=sam_token)
        ).status_code == 204

        deleted = (
            await accounts_api.read_splits(sam, whole),
            await accounts_api.set_splits(sam, whole, token=sam_token, parts=the_parts(*PARTS)),
            await accounts_api.remove_splits(sam, whole, token=sam_token),
        )
        for response in deleted:
            assert response.status_code == 404, response.text
            assert response.json()["error"]["code"] == "transaction_not_found"

    assert await accounts_api.split_rows(database) == []
    assert await identity.audit_rows(database, "transaction_split") == []
