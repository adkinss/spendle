"""One feed for one account, through the routes: `SYN-S59` to `SYN-S64` (slice 27.7).

A SimpleFIN connection and a Plaid connection are made against the two fakes of `003` and `016`
section 4, over real sockets, and the household's accounts are the real rows. Every assertion is a
fact about a stored row, an audit record or a run's count, never about a double. The schema half of
`SYN-S59` is sent straight to the database, as the scenario says.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from starlette.types import ASGIApp

from spendle.shared.domain.viewer import Role
from spendle.sync.adapters import tables
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.plaid import connect_a_bank, enter_plaid_keys
from tests.support.plaid_fake import CHECKING, FakePlaid, page, transaction
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
SIMPLEFIN_CHECKING = "1291-8823"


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
    """One Plaid fake, as `PLD-S11`'s three pages are not wanted here: a test sets its own."""
    with FakePlaid(pages=[page()]) as running:
        yield running


def both_services(database: TestDatabase, clock: FixedClock, plaid: FakePlaid) -> ASGIApp:
    """The application with both fakes reachable: `SYN-R03`'s and `PLD-R03`'s test-only settings."""
    return api.app_on(
        database,
        clock=clock,
        SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1",
        PLAID_ALLOW_LOCAL_ADDRESSES="1",
        PLAID_ENV=plaid.base,
    )


async def a_simplefin_feed(
    client: httpx.AsyncClient, database: TestDatabase, *, token: str, bank: FakeBank, name: str
) -> tuple[str, str, str]:
    """A SimpleFIN connection with its checking account mapped: connection, row, account."""
    connection_id = await sync.a_claimed_connection(
        client, token=token, bank=bank, name="Northfield"
    )
    assert (await sync.validate_connection(client, connection_id, token=token)).status_code == 200
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    reported_id = sync.reported_account_id_for(listed, SIMPLEFIN_CHECKING)
    mapped = await sync.map_reported_account(
        client, connection_id, reported_id, token=token, name=name
    )
    assert mapped.status_code == 200, mapped.text
    return connection_id, reported_id, str(mapped.json()["reported_account"]["spendle_account_id"])


async def a_plaid_connection(client: httpx.AsyncClient, *, token: str) -> tuple[str, str]:
    """A Plaid connection, nothing mapped: the connection and its checking account's row id."""
    made = await connect_a_bank(client, token=token)
    assert made.status_code == 201, made.text
    connection_id = str(made.json()["connection"]["id"])
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    return connection_id, sync.reported_account_id_for(listed, CHECKING)


async def map_onto(
    client: httpx.AsyncClient,
    connection_id: str,
    reported_id: str,
    *,
    token: str,
    account_id: str,
) -> httpx.Response:
    """`SYN-R60`: a reported account mapped to an account that exists."""
    return await client.post(
        sync.reported_account_map_path(connection_id, reported_id),
        json={"existing_account_id": account_id},
        headers=api.headers(token),
    )


async def move_feed(
    client: httpx.AsyncClient,
    connection_id: str,
    reported_id: str,
    *,
    token: str,
    to_connection_id: str,
    to_reported_id: str,
) -> httpx.Response:
    """`SYN-R61`: the feed of a mapped account moved to a reported account of another connection."""
    return await client.post(
        f"{sync.reported_account_path(connection_id, reported_id)}/move",
        json={"to_connection_id": to_connection_id, "to_reported_account_id": to_reported_id},
        headers=api.headers(token),
    )


async def a_stored_row(
    database: TestDatabase, *, account_id: str, posted: date, source_id: str
) -> str:
    """One row of origin `SYNC` an old feed delivered, with a member's own category left unset."""
    return await accounts_api.add_transaction(
        database,
        account_id=account_id,
        amount_minor=-1234,
        description=f"Row {source_id}",
        posted_date=posted,
        origin="SYNC",
        source_id=source_id,
        payee="A payee",
        note="A note",
    )


