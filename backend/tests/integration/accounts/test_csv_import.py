"""Importing a CSV file: `ACC-S37` to `S46`.

The rules are `ACC-R39` to `ACC-R48`, held through the real HTTP layer over a database the real
migrations made: a mapping of the file's own columns, the format its dates are written in, the
first twenty rows as they would be stored, the one amount rule of `SPD-R02`, the rows a file is
limited to, the all-or-nothing write, the duplicate rule of `ACC-R25`, and the report that ends an
import.

Three things in this file are decisions rather than quotations, and each is in the slice's note:

- **A mapping that names a category column is refused**, because `004` owns the categories and
  there is no category to resolve a name to yet: `ACC-R39` lets a mapping carry one, and accepting
  it while storing nothing would drop what the member mapped.
- **An import into a linked account is allowed.** `ACC-R19`'s refusal of manual entry on an account
  a connection feeds is about a hand-typed row; an imported row carries an identity (`ACC-R25`), so
  a later sync sees it as a duplicate rather than as a second row. What an import does refuse is an
  archived account, which takes no new entry at all (`ACC-R06`).
- **The report is the answer to the import**, not a route of its own: `ACC-R47` says an import ends
  with a report, and the body of the act is where a client reads it.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from starlette.types import ASGIApp

from tests.support import accounts as accounts_api
from tests.support import api, categories, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: The account every import here targets, and the one a test names another one into.
CHECKING = "Everyday Checking"
#: `ACC-S44` and `ACC-S45`: the file's own name, which every stored row carries (`ACC-R48`).
FILE_NAME = "northfield-nov-2026.csv"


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


async def an_account(client: httpx.AsyncClient, *, token: str | None, name: str = CHECKING) -> str:
    """A manual account made through the route, by its id (`ACC-S01`)."""
    made = await accounts_api.create_account(client, token=token, name=name)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def stored(database: TestDatabase, account_id: str) -> list[dict[str, Any]]:
    """The account's rows as the database holds them, oldest posted first (`ACC-R18`)."""
    return await accounts_api.transaction_rows(database, account_id=account_id)


async def the_member(client: httpx.AsyncClient) -> str:
    """The signed-in member's id, which is whose the rows of their import carry (`ACC-R48`)."""
    me = await api.read_me(client)
    assert me.status_code == 200, me.text
    return str(me.json()["member"]["id"])


@pytest.mark.anyio
async def test_ACC_S37_a_hundred_row_file_previews_twenty_rows_and_stores_nothing(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S37`, `ACC-R41`: twenty rows with their parsed facts, and no transaction stored."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.a_csv(
            *(f"2026-11-{1 + number % 28:02d},Row {number},-1.00" for number in range(1, 101))
        )
        previewed = await accounts_api.preview_import(
            sam, token=token, account_id=account_id, content=content
        )
        assert previewed.status_code == 200, previewed.text
        body = previewed.json()
        assert body["rows_in_the_file"] == 100
        assert body["shown"] == 20
        assert len(body["rows"]) == 20
        first = body["rows"][0]
        assert first["posted_date"] == "2026-11-02"
        assert first["amount_minor"] == -100
        assert first["description"] == "Row 1"
        assert first["refused"] is None
        assert body["accepted"] == 100
        assert body["duplicates"] == 0
        assert body["rejected"] == 0
        assert body["will_be_stored"] == 100
        assert body["file_name"] == FILE_NAME
        assert await stored(database, account_id) == []


@pytest.mark.anyio
async def test_ACC_S37_the_preview_shows_a_rejected_row_in_place_with_its_reason(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-R41` with `ACC-R40`: a row that would be refused shows what it was refused for."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.a_csv(
            "01/11/2026,Good,-1.00", "31/02/2026,CORNER STORE,-9.10", "02/11/2026,Fine,-2.00"
        )
        previewed = await accounts_api.preview_import(
            sam, token=token, account_id=account_id, content=content, date_format="DD/MM/YYYY"
        )
        assert previewed.status_code == 200, previewed.text
        rows = previewed.json()["rows"]
        assert [row["line"] for row in rows] == [2, 3, 4]
        assert rows[1]["posted_date"] is None
        assert rows[1]["amount_minor"] == -910
        assert "31/02/2026" in rows[1]["refused"]
        assert previewed.json()["accepted"] == 2
        assert previewed.json()["rejected"] == 1
        assert previewed.json()["will_be_stored"] == 2
        assert await stored(database, account_id) == []


