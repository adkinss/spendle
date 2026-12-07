"""The queue read a page at a time and narrowed: `CAT-S32`, `CAT-S33` (`CAT-R38`, `CAT-R39`).

`CAT-R24` says what the queue holds, in what order and over which accounts; what is new here is the
window on it and the narrowings: the read takes a page size — 10, 20, 50, 100 or 500, and 20 when
none is named — and the page to answer with, answers that page's rows beside the shape of the page
and the total the narrowing holds, and reports `CAT-R26`'s count over the *whole* scope unchanged by
either. Everything is held through the real HTTP layer over a database the real migrations made, the
way `tests/integration/accounts/test_transaction_list.py` holds `ACC-R35` to `ACC-R38`.

Two decisions are `CAT-R38`'s and `CAT-R39`'s rather than a reading of them, and each is in the
amendment's note (`docs/amendments/004-categories-the-review-queue-at-scale.md`, D39):

- **The count is the scope's and the total is the narrowing's.** They are two different questions —
  how much work is left in the queue, and how many rows the member is looking through — and a
  narrowed queue that holds nothing is a page of no rows with the count still whole (`SPD-R25`).
- **A page past the end is answered, not refused.** It holds nothing and still says what the
  narrowing holds, exactly as the list's own pages do: the list moved under the reader, and that is
  not a request that cannot be obeyed.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.accounts import Visibility
from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, categories, identity
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
#: The day the newest of these rows is posted on; the rows below it are older, one day each.
NEWEST_DAY = date(2026, 11, 30)
CHECKING = "Everyday Checking"
#: `CAT-S33`'s four rows of twelve: the ones a member's own text search is about.
MADRONES = "MADRONES 4021"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def app(database: TestDatabase) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database)


def body_of(answer: httpx.Response, *, status: int = 200) -> dict[str, Any]:
    """A body, with the response's own text as the failure if the status is not the one asked."""
    assert answer.status_code == status, answer.text
    return dict(answer.json())


async def an_account(client: httpx.AsyncClient, *, token: str | None, name: str = CHECKING) -> str:
    """A manual account made through the route, by its id (`ACC-S01`)."""
    made = await accounts_api.create_account(client, token=token, name=name)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def a_waiting_row(
    database: TestDatabase,
    *,
    account_id: str,
    number: int,
    description: str | None = None,
) -> str:
    """One transaction waiting for a category, written straight to the schema (`CAT-R24`).

    The rows are told apart by their posted dates — one day each, newest first — so the queue's own
    order is a fact a reader can see rather than a tie the id settles: row nought is the newest, and
    every row below it is a day older, which is why the nth row of the queue is the nth one made.
    """
    return await accounts_api.add_transaction(
        database,
        account_id=account_id,
        amount_minor=-100 - number,
        description=description or f"Row {number}",
        posted_date=NEWEST_DAY - timedelta(days=number),
        created_at=NOW,
    )


async def a_private_account_of_another_member(database: TestDatabase) -> str:
    """An account this test's member may not read, for a waiting row to lie in (`ACC-R11`)."""
    household = await identity.the_household(database)
    alex = await identity.add_member(database, login_name="alex", created_at=NOW, role=Role.MEMBER)
    return await accounts_api.add_account(
        database,
        household_id=str(household["id"]),
        owner_member_id=alex,
        name="Alex's Own",
        visibility=Visibility.PRIVATE,
    )


@pytest.mark.anyio
async def test_CAT_S32_the_queue_is_read_a_page_at_a_time(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S32`, `CAT-R38` with `CAT-R24`: three pages of 120 rows, none repeated and none missed.

    The first page is the fifty newest rows, the second the fifty below them, and the total is 120
    on every page: `CAT-R38`'s total is what the read holds rather than what a page holds, and
    `CAT-R26`'s count is the same 120 because every row here waits. A waiting row that lies in an
    account this member may not read is in no page and in no total, which is `CAT-R24`'s scope said
    of a page.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        written = [
            await a_waiting_row(database, account_id=account_id, number=number)
            for number in range(120)
        ]
        unreadable = await a_private_account_of_another_member(database)
        await a_waiting_row(database, account_id=unreadable, number=0, description="Not mine")

        first = body_of(await categories.read_review_queue(sam, per_page=50, page=1))
        second = body_of(await categories.read_review_queue(sam, per_page=50, page=2))
        third = body_of(await categories.read_review_queue(sam, per_page=50, page=3))
        past = body_of(await categories.read_review_queue(sam, per_page=50, page=4))

    assert [page["total_count"] for page in (first, second, third)] == [120, 120, 120]
    assert [page["count"] for page in (first, second, third)] == [120, 120, 120]
    assert [len(page["transactions"]) for page in (first, second, third)] == [50, 50, 20]
    assert [page["page"] for page in (first, second, third)] == [
        {"number": 1, "per_page": 50, "rows": 50, "pages": 3},
        {"number": 2, "per_page": 50, "rows": 50, "pages": 3},
        {"number": 3, "per_page": 50, "rows": 20, "pages": 3},
    ]
    # The first page is the fifty newest, in `CAT-R24`'s order, which is the order they were made.
    assert [one["id"] for one in first["transactions"]] == written[:50]
    assert [one["id"] for one in second["transactions"]] == written[50:100]
    # No row of the 120 is repeated, none is missed, and the row of the account the member may not
    # read is in none of them.
    seen = [one["id"] for page in (first, second, third) for one in page["transactions"]]
    assert len(set(seen)) == 120
    assert set(seen) == set(written)
    # A page past the end is answered with no rows rather than refused, and still says the total.
    assert past["transactions"] == []
    assert past["total_count"] == 120
    assert past["count"] == 120


@pytest.mark.anyio
async def test_CAT_S33_the_queue_is_narrowed_and_the_count_is_still_the_whole_queue(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S33`, `CAT-R39` with `CAT-R26`: the text, and a narrowing that holds nothing.

    Four of twelve rows say "Madrones": narrowing by that text answers the four and nothing else,
    the page's shape is the four's, and the count is still twelve — the queue, not the narrowing.
    A text nothing holds answers no rows and still reports the twelve, which is `SPD-R25`: the
    member is told nothing matches what was asked for, not that the queue is empty.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        rows = [
            await a_waiting_row(
                database,
                account_id=account_id,
                number=number,
                description=f"{MADRONES} #{number}" if number < 4 else f"Row {number}",
            )
            for number in range(12)
        ]

        narrowed = body_of(await categories.read_review_queue(sam, text="Madrones"))
        nothing = body_of(await categories.read_review_queue(sam, text="NO SUCH MERCHANT"))

    assert [one["id"] for one in narrowed["transactions"]] == rows[:4]
    assert narrowed["count"] == 12
    assert narrowed["total_count"] == 4
    assert narrowed["page"] == {"number": 1, "per_page": 20, "rows": 4, "pages": 1}
    # Nothing matched is a page of no rows, and the queue is not reported as empty.
    assert nothing["transactions"] == []
    assert nothing["count"] == 12
    assert nothing["total_count"] == 0
    assert nothing["page"] == {"number": 1, "per_page": 20, "rows": 0, "pages": 0}
