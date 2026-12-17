"""What feeds an account, through the route: `SYN-R63` and `SYN-S65` (slice 27.8d).

The same two fakes as `test_one_feed.py`, over real sockets, and the household's accounts are the
real rows. The feed is moved by the route that moves it and synced by the route that syncs it, so
the answer is read from what those acts wrote, never from a double.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import UTC, date, datetime

import httpx
import pytest

from spendle.shared.domain.viewer import Role
from tests.integration.sync.test_one_feed import (
    a_plaid_connection,
    a_simplefin_feed,
    a_stored_row,
    both_services,
    move_feed,
)
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.plaid import enter_plaid_keys
from tests.support.plaid_fake import FakePlaid, page, transaction
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now."""
    return FixedClock(NOW)


@pytest.fixture
def plaid() -> Iterator[FakePlaid]:
    """One Plaid fake whose first page holds three rows, two of them dated before the switch."""
    rows = [
        transaction("P-1", amount=5.00, date="2026-11-29"),
        transaction("P-2", amount=6.00, date="2026-11-30"),
        transaction("P-3", amount=7.00, date="2026-12-01"),
    ]
    with FakePlaid(pages=[page(added=rows)]) as running:
        yield running


async def read_feed(client: httpx.AsyncClient, account_id: str) -> httpx.Response:
    """`GET /api/accounts/{id}/feed`: what feeds the account (`SYN-R63`)."""
    return await client.get(f"/api/accounts/{account_id}/feed")


@pytest.mark.anyio
async def test_SYN_S65_a_member_reads_the_feed_a_move_left_and_what_it_skipped(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`SYN-S65`, `SYN-R63`: both connections, the date and the count, read by a member."""
    app = both_services(database, clock, plaid)
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, token):
            assert (await enter_plaid_keys(sam, token=token)).status_code == 200
            simplefin_id, simplefin_reported, account_id = await a_simplefin_feed(
                sam, database, token=token, bank=bank, name="Joint Checking"
            )
            await a_stored_row(
                database, account_id=account_id, posted=date(2026, 11, 30), source_id="x"
            )
            plaid_id, plaid_reported = await a_plaid_connection(sam, token=token)
            fed_by_simplefin = (await read_feed(sam, account_id)).json()["feed"]
            assert fed_by_simplefin["service"] == "SIMPLEFIN"
            assert fed_by_simplefin["switched_from"] is None
            assert fed_by_simplefin["switch_over_date"] is None

            moved = await move_feed(
                sam,
                simplefin_id,
                simplefin_reported,
                token=token,
                to_connection_id=plaid_id,
                to_reported_id=plaid_reported,
            )
            assert moved.status_code == 200, moved.text
            assert (await sync.sync_connection(sam, plaid_id, token=token)).status_code == 200
            await identity.add_member(database, login_name="alex", created_at=NOW)

        async with api.joined(app, login_name="alex") as (alex, _their_token):
            answer = await read_feed(alex, account_id)

    assert answer.status_code == 200, answer.text
    feed = answer.json()["feed"]
    assert feed["connection_id"] == plaid_id
    assert feed["service"] == "PLAID"
    assert feed["connection_name"]
    assert feed["switch_over_date"] == "2026-11-30"
    assert feed["skipped_before_the_switch"] == 2
    assert feed["switched_from"]["connection_id"] == simplefin_id
    assert feed["switched_from"]["service"] == "SIMPLEFIN"
    assert feed["switched_from"]["connection_name"]
    assert set(feed) == {
        "connection_id",
        "connection_name",
        "service",
        "switch_over_date",
        "switched_from",
        "skipped_before_the_switch",
    }
    assert set(feed["switched_from"]) == {"connection_id", "connection_name", "service"}


@pytest.mark.anyio
async def test_SYN_R63_a_connection_removed_since_is_still_named_and_an_unfed_account_has_no_feed(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`SYN-R63`: the old connection keeps its name once disconnected; no feed answers `null`."""
    app = both_services(database, clock, plaid)
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, token):
            assert (await enter_plaid_keys(sam, token=token)).status_code == 200
            simplefin_id, simplefin_reported, account_id = await a_simplefin_feed(
                sam, database, token=token, bank=bank, name="Joint Checking"
            )
            plaid_id, plaid_reported = await a_plaid_connection(sam, token=token)
            moved = await move_feed(
                sam,
                simplefin_id,
                simplefin_reported,
                token=token,
                to_connection_id=plaid_id,
                to_reported_id=plaid_reported,
            )
            assert moved.status_code == 200, moved.text
            before = (await read_feed(sam, account_id)).json()["feed"]["switched_from"]
            assert (
                await sync.disconnect_connection(sam, simplefin_id, token=token)
            ).status_code == 200
            after = (await read_feed(sam, account_id)).json()["feed"]["switched_from"]
            assert after == before
            assert after["connection_name"]

            assert (await sync.disconnect_connection(sam, plaid_id, token=token)).status_code == 200
            unfed = await read_feed(sam, account_id)
            by_hand = await accounts_api.create_account(sam, token=token, name="By Hand")
            never = await read_feed(sam, str(by_hand.json()["account"]["id"]))

    for answer in (unfed, never):
        assert answer.status_code == 200, answer.text
        assert answer.json() == {"feed": None}


@pytest.mark.anyio
async def test_SYN_S65_an_account_a_member_may_not_read_is_an_account_that_is_not_there(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`SYN-S65`, `ACC-R11`: one `404` for a private account and for an id nobody holds."""
    app = both_services(database, clock, plaid)
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, token):
            connection_id = await sync.a_claimed_connection(
                sam, token=token, bank=bank, name="Northfield"
            )
            assert (
                await sync.validate_connection(sam, connection_id, token=token)
            ).status_code == 200
            listed = await sync.read_reported_accounts(sam, connection_id, token=token)
            reported_id = sync.reported_account_id_for(listed, "1291-8823")
            private = await sync.map_reported_account(
                sam, connection_id, reported_id, token=token, name="Rainy Day", visibility="PRIVATE"
            )
            assert private.status_code == 200, private.text
            account_id = str(private.json()["reported_account"]["spendle_account_id"])
            assert (await read_feed(sam, account_id)).status_code == 200
            await identity.add_member(database, login_name="alex", created_at=NOW)
            await identity.add_member(database, login_name="pat", created_at=NOW, role=Role.VIEWER)

        refused: list[httpx.Response] = []
        for login_name in ("alex", "pat"):
            async with api.joined(app, login_name=login_name) as (client, _their_token):
                refused.append(await read_feed(client, account_id))
                refused.append(await read_feed(client, "00000000-0000-4000-8000-000000000000"))

    assert {answer.status_code for answer in refused} == {404}
    assert len({answer.json()["error"]["code"] for answer in refused}) == 1
    assert account_id not in " ".join(answer.text for answer in refused)


@pytest.mark.anyio
async def test_SYN_R63_a_request_with_no_session_is_refused(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`SYN-R63`, `IDN-R48`: the feed is read by a member, so no identity gets `401`."""
    app = both_services(database, clock, plaid)
    async with api.signed_in(app):
        pass
    async with api.client(app) as stranger:
        answer = await read_feed(stranger, "00000000-0000-4000-8000-000000000000")
    assert answer.status_code == 401, answer.text
