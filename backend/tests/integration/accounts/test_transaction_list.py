"""The list, its filters, its paging and the month it adds up to: `ACC-S32` to `S36`.

The rules are `ACC-R35` to `ACC-R38`, held through the real HTTP layer over a database the real
migrations made: one order and a page size, six filters that stand together with a count over every
page, a viewer's rows and figures covering exactly the accounts they may see, a month's income and
spending summed from the rows themselves, and the month boundary drawn where the household is.

Three things in this file are decisions rather than quotations, and each is in the slice's note:

- **A range is not a month, so its list has no month total.** `ACC-R38`'s total is a month's, and a
  request that names an explicit range has not named one: the body says `month: null` rather than
  choosing a month for the client. A request that names no date at all totals the household's own
  current month, which is the dashboard's default (`DSH-R01`).
- **The filter by an account the viewer may not see is refused, not answered with nothing.** The
  account is read the way every other read reads one, so `ACC-R12`'s "as if it did not exist" holds
  for a filter exactly as it holds for a route: the answer is `404 account_not_found`.
- **The row facts do not say whether a row is split.** `ACC-R18` lists a transaction's facts and a
  split is not among them — the parts are read by `GET /api/transactions/{id}/splits` — so the list
  sends the row's own facts: a screen that wants "Split · 2" reads the parts of the rows it shows.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.listing import NO_CATEGORY
from spendle.accounts.domain.transactions import Origin
from spendle.shared.domain.timezone import to_local
from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, categories, identity
from tests.support import tags as tags_api
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: `ACC-S36`'s household: the zone every month boundary here is drawn in (`SPD-R06`, `SPD-R07`).
HOUSEHOLD_ZONE = "America/New_York"
#: The one day these tests put their rows on, so a page is a list rather than a sort.
WORKING_DAY = date(2026, 11, 5)
#: `ACC-S33`'s three categories. A category id is a UUID, because that is the column (`004` owns the
#: rows themselves, and this slice only filters by what a row carries).
FOOD = "3b1f0c6a-6f3a-4c9a-9d5e-2b1f4a7c8e10"
TRAVEL = "7c2d4a8b-1e5f-4a6b-8c9d-0e1f2a3b4c5d"
HOME = "9d3e5b7c-2f4a-4b6c-8d0e-1f2a3b4c5d6e"
#: The two accounts `ACC-S33` filters between.
CHECKING = "Everyday Checking"
CARD = "Rewards Card"
#: A tag id no tag holds, shaped like one the application mints (`SPD-R05`), so a filter naming it
#: matches nothing rather than giving the database an id it refuses.
NO_SUCH_TAG = "00000000-0000-4000-8000-000000000000"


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


async def a_total(client: httpx.AsyncClient, **asked: str | int) -> int:
    """The count of matches a list answers with (`ACC-R36`)."""
    return int(body_of(await accounts_api.read_transaction_list(client, **asked))["total_count"])


@pytest.mark.anyio
async def test_ACC_S32_fifty_rows_on_one_day_page_twenty_twenty_ten(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S32` with `ACC-R35`: three pages, no row twice and none missing.

    The fifty rows share one posted date *and* one creation time, which is the state the rule is
    about: the order has to settle them by something, and it settles them by the id, so the three
    pages are the same three however many times they are read.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        for number in range(50):
            await accounts_api.add_transaction(
                database,
                account_id=account_id,
                amount_minor=-100 - number,
                description=f"Row {number}",
                posted_date=date(2026, 11, 20),
                created_at=NOW,
            )
        stored = {str(row["id"]) for row in await accounts_api.transaction_rows(database)}

        pages = [
            body_of(await accounts_api.read_transaction_list(sam, month="2026-11", page=number))
            for number in (1, 2, 3)
        ]
        seen = [row["id"] for page in pages for row in page["transactions"]]

        assert [len(page["transactions"]) for page in pages] == [20, 20, 10]
        assert [page["total_count"] for page in pages] == [50, 50, 50]
        assert [page["page"] for page in pages] == [
            {"number": 1, "per_page": 20, "rows": 20, "pages": 3},
            {"number": 2, "per_page": 20, "rows": 20, "pages": 3},
            {"number": 3, "per_page": 20, "rows": 10, "pages": 3},
        ]
        # No row twice and none missing, and the order within the day is the id descending — the
        # last word of `ACC-R35`'s order, which is what makes the pages stable.
        assert len(set(seen)) == 50
        assert set(seen) == stored
        assert seen == sorted(stored, reverse=True)

        # The page after the last one is not refused: it holds nothing and says how many match.
        past = body_of(await accounts_api.read_transaction_list(sam, month="2026-11", page=4))
        assert past["transactions"] == []
        assert past["total_count"] == 50


async def a_list_to_filter(
    client: httpx.AsyncClient, *, token: str | None, database: TestDatabase
) -> tuple[str, str, str]:
    """`ACC-S33`'s rows, written straight to the schema, the two accounts' ids, and a tag's.

    Thirty-two rows, chosen so that every filter has something of its own to find: twenty-five a
    text search for "coffee" finds by their description and their payee, one it finds only by its
    note, three by another category, two in the other account, and one by its source. Five of the
    twenty-five carry the tag "Takeout", which is the seventh filter this scenario names
    (`TAG-R22`).
    """
    checking = await an_account(client, token=token, name=CHECKING)
    card = await an_account(client, token=token, name=CARD)
    await categories.label_categories(database, (FOOD, "Food"), (TRAVEL, "Travel"), (HOME, "Home"))
    takeout = await tags_api.add_tag(
        database, household_id=await tags_api.household_of(database), name="Takeout"
    )
    coffee = []
    for number in range(25):
        coffee.append(
            await accounts_api.add_transaction(
                database,
                account_id=checking,
                amount_minor=-1000 - number,
                description=f"Coffee shop {number}",
                payee="Coffee Co",
                category_id=FOOD,
                posted_date=WORKING_DAY,
            )
        )
    await tags_api.carried_by(database, tag_id=takeout, transaction_ids=coffee[:5])
    for number in range(3):
        await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-5000,
            description=f"Fuel stop {number}",
            category_id=TRAVEL,
            posted_date=WORKING_DAY,
        )
    await accounts_api.add_transaction(
        database,
        account_id=checking,
        amount_minor=-300,
        description="Card payment",
        note="coffee with Alex",
        posted_date=WORKING_DAY,
        origin=Origin.IMPORT,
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
    return checking, card, takeout


@pytest.mark.anyio
async def test_ACC_S33_each_filter_narrows_and_the_count_covers_every_page(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S33` with `ACC-R36`: every filter narrows the same list, they combine, and the count is
    the count of matches over every page rather than of the rows on the one in hand.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking, card, takeout = await a_list_to_filter(sam, token=sam_token, database=database)
        november = {"month": "2026-11"}

        # Every filter on its own, over the same thirty-two rows.
        assert await a_total(sam, **november) == 32
        assert await a_total(sam, **november, account_id=checking) == 30
        assert await a_total(sam, **november, account_id=card) == 2
        assert await a_total(sam, **november, category_id=FOOD) == 25
        assert await a_total(sam, **november, category_id=NO_CATEGORY) == 2
        assert await a_total(sam, **november, text="coffee") == 28
        assert await a_total(sam, **november, amount_from="-10.24", amount_to="-10.00") == 25
        assert await a_total(sam, **november, origin="IMPORT") == 1
        # `TAG-R22`: the tag narrows the list as every other filter does, and a tag no row carries
        # answers with nothing rather than with everything.
        assert await a_total(sam, **november, tag_id=takeout) == 5
        assert await a_total(sam, **november, tag_id=NO_SUCH_TAG) == 0

        # They combine, and each step below is one filter added to the one before it: 32 → 30 → 26
        # → 25 is one list being narrowed, not four separate answers that happened to agree.
        assert await a_total(sam, **november, account_id=checking) == 30
        assert await a_total(sam, **november, account_id=checking, text="coffee") == 26
        combined = {"account_id": checking, "category_id": FOOD, "text": "coffee"}
        assert await a_total(sam, **november, **combined) == 25
        assert await a_total(sam, **november, **combined, tag_id=takeout) == 5

        # Twenty-five matches are two pages, and the count is twenty-five on both of them: what the
        # response reports is the whole match, which is the half of `ACC-R36` a page cannot show.
        pages = [
            body_of(await accounts_api.read_transaction_list(sam, **november, **combined, page=n))
            for n in (1, 2)
        ]
        matched = [row["id"] for page in pages for row in page["transactions"]]

        assert [len(page["transactions"]) for page in pages] == [20, 5]
        assert [page["total_count"] for page in pages] == [25, 25]
        assert [page["page"]["pages"] for page in pages] == [2, 2]
        assert len(set(matched)) == 25
        # The one row the text filter found only by its note is out, and so are the three of another
        # category and the two of the other account: the filters are standing together.
        assert {row["description"] for page in pages for row in page["transactions"]} == {
            f"Coffee shop {number}" for number in range(25)
        }


@pytest.mark.anyio
async def test_TAG_S25_the_list_is_narrowed_by_one_tag(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`TAG-S25` with `TAG-R22` and `ACC-R36`: one tag narrows the list to the rows carrying it.

    The scenario's second half — the tags a filter offers follow the chosen category — is the
    screen's, because the choices are drawn from the set the household reads whole (`GET /api/tags`)
    and narrowed where a category is chosen; it is proved in
    `frontend/src/features/accounts/TransactionsScreen.test.tsx`.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking = await an_account(sam, token=sam_token)
        await categories.label_categories(database, (FOOD, "Food"))
        household = await tags_api.household_of(database)
        horse = await tags_api.add_tag(database, household_id=household, name="Horse")
        takeout = await tags_api.add_tag(
            database, household_id=household, name="Takeout", category_id=FOOD
        )
        carrying_takeout = [
            await accounts_api.add_transaction(
                database,
                account_id=checking,
                amount_minor=-100 - number,
                description=f"Takeout {number}",
                category_id=FOOD,
                posted_date=WORKING_DAY,
            )
            for number in range(3)
        ]
        carrying_horse = [
            await accounts_api.add_transaction(
                database,
                account_id=checking,
                amount_minor=-200 - number,
                description=f"Groceries {number}",
                posted_date=WORKING_DAY,
            )
            for number in range(2)
        ]
        await tags_api.carried_by(database, tag_id=takeout, transaction_ids=carrying_takeout)
        await tags_api.carried_by(database, tag_id=horse, transaction_ids=carrying_horse)

        november = {"month": "2026-11"}
        assert await a_total(sam, **november) == 5
        assert await a_total(sam, **november, tag_id=takeout) == 3
        assert await a_total(sam, **november, tag_id=horse) == 2

        # The rows the tag names are the rows answered, and the two carrying "Horse" are not in it.
        page = body_of(await accounts_api.read_transaction_list(sam, **november, tag_id=takeout))
        assert {row["id"] for row in page["transactions"]} == set(carrying_takeout)
        assert page["total_count"] == 3


@pytest.mark.anyio
async def test_ACC_S34_a_member_who_may_see_one_of_two_accounts_sees_only_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S34` with `ACC-R37`: every row and figure covers exactly what the viewer may see."""
    async with api.signed_in(app) as (sam, sam_token):
        shared = await an_account(sam, token=sam_token, name=CHECKING)
        private = await accounts_api.create_account(
            sam, token=sam_token, name="Rainy Day", visibility="PRIVATE"
        )
        assert private.status_code == 201, private.text
        private_id = str(private.json()["account"]["id"])
        for number in range(3):
            await accounts_api.add_transaction(
                database,
                account_id=shared,
                amount_minor=-1000 - number,
                description=f"Shared row {number}",
                posted_date=WORKING_DAY,
            )
        for number in range(2):
            await accounts_api.add_transaction(
                database,
                account_id=private_id,
                amount_minor=90000 + number,
                description=f"Sam's own row {number}",
                posted_date=WORKING_DAY,
            )
        await identity.add_member(database, login_name="alex", created_at=NOW)

        async with api.joined(app, login_name="alex") as (alex, _token):
            answer = await accounts_api.read_transaction_list(alex)
            body = body_of(answer)

            assert body["total_count"] == 3
            assert {row["account_id"] for row in body["transactions"]} == {shared}
            assert {row["description"] for row in body["transactions"]} == {
                f"Shared row {number}" for number in range(3)
            }
            # No filter named a date, so the body totals the household's own current month
            # (`ACC-R38` with `DSH-R01`), and the total covers the same three rows.
            assert body["month"]["month"] == "2026-11"
            assert body["month"]["counted"] == 3
            assert body["month"]["spending_minor"] == -1000 - 1001 - 1002
            assert body["month"]["income_minor"] == 0
            # `ACC-R09`, `ACC-R11`: the private account is nothing to alex, and nothing in the
            # answer names it — not its id, not its name, not its rows.
            assert private_id not in answer.text
            assert "Rainy Day" not in answer.text

            # A filter that names an account the viewer may not see is answered as if it were not
            # there (`ACC-R12`), which is the same refusal the account's own route gives.
            refused = await accounts_api.read_transaction_list(alex, account_id=private_id)
            assert refused.status_code == 404
            assert refused.json()["error"]["code"] == "account_not_found"