@pytest.mark.anyio
async def test_SYN_S59_a_fed_account_takes_no_second_feed_and_the_index_holds_it(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`SYN-S59`, `SYN-R59`: refused naming the connection, and refused by the database too."""
    app = both_services(database, clock, plaid)
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, token):
            assert (await enter_plaid_keys(sam, token=token)).status_code == 200
            simplefin_id, _, account_id = await a_simplefin_feed(
                sam, database, token=token, bank=bank, name="Joint Checking"
            )
            plaid_id, plaid_reported = await a_plaid_connection(sam, token=token)
            before = await accounts_api.account_row(database, account_id)

            refused = await map_onto(
                sam, plaid_id, plaid_reported, token=token, account_id=account_id
            )
            assert refused.status_code == 409, refused.text
            assert refused.json()["error"]["code"] == "account_already_has_a_feed"
            assert "Northfield" in refused.json()["error"]["message"]
            assert refused.json()["error"]["connection_id"] == simplefin_id

    row = await sync.reported_account_row(database, plaid_reported)
    assert row is not None
    assert row["state"] == "UNMAPPED", "a refused mapping decided the row"
    assert await accounts_api.account_row(database, account_id) == before
    async with database.connect() as connection:
        with pytest.raises(IntegrityError):
            async with connection.begin():
                await connection.execute(
                    sa.update(tables.connection_accounts)
                    .where(tables.connection_accounts.c.id == plaid_reported)
                    .values(state="MAPPED", spendle_account_id=account_id)
                )


@pytest.mark.anyio
async def test_SYN_S60_an_account_with_no_feed_is_mapped_and_keeps_everything(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`SYN-S60`, `SYN-R60`, `SYN-R62`: every row is as it was, and the date is the newest row's."""
    app = both_services(database, clock, plaid)
    async with api.signed_in(app) as (sam, token):
        assert (await enter_plaid_keys(sam, token=token)).status_code == 200
        household = await identity.the_household(database)
        sam_id = str((await identity.member_row(database, "sam"))["id"])
        account_id = await accounts_api.add_account(
            database, household_id=str(household["id"]), owner_member_id=sam_id, name="Checking"
        )
        await a_stored_row(database, account_id=account_id, posted=date(2026, 11, 2), source_id="a")
        await a_stored_row(
            database, account_id=account_id, posted=date(2026, 11, 30), source_id="b"
        )
        before = await accounts_api.transaction_rows(database, account_id=account_id)
        plaid_id, plaid_reported = await a_plaid_connection(sam, token=token)

        done = await map_onto(sam, plaid_id, plaid_reported, token=token, account_id=account_id)
        assert done.status_code == 200, done.text
        body = done.json()["reported_account"]
        assert body["spendle_account_id"] == account_id
        assert body["switch_over_date"] == "2026-11-30"

    assert await accounts_api.transaction_rows(database, account_id=account_id) == before
    assert await identity.count(database, "accounts") == 1, "a mapping made another account"
    row = await sync.reported_account_row(database, plaid_reported)
    assert row is not None
    assert row["switch_over_date"] == date(2026, 11, 30)
    held = await accounts_api.account_row(database, account_id)
    assert held is not None
    assert str(held["connection_id"]) == plaid_id, "the account is linked to the feed that fills it"


@pytest.mark.anyio
async def test_SYN_R60_an_account_a_mapping_may_not_take_is_refused_with_its_reason(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`SYN-R60`, `SYN-R15`: an archived account, a wallet for a bank, and an account not there."""
    app = both_services(database, clock, plaid)
    async with api.signed_in(app) as (sam, token):
        assert (await enter_plaid_keys(sam, token=token)).status_code == 200
        household = await identity.the_household(database)
        sam_id = str((await identity.member_row(database, "sam"))["id"])
        made = {
            kind: await accounts_api.add_account(
                database,
                household_id=str(household["id"]),
                owner_member_id=sam_id,
                name=kind,
                type=kind if kind == "WALLET" else "CHECKING",
                status="ARCHIVED" if kind == "ARCHIVED" else "ACTIVE",
            )
            for kind in ("WALLET", "ARCHIVED")
        }
        plaid_id, plaid_reported = await a_plaid_connection(sam, token=token)
        for wanted in (made["WALLET"], made["ARCHIVED"], "00000000-0000-4000-8000-000000000000"):
            refused = await map_onto(sam, plaid_id, plaid_reported, token=token, account_id=wanted)
            assert refused.status_code in (404, 422), refused.text
            assert refused.json()["error"]["code"] in (
                "existing_account_cannot_be_fed",
                "account_not_found",
            )
    row = await sync.reported_account_row(database, plaid_reported)
    assert row is not None
    assert row["state"] == "UNMAPPED"


@pytest.mark.anyio
async def test_SYN_S61_a_moved_feed_keeps_the_account_and_is_recorded(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`SYN-S61`, `SYN-R61`: Plaid alone feeds the account, and the trail names both connections."""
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
            before = await accounts_api.transaction_rows(database, account_id=account_id)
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
            assert moved.json()["reported_account"]["spendle_account_id"] == account_id

    new = await sync.reported_account_row(database, plaid_reported)
    old = await sync.reported_account_row(database, simplefin_reported)
    assert new is not None
    assert old is not None
    assert (new["state"], str(new["spendle_account_id"])) == ("MAPPED", account_id)
    assert (old["state"], old["spendle_account_id"]) == ("UNMAPPED", None)
    assert new["switch_over_date"] == date(2026, 11, 30)
    assert str(new["switched_from_connection_id"]) == simplefin_id
    assert await accounts_api.transaction_rows(database, account_id=account_id) == before
    assert await identity.count(database, "accounts") == 1
    events = await identity.audit_rows(database, "feed_moved")
    assert len(events) == 1
    assert events[0]["details"]["from_connection_id"] == simplefin_id
    assert events[0]["details"]["to_connection_id"] == plaid_id
    assert events[0]["details"]["account_id"] == account_id


@pytest.mark.anyio
async def test_SYN_R61_a_feed_that_cannot_move_is_refused_and_nothing_changes(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`SYN-R61`: a reported account of the same connection, and a row that is not mapped."""
    app = both_services(database, clock, plaid)
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, token):
            assert (await enter_plaid_keys(sam, token=token)).status_code == 200
            simplefin_id, simplefin_reported, _ = await a_simplefin_feed(
                sam, database, token=token, bank=bank, name="Joint Checking"
            )
            plaid_id, plaid_reported = await a_plaid_connection(sam, token=token)
            same = await move_feed(
                sam,
                simplefin_id,
                simplefin_reported,
                token=token,
                to_connection_id=simplefin_id,
                to_reported_id=simplefin_reported,
            )
            unmapped = await move_feed(
                sam,
                plaid_id,
                plaid_reported,
                token=token,
                to_connection_id=simplefin_id,
                to_reported_id=simplefin_reported,
            )
    assert same.status_code in (409, 422), same.text
    assert unmapped.status_code == 409, unmapped.text
    assert unmapped.json()["error"]["code"] == "reported_account_is_not_mapped"
    assert await identity.audit_rows(database, "feed_moved") == []


@pytest.mark.anyio
async def test_SYN_S62_a_moved_feed_stores_nothing_on_or_before_the_switch(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`SYN-S62`, `SYN-R62`: two rows are before the switch, one is stored, a rerun adds none."""
    rows = [
        transaction("P-1", amount=5.00, date="2026-11-29"),
        transaction("P-2", amount=6.00, date="2026-11-30"),
        transaction("P-3", amount=7.00, date="2026-12-01"),
    ]
    with FakePlaid(pages=[page(added=rows)]) as plaid, FakeBank() as bank:
        app = both_services(database, clock, plaid)
        async with api.signed_in(app) as (sam, token):
            assert (await enter_plaid_keys(sam, token=token)).status_code == 200
            simplefin_id, simplefin_reported, account_id = await a_simplefin_feed(
                sam, database, token=token, bank=bank, name="Joint Checking"
            )
            await a_stored_row(
                database, account_id=account_id, posted=date(2026, 11, 30), source_id="x"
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

            ran = await sync.sync_connection(sam, plaid_id, token=token)
            assert ran.status_code == 200, ran.text
            first: dict[str, Any] = ran.json()["run"]
            assert first["outcome"] == "SUCCEEDED"
            assert (first["added"], first["before_the_switch"]) == (1, 2)
            held = await accounts_api.transaction_rows(database, account_id=account_id)
            assert sorted(str(one["source_id"]) for one in held) == ["P-3", "x"]

            again = await sync.sync_an_hour_later(sam, plaid_id, clock=clock, token=token)
            assert again.status_code == 200, again.text
            assert again.json()["run"]["added"] == 0
    assert len(await accounts_api.transaction_rows(database, account_id=account_id)) == 2


@pytest.mark.anyio
async def test_SYN_S63_a_plaid_twin_is_named_and_never_refused(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`SYN-S63`, `SYN-R19`: institution, last digits and type match, and the form offers all."""
    app = both_services(database, clock, plaid)
    async with api.signed_in(app) as (sam, sam_token):
        await identity.add_member(database, login_name="alex", created_at=NOW, role=Role.OWNER)
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        first_id, first_reported = await a_plaid_connection(sam, token=sam_token)
        mapped = await sync.map_reported_account(
            sam, first_id, first_reported, token=sam_token, name="Sam Checking"
        )
        assert mapped.status_code == 200, mapped.text
        async with api.joined(app, login_name="alex") as (alex, alex_token):
            second_id, second_reported = await a_plaid_connection(alex, token=alex_token)
            seen = await sync.read_reported_accounts(alex, second_id, token=alex_token)
            row = next(one for one in seen.json()["accounts"] if one["id"] == second_reported)
            assert row["twin"]["connection_id"] == first_id
            # `SYN-R61`: *Move the feed to it* is the twin's own Move feed, so its id is named.
            assert row["twin"]["reported_account_id"] == first_reported
            assert row["twin"]["owner_name"] == "Sam"
            assert row["duplicate_of_connection_id"] is None, "a twin is not a refused duplicate"

            ignored = await sync.ignore_reported_account(
                alex, second_id, second_reported, token=alex_token
            )
            assert ignored.status_code == 200, ignored.text
            own = await sync.map_reported_account(
                alex, second_id, second_reported, token=alex_token, name="Alex Checking"
            )
            assert own.status_code == 200, own.text
    assert await identity.count(database, "accounts") == 2


@pytest.mark.anyio
async def test_SYN_S64_a_disconnected_feeds_account_is_offered_as_an_existing_account(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`SYN-S64`, `SYN-R13`, `SYN-R60`: the account kept its history and has no feed."""
    app = both_services(database, clock, plaid)
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, token):
            assert (await enter_plaid_keys(sam, token=token)).status_code == 200
            simplefin_id, _, account_id = await a_simplefin_feed(
                sam, database, token=token, bank=bank, name="Joint Checking"
            )
            await a_stored_row(
                database, account_id=account_id, posted=date(2026, 11, 20), source_id="x"
            )
            plaid_id, plaid_reported = await a_plaid_connection(sam, token=token)
            fed = await sync.read_reported_accounts(sam, plaid_id, token=token)
            assert account_id not in [one["id"] for one in fed.json()["existing_accounts"]]

            assert (
                await sync.disconnect_connection(sam, simplefin_id, token=token)
            ).status_code == 200
            freed = await sync.read_reported_accounts(sam, plaid_id, token=token)
            offered = {one["id"]: one for one in freed.json()["existing_accounts"]}
            assert offered[account_id]["name"] == "Joint Checking"

            done = await map_onto(sam, plaid_id, plaid_reported, token=token, account_id=account_id)
            assert done.status_code == 200, done.text
            assert done.json()["reported_account"]["switch_over_date"] == "2026-11-20"
    row = await sync.reported_account_row(database, plaid_reported)
    assert row is not None
    assert str(row["switched_from_connection_id"]) == simplefin_id