@pytest.mark.anyio
async def test_ACC_S38_a_date_that_does_not_exist_is_rejected_with_its_line_and_the_rest_import(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S38`, `ACC-R40`: a date that is not one is refused, named, and never guessed."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.a_csv(
            "01/11/2026,Good,-1.00",
            "31/02/2026,CORNER STORE,-9.10",
            "02/11/2026,Also good,-2.00",
        )
        imported = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=content, date_format="DD/MM/YYYY"
        )
        assert imported.status_code == 201, imported.text
        report = imported.json()["report"]
        assert report["imported"] == 2
        assert report["rows_in_the_file"] == 3
        assert report["rejected"] == 1
        refusal = report["rejected_rows"][0]
        assert refusal["line"] == 3
        assert refusal["as_the_file_reads"] == "31/02/2026,CORNER STORE,-9.10"
        assert "31/02/2026" in refusal["reason"]
        assert [row["posted_date"].isoformat() for row in await stored(database, account_id)] == [
            date(2026, 11, 1).isoformat(),
            date(2026, 11, 2).isoformat(),
        ]


@pytest.mark.anyio
async def test_ACC_S39_one_amount_rule_reads_every_amount_in_the_file(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S39`, `ACC-R42`: half away from zero, and a non-number refused with its line."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.a_csv(
            "2026-11-02,Rounds up,12.345",
            "2026-11-03,Rounds down negatively,-12.345",
            "2026-11-04,Rounds down,12.344",
            "2026-11-05,Not a number,abc",
        )
        imported = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=content
        )
        assert imported.status_code == 201, imported.text
        report = imported.json()["report"]
        assert report["imported"] == 3
        assert report["rejected_rows"][0]["line"] == 5
        assert "abc" in report["rejected_rows"][0]["reason"]
        assert [row["amount_minor"] for row in await stored(database, account_id)] == [
            1235,
            -1235,
            1234,
        ]


@pytest.mark.anyio
async def test_ACC_S40_a_debit_and_a_credit_pair_read_as_two_signs(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S40`, `ACC-R39`: a debit is money out and a credit is money in."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.a_csv(
            "2026-11-02,Rent,250.00,",
            "2026-11-03,Refund,,250.00",
            header="Date,Description,Debit,Credit",
        )
        imported = await accounts_api.import_csv(
            sam,
            token=token,
            account_id=account_id,
            content=content,
            amount_column=None,
            debit_column="Debit",
            credit_column="Credit",
        )
        assert imported.status_code == 201, imported.text
        assert imported.json()["report"]["imported"] == 2
        assert [row["amount_minor"] for row in await stored(database, account_id)] == [
            -25000,
            25000,
        ]


@pytest.mark.anyio
async def test_ACC_S41_a_row_with_no_description_is_rejected_and_every_other_row_is_stored(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S41`, `ACC-R43`: one bad row may not cost a member the others."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.a_csv(
            "2026-11-02,, -18.40", "2026-11-03,Cafe,-2.00", "2026-11-04,Bakery,-3.00"
        )
        imported = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=content
        )
        assert imported.status_code == 201, imported.text
        report = imported.json()["report"]
        assert report["imported"] == 2
        assert report["rejected_rows"][0]["line"] == 2
        assert [row["description"] for row in await stored(database, account_id)] == [
            "Cafe",
            "Bakery",
        ]


@pytest.mark.anyio
async def test_ACC_S42_a_file_over_the_row_limit_or_the_size_limit_is_refused_naming_the_limit(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S42`, `ACC-R44`: a file is at most 20,000 rows and 5 MB, and a larger one is refused."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        too_many_rows = accounts_api.a_csv(
            *(f"2026-11-{1 + number % 28:02d},Row {number},-1.00" for number in range(1, 20_002))
        )
        refused = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=too_many_rows
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "too_many_rows"
        assert "20000" in refused.json()["error"]["message"]

        too_big = accounts_api.a_csv("2026-11-02,Huge,-9.99," + "x" * (5 * 1024 * 1024))
        refused = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=too_big
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "file_too_large"
        assert str(5 * 1024 * 1024) in refused.json()["error"]["message"]
        assert await stored(database, account_id) == []


@pytest.mark.anyio
async def test_ACC_S43_a_file_that_stops_inside_a_quoted_field_is_refused_and_stores_nothing(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S43`, `ACC-R45`: a half-read file is worse than none, so it is refused whole."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = (
            b'Date,Description,Amount\n2026-11-02,Coffee,-1.00\n2026-11-03,"SQ *COFFEE, -18.40\n'
        )
        refused = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=content
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "file_cannot_be_read"
        assert "3" in refused.json()["error"]["message"]
        assert await stored(database, account_id) == []