@pytest.mark.anyio
async def test_ACC_S35_the_month_total_is_the_month_s_own_sum_and_the_month_route_agrees(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S35` with `ACC-R38`, `ACC-R23`, `ACC-R28`: the list's month total is the month's rows.

    The figure is read twice — off the list and off the month route the dashboard reads — and
    checked a third time against the stored rows themselves, added up in the test as minor units. A
    flagged row and both halves of a linked transfer are in the list and out of the figure, and a
    deleted row is in neither: `ACC-R20`, `ACC-R23` and `ACC-R28` in one month.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking = await an_account(sam, token=sam_token, name=CHECKING)
        card = await an_account(sam, token=sam_token, name=CARD)
        income = await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=62000,
            description="Payroll",
            posted_date=date(2026, 11, 3),
            origin=Origin.SYNC,
        )
        spending = await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-46267,
            description="Groceries",
            posted_date=date(2026, 11, 4),
        )
        flagged = await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-20000,
            description="Cash withdrawal",
            posted_date=date(2026, 11, 5),
            excluded_from_reports=True,
        )
        gone = await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-999,
            description="Deleted row",
            posted_date=date(2026, 11, 6),
            deleted_at=NOW,
        )
        out_of_checking = await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-5000,
            description="Payment",
            posted_date=date(2026, 11, 3),
        )
        into_the_card = await accounts_api.add_transaction(
            database,
            account_id=card,
            amount_minor=5000,
            description="Payment",
            posted_date=date(2026, 11, 5),
        )
        await accounts_api.link_transfer(
            database, transaction_a_id=out_of_checking, transaction_b_id=into_the_card
        )
        await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-700,
            description="An October row",
            posted_date=date(2026, 10, 20),
        )

        listed = body_of(await accounts_api.read_transaction_list(sam, month="2026-11"))
        total = listed["month"]
        month = body_of(await accounts_api.read_month(sam, "2026-11"))["month"]

        # `ACC-S35`'s second half: the same figure, from the month endpoint the dashboard reads.
        assert total == month
        assert total["month"] == "2026-11"
        assert total["time_zone"] == HOUSEHOLD_ZONE
        assert total["counted"] == 2
        assert total["income_minor"] == 62000
        assert total["spending_minor"] == -46267
        assert total["net_minor"] == 15733

        # `ACC-R38`'s first half, the rows' own way: the month's stored rows, added up as minor
        # units by this test out of the schema, are the figure the answer carries.
        held = [
            row
            for row in await accounts_api.transaction_rows(database)
            if row["posted_date"].month == 11
        ]
        counted = [
            row
            for row in held
            if row["deleted_at"] is None
            and not row["excluded_from_reports"]
            and str(row["id"]) not in {out_of_checking, into_the_card}
        ]
        assert sum(row["amount_minor"] for row in counted if row["amount_minor"] > 0) == 62000
        assert sum(row["amount_minor"] for row in counted if row["amount_minor"] < 0) == -46267

        # The three rows the figures leave out are in the list or out of it exactly as `ACC-R20`,
        # `ACC-R23` and `ACC-R28` say: the flagged row and both ends of the transfer stay, the
        # deleted row is gone.
        listed_ids = {row["id"] for row in listed["transactions"]}
        assert {income, spending, flagged, out_of_checking, into_the_card} <= listed_ids
        assert gone not in listed_ids
        assert listed["total_count"] == 5


@pytest.mark.anyio
async def test_ACC_S36_the_month_boundary_is_the_household_s_own(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S36` with `ACC-R36`, `ACC-R38`, `SPD-R06`: November is the household's own November.

    The household is `America/New_York`, so a source's late-night instant is the day before here:
    the row the source reported at 03:00 UTC on 1 December is stored as 30 November and is in
    November, which is the conversion phase 3's sync does and the boundary this list is read at.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking = await an_account(sam, token=sam_token)
        last_of_november = await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-2500,
            description="Late November",
            posted_date=date(2026, 11, 30),
        )
        first_of_december = await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-1500,
            description="First of December",
            posted_date=date(2026, 12, 1),
        )
        reported_at = datetime(2026, 12, 1, 3, 0, tzinfo=UTC)
        assert to_local(reported_at, HOUSEHOLD_ZONE).date() == date(2026, 11, 30)
        synced = await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-900,
            description="Reported at 03:00 UTC",
            posted_date=to_local(reported_at, HOUSEHOLD_ZONE).date(),
            origin=Origin.SYNC,
            source_id="northfield-1",
        )

        november = body_of(await accounts_api.read_transaction_list(sam, month="2026-11"))
        december = body_of(await accounts_api.read_transaction_list(sam, month="2026-12"))
        november_month = body_of(await accounts_api.read_month(sam, "2026-11"))["month"]

        assert {row["id"] for row in november["transactions"]} == {last_of_november, synced}
        assert november["total_count"] == 2
        assert november_month["counted"] == 2
        assert november_month["spending_minor"] == -2500 - 900
        assert [row["id"] for row in december["transactions"]] == [first_of_december]
        assert december["month"]["counted"] == 1


