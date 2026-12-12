"""The CSV export over HTTP, and the round trip back through an import: `ACC-S51`, `ACC-S52`.

`ACC-R54` is the list's rows written as a file, so what these tests hold is that the file and the
list are one answer: the same filters, the same rows, and a file named for the month that was asked
for. `ACC-R55` is the text of it, and `ACC-S52` is the point of both — a file Spendle wrote, read
back into an empty account of the same household, is the same transactions, and importing it a
second time creates nothing (`ACC-R46`, `SPD-R19`).

Everything is driven through the real HTTP layer over a database the real migrations made, and every
assertion reads either the file the route answered or the schema. Four decisions are the slice's and
each is in its note: the route and its download headers, the ten column names, the file's name, and
that a file holds every match rather than one page of them.
"""

from __future__ import annotations

import asyncio
import csv
import io
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.exporting import EXPORT_COLUMNS
from spendle.accounts.domain.transactions import Origin
from tests.support import accounts as accounts_api
from tests.support import api, categories, identity
from tests.support import tags as tags_api
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: The month `ACC-S51` filters to, the day most of its rows sit on, and a day outside it.
NOVEMBER = {"month": "2026-11"}
WORKING_DAY = date(2026, 11, 5)
DECEMBER_DAY = date(2026, 12, 2)
#: The two accounts these tests export between.
CHECKING = "Everyday Checking"
CARD = "Rewards Card"
#: Two category ids, which are UUIDs because that is the column (`004` owns the rows themselves).
FOOD = "3b1f0c6a-6f3a-4c9a-9d5e-2b1f4a7c8e10"
HOME = "9d3e5b7c-2f4a-4b6c-8d0e-1f2a3b4c5d6e"
#: The name of the file `ACC-R54` writes when the request named no month.
PLAIN_FILE = "transactions.csv"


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


def body_of(answer: httpx.Response, *, status: int = 200) -> dict[str, Any]:
    """A body, with the response's own text as the failure if the status is not the one asked."""
    assert answer.status_code == status, answer.text
    return dict(answer.json())


def the_file_rows(answer: httpx.Response) -> list[dict[str, str]]:
    """A written file as a client reads it: the bytes the route answered, through `csv.DictReader`.

    The status and the header are checked here rather than in every test, because every test that
    reads a file reads it by its column names — `ACC-R54`'s ten, in the order the requirement lists
    them — and a file that is not a CSV at all would otherwise fail as a mystery about a row.
    """
    assert answer.status_code == 200, answer.text
    assert answer.headers["content-type"].startswith("text/csv")
    reader = csv.DictReader(io.StringIO(answer.content.decode("utf-8")))
    assert reader.fieldnames == list(EXPORT_COLUMNS)
    return [dict(row) for row in reader]


def the_descriptions(rows: list[dict[str, str]]) -> list[str]:
    """A file's descriptions, in the file's own order, which is how two answers are compared."""
    return [row["description"] for row in rows]


async def a_household_to_export(
    client: httpx.AsyncClient, *, token: str | None, database: TestDatabase
) -> tuple[str, str]:
    """Eight rows across two months and two accounts, written straight to the schema.

    Each row's description is its own, so a file's rows can be compared by the descriptions they
    hold without a test having to say how a row is written down. Seven are in November and one is in
    December, which is what `ACC-S51` filters between; one is imported, two carry a category, and
    one is found only by its note, which is what a filter has to have something of its own to find.
    """
    checking = await an_account(client, token=token, name=CHECKING)
    card = await an_account(client, token=token, name=CARD)
    await categories.label_categories(database, (FOOD, "Food"), (HOME, "Home"))
    for number in range(3):
        await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-1000 - number,
            description=f"Coffee shop {number}",
            category_id=FOOD,
            posted_date=WORKING_DAY,
        )
    await accounts_api.add_transaction(
        database,
        account_id=checking,
        amount_minor=-300,
        description="Card payment",
        note="coffee with Alex",
        origin=Origin.IMPORT,
        source_id="202611050001",
        posted_date=WORKING_DAY,
    )
    await accounts_api.add_transaction(
        database,
        account_id=checking,
        amount_minor=50000,
        description="Payroll",
        posted_date=WORKING_DAY,
    )
    for number in range(2):
        await accounts_api.add_transaction(
            database,
            account_id=card,
            amount_minor=2000,
            description=f"Coffee beans {number}",
            category_id=HOME,
            posted_date=WORKING_DAY,
        )
    await accounts_api.add_transaction(
        database,
        account_id=checking,
        amount_minor=-4200,
        description="Winter fuel",
        posted_date=DECEMBER_DAY,
    )
    return checking, card