@pytest.mark.anyio
async def test_ACC_S44_the_same_file_twice_names_ten_duplicates_and_stores_ten(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S44`, `ACC-R46`: re-running an import is safe, and the report counts the duplicates."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.a_csv(
            *(f"2026-11-{number:02d},Row {number},-1.00" for number in range(1, 11))
        )
        first = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=content
        )
        assert first.status_code == 201, first.text
        assert first.json()["report"]["imported"] == 10
        assert first.json()["report"]["duplicates"] == 0

        again = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=content
        )
        assert again.status_code == 201, again.text
        report = again.json()["report"]
        assert report["imported"] == 0
        assert report["duplicates"] == 10
        assert len(report["duplicate_rows"]) == 10
        assert report["duplicate_rows"][0]["line"] == 2
        assert report["duplicate_rows"][0]["already_stored"]["description"] == "Row 1"
        assert len(await stored(database, account_id)) == 10


@pytest.mark.anyio
async def test_ACC_S45_the_report_names_what_became_of_every_row(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S45`, `ACC-R47`: eight imported, one duplicate and one rejection with its line."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        already_here = accounts_api.a_csv("2026-11-05,Already here,-5.00")
        first = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=already_here
        )
        assert first.status_code == 201, first.text

        content = accounts_api.a_csv(
            *(f"{1 + number:02d}/11/2026,Row {number},-{number}.00" for number in range(1, 9)),
            "05/11/2026,Already here,-5.00",
            "31/02/2026,CORNER STORE,-9.10",
        )
        imported = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=content, date_format="DD/MM/YYYY"
        )
        assert imported.status_code == 201, imported.text
        report = imported.json()["report"]
        assert report["rows_in_the_file"] == 10
        assert report["imported"] == 8
        assert report["duplicates"] == 1
        assert report["rejected"] == 1
        assert report["rejected_rows"][0]["line"] == 11
        assert report["duplicate_rows"][0]["line"] == 10
        assert report["duplicate_rows"][0]["already_stored"]["posted_date"] == "2026-11-05"
        assert len(await stored(database, account_id)) == 9


@pytest.mark.anyio
async def test_ACC_S46_an_imported_row_carries_its_file_its_importer_and_a_settable_category(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S46`, `ACC-R48`, `ACC-R22`: what an imported row carries, and what a member owns."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        sam_id = await the_member(sam)
        content = accounts_api.a_csv("2026-11-02,SQ *HARBOUR CYCLE,-89.00")
        imported = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=content
        )
        assert imported.status_code == 201, imported.text
        assert imported.json()["report"]["imported"] == 1

        listed = await accounts_api.read_account_transactions(sam, account_id)
        assert listed.status_code == 200, listed.text
        row = listed.json()["transactions"][0]
        assert row["origin"] == "IMPORT"
        assert row["import_file_name"] == FILE_NAME
        assert row["imported_by_member_id"] == sam_id
        assert row["source_id"] is None

        category = await categories.add_category(
            database,
            household_id=str((await identity.the_household(database))["id"]),
            name="Harbour Cycle",
        )
        changed = await accounts_api.edit_transaction(
            sam, str(row["id"]), token=token, category_id=category
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["transaction"]["category_id"] == category
        assert changed.json()["transaction"]["origin"] == "IMPORT"


@pytest.mark.anyio
async def test_ACC_S53_a_deleted_row_is_brought_back_by_a_reimport(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S53`, `ACC-R56`: a reimport restores what a delete took out, under its own id.

    The row a member deleted is not blank space at that identity: only its mark changed, so the file
    names it a duplicate plain and simple — except that this file *is* the act that made the row, so
    the import brings it back rather than skipping it. What proves the restore is a
    restore and not a rewrite is the category the member had set: `ACC-R56` lifts the mark and keeps
    every other value, so the category is still there afterwards, on the same row.
    """
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.a_csv(
            "2026-11-02,Coffee,-3.50",
            "2026-11-03,The one deleted,-9.00",
            "2026-11-04,Bakery,-4.20",
        )
        first = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=content
        )
        assert first.status_code == 201, first.text
        assert first.json()["report"]["imported"] == 3

        gone = next(
            row
            for row in await stored(database, account_id)
            if row["description"] == "The one deleted"
        )
        category = await categories.add_category(
            database,
            household_id=str((await identity.the_household(database))["id"]),
            name="Snacks",
        )
        changed = await accounts_api.edit_transaction(
            sam, str(gone["id"]), token=token, category_id=category
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["transaction"]["category_id"] == category

        dropped = await accounts_api.delete_transaction(sam, str(gone["id"]), token=token)
        assert dropped.status_code == 204, dropped.text

        again = await accounts_api.import_csv(
            sam, token=token, account_id=account_id, content=content
        )
        assert again.status_code == 201, again.text
        report = again.json()["report"]
        assert report["imported"] == 0
        assert report["duplicates"] == 2
        assert report["restored"] == 1
        assert [row["line"] for row in report["restored_rows"]] == [3]
        assert report["restored_rows"][0]["as_the_file_reads"] == "2026-11-03,The one deleted,-9.00"
        assert report["restored_rows"][0]["restored"]["id"] == str(gone["id"])

        # `ACC-R56`: one row of that identity, not two, and its delete is gone with its values
        # intact.
        came_back = [
            row
            for row in await stored(database, account_id)
            if row["description"] == "The one deleted"
        ]
        assert len(came_back) == 1, f"{len(came_back)} rows of one identity, not one"
        assert came_back[0]["id"] == gone["id"]
        assert came_back[0]["deleted_at"] is None
        assert came_back[0]["category_id"] == category
        assert len(await stored(database, account_id)) == 3