@pytest.mark.anyio
async def test_ACC_R13_a_viewer_reads_the_list_and_the_month(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R13` with `IDN-R50`: both routes are reads, so a Viewer is refused neither."""
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        await accounts_api.add_transaction(
            database,
            account_id=account_id,
            amount_minor=-1234,
            description="Coffee",
            posted_date=WORKING_DAY,
        )
        await identity.add_member(database, login_name="val", created_at=NOW, role=Role.VIEWER)

        async with api.joined(app, login_name="val") as (val, _token):
            listed = body_of(await accounts_api.read_transaction_list(val, month="2026-11"))
            month = body_of(await accounts_api.read_month(val, "2026-11"))

            assert listed["total_count"] == 1
            assert month["month"]["counted"] == 1
            assert month["month"]["spending_minor"] == -1234


@pytest.mark.anyio
async def test_ACC_S57_the_list_is_read_at_the_size_the_member_chose(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S57` with `ACC-R35`: the size is a request's now, and twenty is still what none gets.

    Three things are read here. The same five sizes are answered, so a hundred rows a page is two
    pages with none repeated and none missing. A request that names no size is answered twenty at a
    time, exactly as it was before the size became a request's — which is what keeps `ACC-S32` true
    as written. And a size the list does not offer is refused with its reason rather than quietly
    answered at another size, because the wrong page is worse than a refusal.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        for number in range(120):
            await accounts_api.add_transaction(
                database,
                account_id=account_id,
                amount_minor=-100 - number,
                description=f"Row {number}",
                posted_date=WORKING_DAY,
                created_at=NOW,
            )
        stored = {str(row["id"]) for row in await accounts_api.transaction_rows(database)}

        first = body_of(await accounts_api.read_transaction_list(sam, per_page=100, page=1))
        second = body_of(await accounts_api.read_transaction_list(sam, per_page=100, page=2))

        assert [len(first["transactions"]), len(second["transactions"])] == [100, 20]
        assert first["page"] == {"number": 1, "per_page": 100, "rows": 100, "pages": 2}
        assert second["page"] == {"number": 2, "per_page": 100, "rows": 20, "pages": 2}
        assert first["total_count"] == 120
        assert second["total_count"] == 120
        seen = [row["id"] for row in first["transactions"] + second["transactions"]]
        assert len(set(seen)) == 120
        assert set(seen) == stored

        # A request that names no size is answered twenty at a time, as it always was.
        unnamed = body_of(await accounts_api.read_transaction_list(sam, month="2026-11"))
        assert unnamed["page"]["per_page"] == 20
        assert len(unnamed["transactions"]) == 20
        assert unnamed["page"]["pages"] == 6

        # A size outside the five is a request that cannot be obeyed, not a smaller or larger page.
        refused = await accounts_api.read_transaction_list(sam, per_page=25)
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "unknown_page_size"

        # The file is of every match rather than of the hundred rows in hand (`ACC-R54`).
        exported = await accounts_api.export_csv(sam, per_page=100)
        assert exported.status_code == 200, exported.text
        assert len(exported.text.strip().splitlines()) == 121