@pytest.mark.anyio
async def test_ACC_S51_the_november_filter_exports_exactly_the_november_transactions(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S51` with `ACC-R54`: the file holds the November rows, and nothing else is in it."""
    async with api.signed_in(app) as (sam, sam_token):
        checking, card = await a_household_to_export(sam, token=sam_token, database=database)
        stored = await accounts_api.transaction_rows(database)
        november = [row for row in stored if row["posted_date"] == WORKING_DAY]

        rows = the_file_rows(await accounts_api.export_csv(sam, **NOVEMBER))

        assert len(rows) == len(november) == 7
        assert set(the_descriptions(rows)) == {str(row["description"]) for row in november}
        assert {row["posted_date"] for row in rows} == {"2026-11-05"}
        assert "Winter fuel" not in "".join(the_descriptions(rows))
        # The account column names the account each row sits in: the fact `ACC-R54` lists first, and
        # the only one a file of one household's rows could have got wrong.
        assert {row["account_id"] for row in rows} == {checking, card}
        assert {
            row["account_id"] for row in rows if row["description"].startswith("Coffee beans")
        } == {card}


@pytest.mark.anyio
async def test_ACC_S51_the_export_carries_the_same_filters_the_list_does(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R54`: the file takes every filter the list takes, and they narrow it alike.

    Each filter set below is asked of both routes, and the file's rows are the list's matches: the
    count the list reports over every page is the number of rows the file holds, and the
    descriptions are the same descriptions. A file that quietly held a different set would be caught
    here whatever it held instead.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking, _card = await a_household_to_export(sam, token=sam_token, database=database)
        # `TAG-R22`: a tag is one of the list's filters, so the file takes it as it takes the rest.
        takeout = await tags_api.add_tag(
            database, household_id=await tags_api.household_of(database), name="Takeout"
        )
        tagged = [
            str(row["id"])
            for row in await accounts_api.transaction_rows(database, account_id=checking)
        ][:2]
        await tags_api.carried_by(database, tag_id=takeout, transaction_ids=tagged)

        for asked in (
            {},
            NOVEMBER,
            {"account_id": checking},
            {"text": "coffee"},
            {"origin": "IMPORT"},
            {"category_id": FOOD},
            {"amount_from": "-20.00", "amount_to": "-5.00"},
            {"tag_id": takeout},
            {**NOVEMBER, "account_id": checking, "text": "coffee"},
            {**NOVEMBER, "tag_id": takeout},
        ):
            listed = body_of(await accounts_api.read_transaction_list(sam, **asked))
            rows = the_file_rows(await accounts_api.export_csv(sam, **asked))

            assert len(rows) == listed["total_count"], f"the file is not {asked}'s matches"
            assert the_descriptions(rows) == [
                row["description"] for row in listed["transactions"]
            ], f"the file is not {asked}'s rows"


@pytest.mark.anyio
async def test_ACC_S51_every_match_is_written_rather_than_one_page(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R54` with `ACC-R35`: twenty-five matches are two pages and one file.

    The page is not a filter, so the file holds every match: a client that exported what it had in
    hand would write twenty rows and call it the transactions a member may see.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking = await an_account(sam, token=sam_token)
        for number in range(25):
            await accounts_api.add_transaction(
                database,
                account_id=checking,
                amount_minor=-100 - number,
                description=f"Coffee shop {number}",
                posted_date=WORKING_DAY,
                created_at=NOW,
            )
        listed = body_of(await accounts_api.read_transaction_list(sam, **NOVEMBER))

        rows = the_file_rows(await accounts_api.export_csv(sam, **NOVEMBER))

        assert listed["total_count"] == 25
        assert listed["page"] == {"number": 1, "per_page": 20, "rows": 20, "pages": 2}
        assert len(rows) == 25
        assert set(the_descriptions(rows)) == {f"Coffee shop {number}" for number in range(25)}


@pytest.mark.anyio
async def test_ACC_S51_the_file_is_in_the_list_s_own_order_newest_first(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R35`, `ACC-R54`: the file's rows are in the order the list reads them in."""
    async with api.signed_in(app) as (sam, sam_token):
        checking = await an_account(sam, token=sam_token)
        for number, day in enumerate((date(2026, 11, 1), date(2026, 11, 5), date(2026, 11, 20))):
            await accounts_api.add_transaction(
                database,
                account_id=checking,
                amount_minor=-100 - number,
                description=f"Row on the {day.day}th",
                posted_date=day,
            )

        rows = the_file_rows(await accounts_api.export_csv(sam, **NOVEMBER))
        listed = body_of(await accounts_api.read_transaction_list(sam, **NOVEMBER))

        assert [row["posted_date"] for row in rows] == ["2026-11-20", "2026-11-05", "2026-11-01"]
        assert the_descriptions(rows) == [row["description"] for row in listed["transactions"]]


@pytest.mark.anyio
async def test_ACC_S51_a_row_the_viewer_may_not_see_is_not_in_the_file(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R37` with `ACC-R12`: the file covers exactly what the viewer may see, and no more.

    A private account is nothing to a member it was not opened to, so its rows are not in the file
    and its id is not in the file's text; and asking for it by name is the refusal every read of it
    gives, rather than a file that quietly holds nothing.
    """
    async with api.signed_in(app) as (sam, sam_token):
        shared = await an_account(sam, token=sam_token, name=CHECKING)
        private = await accounts_api.create_account(
            sam, token=sam_token, name="Rainy Day", visibility="PRIVATE"
        )
        assert private.status_code == 201, private.text
        private_id = str(private.json()["account"]["id"])
        await accounts_api.add_transaction(
            database,
            account_id=shared,
            amount_minor=-1000,
            description="A shared row",
            posted_date=WORKING_DAY,
        )
        await accounts_api.add_transaction(
            database,
            account_id=private_id,
            amount_minor=90000,
            description="Sam's own row",
            posted_date=WORKING_DAY,
        )
        await identity.add_member(database, login_name="alex", created_at=NOW)

        async with api.joined(app, login_name="alex") as (alex, _token):
            answer = await accounts_api.export_csv(alex)
            rows = the_file_rows(answer)

            assert the_descriptions(rows) == ["A shared row"]
            assert private_id not in answer.text
            assert "Rainy Day" not in answer.text

            refused = await accounts_api.export_csv(alex, account_id=private_id)
            assert refused.status_code == 404
            assert refused.json()["error"]["code"] == "account_not_found"


@pytest.mark.anyio
async def test_ACC_S51_a_deleted_row_is_not_in_the_file(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R20`, `ACC-R54`: a row whose delete is in force is in no list, and in no file."""
    async with api.signed_in(app) as (sam, sam_token):
        checking = await an_account(sam, token=sam_token)
        await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-1000,
            description="Still here",
            posted_date=WORKING_DAY,
        )
        await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-2000,
            description="Deleted",
            posted_date=WORKING_DAY,
            deleted_at=NOW,
        )

        rows = the_file_rows(await accounts_api.export_csv(sam, **NOVEMBER))

        assert the_descriptions(rows) == ["Still here"]


@pytest.mark.anyio
async def test_ACC_S51_the_file_is_a_download_named_for_the_month_it_was_asked_for(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R54`: the answer is a file a browser saves, and its name says what is in it."""
    async with api.signed_in(app) as (sam, sam_token):
        await a_household_to_export(sam, token=sam_token, database=database)

        november = await accounts_api.export_csv(sam, **NOVEMBER)
        everything = await accounts_api.export_csv(sam)

        assert november.headers["content-disposition"] == (
            'attachment; filename="transactions-2026-11.csv"'
        )
        assert everything.headers["content-disposition"] == f'attachment; filename="{PLAIN_FILE}"'
        assert november.headers["content-type"] == "text/csv; charset=utf-8"


@pytest.mark.anyio
async def test_ACC_S51_a_match_of_nothing_is_a_header_row_and_nothing_under_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R55`: a file of no rows is still a file — the header, and no data row under it."""
    async with api.signed_in(app) as (sam, sam_token):
        await an_account(sam, token=sam_token)

        answer = await accounts_api.export_csv(sam, **NOVEMBER)

        assert the_file_rows(answer) == []
        assert answer.content.decode("utf-8") == ",".join(EXPORT_COLUMNS) + "\r\n"


@pytest.mark.anyio
async def test_ACC_S52_an_exported_file_imports_back_into_an_empty_account(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S52` with `ACC-R55`, `ACC-R46`: the file is the transactions, and twice is still once.

    The exported rows carry every fact a re-import needs — an ISO date, the amount as a decimal, and
    the description as it was written, quoting and all — and the second import of the same file is
    the duplicate rule of `ACC-R46` doing its work: a row whose account, date, amount and
    description are the same has the same fingerprint, so nothing is written the second time.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking = await an_account(sam, token=sam_token, name=CHECKING)
        empty = await an_account(sam, token=sam_token, name=CARD)
        exported = [
            (-1234567, date(2026, 11, 5), "SQ *HARBOUR CYCLE"),
            (-300, date(2026, 11, 5), 'SQ *COFFEE, INC — he said "hi"'),
            (50000, date(2026, 11, 20), "Payroll"),
        ]
        for amount_minor, day, description in exported:
            await accounts_api.add_transaction(
                database,
                account_id=checking,
                amount_minor=amount_minor,
                description=description,
                payee="Harbour Cycle",
                note="Card purchase",
                posted_date=day,
            )
        written = await accounts_api.export_csv(sam, account_id=checking)

        async def imported() -> dict[str, Any]:
            """The same file into the empty account, as the report answers it (`ACC-R47`)."""
            return body_of(
                await accounts_api.import_csv(
                    sam,
                    token=sam_token,
                    account_id=empty,
                    content=written.content,
                    file_name=PLAIN_FILE,
                    date_column="posted_date",
                    description_column="description",
                    amount_column="amount",
                    payee_column="payee",
                    memo_column="note",
                    date_format="YYYY-MM-DD",
                ),
                status=201,
            )

        first = await imported()

        assert first["report"]["imported"] == 3
        assert first["report"]["duplicates"] == 0
        assert first["report"]["rejected"] == 0
        recreated = await accounts_api.transaction_rows(database, account_id=empty)
        assert {
            (row["posted_date"], row["amount_minor"], row["description"], row["payee"], row["note"])
            for row in recreated
        } == {
            (day, amount_minor, description, "Harbour Cycle", "Card purchase")
            for amount_minor, day, description in exported
        }
        assert {str(row["origin"]) for row in recreated} == {"IMPORT"}

        # The same file again: nothing new is written, and the account still holds what it held.
        second = await imported()

        assert second["report"]["imported"] == 0
        assert second["report"]["duplicates"] == 3
        assert second["report"]["rejected"] == 0
        assert len(await accounts_api.transaction_rows(database, account_id=empty)) == 3
        # The account the file was exported from is untouched by any of it.
        assert len(await accounts_api.transaction_rows(database, account_id=checking)) == 3
