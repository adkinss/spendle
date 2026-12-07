"""`ACC-S54`: the transfer suggestions read a page at a time (`ACC-R57`).

The rule is `ACC-R57` and this file holds it through the real HTTP layer over a database the real
migrations made: the read takes a page size — 10, 20, 50, 100 or 500, and 20 when none is named,
which D40 settled for every table that pages — and the page to answer with. It answers with that
page's pairs, the shape of the page and the total.
The order is the most recent pair first, ties broken by the two ids, so paging never repeats a pair
and never misses one; and every part of the answer covers exactly the accounts the viewer may read
(`ACC-R37`), which is why the second test here gives a member an account they may not see.

Nothing here is doubled: the rows are PostgreSQL's, the pairs are the domain's own rule over them,
and the page is read the way the screen reads it.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.accounts import Visibility
from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

#: The instant these tests call now, as slice 2.4's tests do.
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
#: `ACC-S54`'s own numbers: 120 pairs, fifty to a page, so the third page holds the last twenty.
PAIRS = 120
PAGE = 50
#: `ACC-S58`'s own numbers: forty pairs, twenty to a page, so its two pages hold them all (D38).
FORTY = 40
TWENTY = 20
#: The day the newest pair sits on; the pairs run backwards from it, so "newest first" is a fact the
#: arrangement decides rather than a fact about the ids.
NEWEST = date(2026, 11, 30)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def app(database: TestDatabase) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database, clock=FixedClock(NOW))


async def a_place_for_a_transfer(
    client: httpx.AsyncClient, *, token: str | None
) -> tuple[str, str]:
    """A checking account and a credit card: two accounts, so money may move between them."""
    checking = await accounts_api.create_account(
        client, token=token, name="Everyday Checking", type="CHECKING"
    )
    card = await accounts_api.create_account(
        client, token=token, name="Rewards Card", type="CREDIT_CARD"
    )
    assert checking.status_code == 201, checking.text
    assert card.status_code == 201, card.text
    return str(checking.json()["account"]["id"]), str(card.json()["account"]["id"])


async def a_suggestible_pair(
    database: TestDatabase, *, first: str, second: str, index: int
) -> frozenset[str]:
    """One pair `ACC-R30` finds, with a day and an amount of its own.

    The amount belongs to the pair, so no pair can match another pair's rows by accident: pair *n*'s
    two amounts are the exact opposites of each other and of nothing else. The day moves with the
    index, so which pair is the most recent is the arrangement's decision rather than the ids'.
    """
    day = NEWEST - timedelta(days=index)
    out = await accounts_api.add_transaction(
        database, account_id=first, amount_minor=-(100_000 + index), posted_date=day
    )
    back = await accounts_api.add_transaction(
        database, account_id=second, amount_minor=100_000 + index, posted_date=day
    )
    return frozenset({out, back})


def the_pairs(answer: httpx.Response) -> list[frozenset[str]]:
    """The pairs one answer carries, in the order it carries them (`ACC-R57`)."""
    return [
        frozenset({one["transaction_a"]["id"], one["transaction_b"]["id"]})
        for one in answer.json()["suggestions"]
    ]


async def read_page(client: httpx.AsyncClient, page: int) -> httpx.Response:
    """One page of the suggestions at `ACC-S54`'s size, read as a screen reads it (`ACC-R57`).

    The status is checked here rather than in every test, so a read that breaks says so where it
    broke instead of turning into a `KeyError` on the answer it did not get.
    """
    answer = await client.get(
        accounts_api.TRANSFER_SUGGESTIONS_PATH, params={"page": page, "per_page": PAGE}
    )
    assert answer.status_code == 200, answer.text
    return answer


async def read_at(client: httpx.AsyncClient, *, page: int, per_page: int) -> httpx.Response:
    """One page of the suggestions at a size the caller names (`ACC-S58`'s twenty).

    `read_page` above is `ACC-S54`'s fifty; a test that reads at another size reads through here,
    with the status checked in the same one place, so a read that broke says so where it broke.
    """
    answer = await accounts_api.read_transfer_suggestions(client, page=page, per_page=per_page)
    assert answer.status_code == 200, answer.text
    return answer


async def a_private_account(client: httpx.AsyncClient, *, token: str | None, name: str) -> str:
    """A private account of its owner's, which no other member may read (`ACC-R04`, `ACC-R09`)."""
    made = await accounts_api.create_account(
        client,
        token=token,
        name=name,
        type="CHECKING",
        visibility=Visibility.PRIVATE.value,
    )
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


@pytest.mark.anyio
async def test_ACC_S54_a_read_is_a_page_and_the_pages_hold_every_pair_once(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S54`, `ACC-R57`: 120 pairs, fifty a page, newest first, none repeated and none missed.

    The three readings below are the 120 pairs in one order cut into pages, which is what paging
    with a stable order means: the first page is the most recent fifty, the second the next fifty,
    and the third what is left. Had a pair repeated or gone missing, one of the three would not
    match the arrangement this test made.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking, card = await a_place_for_a_transfer(sam, token=sam_token)
        expected = [
            await a_suggestible_pair(database, first=checking, second=card, index=index)
            for index in range(PAIRS)
        ]

        first = await read_page(sam, 1)
        assert first.json()["total_count"] == PAIRS
        assert first.json()["page"] == {"number": 1, "per_page": PAGE, "rows": PAGE, "pages": 3}
        assert the_pairs(first) == expected[:PAGE], "the newest fifty, the most recent pair first"

        second = await read_page(sam, 2)
        assert second.json()["page"] == {"number": 2, "per_page": PAGE, "rows": PAGE, "pages": 3}
        assert the_pairs(second) == expected[PAGE : 2 * PAGE], "the next fifty, in the same order"

        third = await read_page(sam, 3)
        assert third.json()["page"] == {
            "number": 3,
            "per_page": PAGE,
            "rows": PAIRS - 2 * PAGE,
            "pages": 3,
        }
        assert the_pairs(third) == expected[2 * PAGE :], "the last twenty, and nothing repeated"

        # Nothing was linked by any of it: `ACC-R30`'s suggestion is a read and never a write.
        assert await accounts_api.transfer_link_rows(database) == []


@pytest.mark.anyio
async def test_ACC_S54_a_pair_in_an_account_the_viewer_may_not_read_is_in_no_page(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S54`, `ACC-R57`, `ACC-R37`: a pair behind a private account is in no page and no total.

    One of the three pairs in this household has a leg in an account only its owner may read, so the
    member who may not read that account is offered two pairs and told the total is two. The pair is
    in no page, which is `ACC-R11` kept through a count: a total that included it would say the
    account exists.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking, card = await a_place_for_a_transfer(sam, token=sam_token)
        mine = await a_private_account(sam, token=sam_token, name="Sam's Own Savings")
        shared = [
            await a_suggestible_pair(database, first=checking, second=card, index=index)
            for index in range(2)
        ]
        hidden = await a_suggestible_pair(database, first=card, second=mine, index=99)

        sam_sees = await read_page(sam, 1)
        assert sam_sees.json()["total_count"] == 3, "the owner reads their own private account"
        assert set(the_pairs(sam_sees)) == {*shared, hidden}

        await identity.add_member(database, login_name="vera", created_at=NOW, role=Role.MEMBER)

        async with api.joined(app, login_name="vera") as (vera, _vera_token):
            vera_sees = await read_page(vera, 1)

        assert vera_sees.json()["total_count"] == 2, "the private account's pair is not hers to see"
        assert set(the_pairs(vera_sees)) == set(shared)
        assert hidden not in the_pairs(vera_sees)


@pytest.mark.anyio
async def test_ACC_S58_twenty_a_page_is_offered_and_cuts_the_list_in_two(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S58`, `ACC-R57`: 40 pairs read twenty at a time are two pages, none repeated or missed.

    Twenty joined the offered sizes by
    `docs/amendments/002-accounts-transactions-transfer-suggestions-page-size-20.md` (D38), so what
    must be true of it is what is true of the fifty: the read takes it, names it back in
    `page.per_page`, and cuts the same ordered list at it.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking, card = await a_place_for_a_transfer(sam, token=sam_token)
        expected = [
            await a_suggestible_pair(database, first=checking, second=card, index=index)
            for index in range(FORTY)
        ]

        first = await read_at(sam, page=1, per_page=TWENTY)
        assert first.json()["total_count"] == FORTY
        assert first.json()["page"] == {
            "number": 1,
            "per_page": TWENTY,
            "rows": TWENTY,
            "pages": 2,
        }
        assert the_pairs(first) == expected[:TWENTY], "the newest twenty, most recent pair first"

        second = await read_at(sam, page=2, per_page=TWENTY)
        assert second.json()["page"] == {
            "number": 2,
            "per_page": TWENTY,
            "rows": TWENTY,
            "pages": 2,
        }
        assert the_pairs(second) == expected[TWENTY:], "the other twenty, in the same order"

        # Between them the two pages are the whole list once: that is what the stable order buys.
        assert {*the_pairs(first), *the_pairs(second)} == set(expected)

        # And nothing was linked by any of it (`ACC-R30`: a suggestion is read, never written).
        assert await accounts_api.transfer_link_rows(database) == []


@pytest.mark.anyio
async def test_ACC_S58_a_size_the_suggestions_do_not_offer_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S58`, `ACC-R57`: twenty-five is outside the five, so the read refuses it and says so.

    Twenty joined the offered sizes rather than replacing anything. The refusal still names every
    size the read does take — the twenty among them — and the size that was asked for, which is what
    lets a client fix the request without a second round trip.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking, card = await a_place_for_a_transfer(sam, token=sam_token)
        await a_suggestible_pair(database, first=checking, second=card, index=0)

        refused = await accounts_api.read_transfer_suggestions(sam, per_page=25)

        assert refused.status_code == 422, refused.text
        error = refused.json()["error"]
        assert error["code"] == "unknown_page_size"
        assert "10, 20, 50, 100 or 500" in error["message"], refused.text
        assert "not at 25" in error["message"], refused.text
        assert "suggestions" not in refused.json(), "nothing is answered at another size"
