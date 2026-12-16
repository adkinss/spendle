"""Link on the server: the link token, the exchange and update mode (slice 27.4).

`PLD-R05` to `R08` and `PLD-S06` to `S10`, with `SYN-R06`, `SYN-R09` and `SYN-R11`. Every act goes
through the real HTTP layer, over a database the real migrations made, against the fake of
`specs/016-plaid.md` section 4 over a real socket, so "one call" and "nothing is stored" are facts
about a request and a row.

What this file decides rather than quotes, and the slice's note says so:

- **The institution's name comes from Link's own success.** Plaid's exchange answers an access
  token and an Item id and no name, so the page sends the name Link reported, and the server trims
  it by `SYN-R07`'s rule. A page that sends none gets the word *Plaid*.
- **The first read lists the accounts** (`PLD-R07`): the exchange act reads `/accounts/get` once,
  after the connection is stored, as PayPal's creation leaves its first read to follow.
- **Update mode stores nothing new** (`PLD-R08`): the act reads the accounts once with the stored
  token and, only when Plaid answers, returns the connection to `ACTIVE`.
"""

from __future__ import annotations

import asyncio
import io
import json
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
import sqlalchemy as sa

from spendle.operations.adapters.environment import read_settings
from spendle.operations.adapters.logging import configure_logging
from spendle.shared.adapters.encryption import AesGcmCipher
from spendle.shared.domain.viewer import Role
from spendle.sync.adapters import tables
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.environment import environment_with
from tests.support.fixed_clock import FixedClock
from tests.support.plaid import (
    ask_for_a_link_token,
    ask_for_an_update_link_token,
    connect_a_bank,
    enter_plaid_keys,
    plaid_app,
    reconnect_with_plaid,
)
from tests.support.plaid_fake import (
    ACCESS_TOKEN,
    ACCOUNTS_PATH,
    CLIENT_ID,
    EXCHANGE_PATH,
    INSTITUTION_NAME,
    ITEM_ID,
    LINK_TOKEN,
    LINK_TOKEN_PATH,
    PUBLIC_TOKEN,
    SECRET,
    FakePlaid,
)

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
A_REFUSED_PUBLIC_TOKEN = "public-sandbox-refused"
A_REDIRECT_URI = "https://spendle.example/plaid/"
#: The names of the three accounts the fake's `/accounts/get` holds (`tests/support/plaid_fake`).
THE_ACCOUNT_NAMES = {"Plaid Checking", "Plaid Credit Card", "Plaid IRA"}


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
    """The fake of `specs/016-plaid.md` section 4, started for one test and stopped after it."""
    with FakePlaid() as running:
        yield running


def the_cipher(database: TestDatabase) -> AesGcmCipher:
    """The instance's own cipher, built the way the composition root builds it (`SYN-R09`)."""
    settings = read_settings(environment_with(DATABASE_URL=database.url))
    return AesGcmCipher(settings.encryption_key)


async def item_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored Item, as the database holds it (`PLD-R07`)."""
    return await sync.rows(database, tables.plaid_items)


@pytest.mark.anyio
async def test_PLD_S07_the_link_token_asks_for_transactions_90_days_us_and_no_redirect(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S07`, `PLD-R06`: what the fake is sent, read from the fake and not from the client."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        asked = await ask_for_a_link_token(sam, token=sam_token)
        assert asked.status_code == 200, asked.text
        assert asked.json()["link_token"] == LINK_TOKEN
    household = await identity.the_household(database)

    sent = plaid.requests_to(LINK_TOKEN_PATH)
    assert len(sent) == 1
    body = sent[0].body
    assert body["products"] == ["transactions"]
    assert body["transactions"] == {"days_requested": 90}
    assert body["country_codes"] == ["US"]
    assert body["user"] == {"client_user_id": str(household["id"])}
    assert body["client_name"] == "Spendle"
    assert "redirect_uri" not in body, "no redirect URI was asked for"
    assert "access_token" not in body, "a new connection is not update mode"


@pytest.mark.anyio
async def test_PLD_S07_a_redirect_uri_is_carried_only_when_the_setting_holds_one(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-R06`: the optional `PLAID_REDIRECT_URI` is the link token's `redirect_uri`."""
    app = api.app_on(
        database,
        clock=clock,
        PLAID_ALLOW_LOCAL_ADDRESSES="1",
        PLAID_ENV=plaid.base,
        PLAID_REDIRECT_URI=A_REDIRECT_URI,
    )
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        asked = await ask_for_a_link_token(sam, token=sam_token)
        assert asked.status_code == 200, asked.text
    assert plaid.requests_to(LINK_TOKEN_PATH)[0].body["redirect_uri"] == A_REDIRECT_URI


@pytest.mark.anyio
async def test_PLD_S08_a_public_token_the_fake_accepts_makes_one_connection_and_lists_its_accounts(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S08`, `PLD-R07`, `PLD-R02`: the connection, the sealed token, the Item and no cursor."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        made = await connect_a_bank(sam, token=sam_token)
        assert made.status_code == 201, made.text
        shown = made.json()["connection"]
        assert shown["name"] == INSTITUTION_NAME
        assert shown["service"] == "PLAID"
        assert shown["way"] == "SYNC"
        assert shown["state"] == "ACTIVE"
        listed = await sync.read_connections(sam)
        assert [one["id"] for one in listed.json()["connections"]] == [shown["id"]]
    sam_row = await identity.member_row(database, "sam")

    assert len(plaid.requests_to(EXCHANGE_PATH)) == 1
    assert plaid.requests_to(EXCHANGE_PATH)[0].body["public_token"] == PUBLIC_TOKEN
    assert len(plaid.requests_to(ACCOUNTS_PATH)) == 1, "the first read is one call"
    stored = await sync.connection_rows(database)
    assert len(stored) == 1
    assert stored[0]["service"] == "PLAID"
    assert stored[0]["way"] == "SYNC"
    assert str(stored[0]["created_by_member_id"]) == str(sam_row["id"])
    sealed = str(stored[0]["encrypted_access_url"])
    assert ACCESS_TOKEN not in sealed, "the access token is stored in the clear"
    assert the_cipher(database).decrypt(sealed) == ACCESS_TOKEN
    items = await item_rows(database)
    assert len(items) == 1
    assert items[0]["item_id"] == ITEM_ID
    assert items[0]["cursor"] is None, "a new connection holds no cursor"
    assert str(items[0]["connection_id"]) == str(stored[0]["id"])
    reported = await sync.reported_account_rows(database)
    assert {str(one["name"]) for one in reported} == THE_ACCOUNT_NAMES
    assert {str(one["source_account_id"]) for one in reported} == {
        "acc-checking",
        "acc-card",
        "acc-invest",
    }


@pytest.mark.anyio
async def test_PLD_S08_a_public_token_the_fake_refuses_stores_nothing(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S08`, `PLD-R07`: no connection, no Item, no account, and no read after the refusal."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        refused = await connect_a_bank(sam, token=sam_token, public_token=A_REFUSED_PUBLIC_TOKEN)
        assert refused.status_code == 502, refused.text
        assert refused.json()["error"]["code"] == "plaid_refused"
        assert A_REFUSED_PUBLIC_TOKEN not in refused.text, "the answer repeats a public token"

    assert len(plaid.requests_to(EXCHANGE_PATH)) == 1
    assert plaid.requests_to(ACCOUNTS_PATH) == ()
    assert await sync.connection_rows(database) == []
    assert await item_rows(database) == []
    assert await sync.reported_account_rows(database) == []


@pytest.mark.anyio
async def test_PLD_S08_a_first_read_that_fails_leaves_the_connection_made_and_unlisted(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-R07`: the exchange made an Item at Plaid, so the connection is kept, never dropped.

    An Item that Spendle forgot would still count against Plaid's ten, and nothing in Spendle
    could remove it. The accounts are listed by the first sync (`SYN-R14`), which is slice 27.5.
    """
    plaid.always[ACCOUNTS_PATH] = (500, "INTERNAL_SERVER_ERROR")
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        made = await connect_a_bank(sam, token=sam_token)
        assert made.status_code == 201, made.text
    assert len(await sync.connection_rows(database)) == 1
    assert len(await item_rows(database)) == 1
    assert await sync.reported_account_rows(database) == []


@pytest.mark.anyio
async def test_PLD_S08_no_keys_a_full_service_and_a_member_each_refuse_before_plaid_is_asked(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-R04`, `SYN-R06`, `SYN-R01`: the order of the refusals, and no exchange for any."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        no_keys = await connect_a_bank(sam, token=sam_token)
        assert no_keys.status_code == 409, no_keys.text
        assert no_keys.json()["error"]["code"] == "plaid_keys_missing"
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        await identity.add_member(database, login_name="alex", created_at=NOW)
        await identity.add_member(database, login_name="pat", created_at=NOW, role=Role.VIEWER)
        for number in range(10):
            await _plaid_row(database, name=f"Bank {number}")
        full = await connect_a_bank(sam, token=sam_token)
        assert full.status_code == 409, full.text
        assert full.json()["error"]["code"] == "too_many_connections"
    for login_name in ("alex", "pat"):
        async with api.joined(app, login_name=login_name) as (client, their_token):
            answer = await connect_a_bank(client, token=their_token)
            assert answer.status_code == 403, answer.text
            assert answer.json()["error"]["code"] == "forbidden"

    assert plaid.requests_to(EXCHANGE_PATH) == (), "a refused act reached the exchange"
    assert len(await item_rows(database)) == 10, "a refused act made an eleventh Item"
    assert len(await sync.connection_rows(database)) == 10


async def _plaid_row(database: TestDatabase, *, name: str) -> str:
    """One live `PLAID` connection, written with SQL, to fill the room (`SYN-R06`)."""
    return await _a_plaid_connection(database, name=name, state="ACTIVE", cursor=None)


async def _a_plaid_connection(
    database: TestDatabase, *, name: str, state: str, cursor: str | None
) -> str:
    """A connection the way the exchange writes one, for the tests that start from one."""
    household = await identity.the_household(database)
    sam = await identity.member_row(database, "sam")
    connection_id = str(uuid.uuid4())
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.connections).values(
                id=connection_id,
                household_id=str(household["id"]),
                name=name,
                service="PLAID",
                way="SYNC",
                encrypted_access_url=the_cipher(database).encrypt(ACCESS_TOKEN),
                state=state,
                created_by_member_id=str(sam["id"]),
                created_at=NOW,
            )
        )
        await connection.execute(
            sa.insert(tables.plaid_items).values(
                connection_id=connection_id, item_id=f"item-of-{name}", cursor=cursor
            )
        )
    return connection_id


async def _a_simplefin_connection(database: TestDatabase) -> str:
    """One `SIMPLEFIN` connection, written with SQL: a service that is not Plaid (`SYN-R53`)."""
    household = await identity.the_household(database)
    sam = await identity.member_row(database, "sam")
    connection_id = str(uuid.uuid4())
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.connections).values(
                id=connection_id,
                household_id=str(household["id"]),
                name="Northfield Bank",
                service="SIMPLEFIN",
                way="SYNC",
                encrypted_access_url=the_cipher(database).encrypt("https://u:p@bank.test/x"),
                state="ACTIVE",
                created_by_member_id=str(sam["id"]),
                created_at=NOW,
            )
        )
    return connection_id


@pytest.mark.anyio
async def test_PLD_S08_no_name_from_link_gives_the_word_plaid(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-R07`, `SYN-R07`: a connection always has a name, and a blank one is none."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        none = await connect_a_bank(sam, token=sam_token, institution_name=None)
        assert none.status_code == 201, none.text
        assert none.json()["connection"]["name"] == "Plaid"
        blank = await connect_a_bank(sam, token=sam_token, institution_name="   ")
        assert blank.status_code == 201, blank.text
        assert blank.json()["connection"]["name"] == "Plaid"


@pytest.mark.anyio
async def test_PLD_S10_update_mode_keeps_the_token_the_cursor_and_the_accounts(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S10`, `PLD-R08`, `SYN-R33`: a success returns it to `ACTIVE` and changes nothing."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        made = await connect_a_bank(sam, token=sam_token)
        connection_id = made.json()["connection"]["id"]
        async with database.connect() as connection, connection.begin():
            await connection.execute(
                sa.update(tables.plaid_items).values(cursor="cursor-held-from-a-sync")
            )
            await connection.execute(sa.update(tables.connections).values(state="NEEDS_REATTACH"))
        before = await sync.connection_row(database, connection_id)
        reported_before = await sync.reported_account_rows(database)

        asked = await ask_for_an_update_link_token(sam, connection_id, token=sam_token)
        assert asked.status_code == 200, asked.text
        assert asked.json()["link_token"] == LINK_TOKEN
        sent = plaid.requests_to(LINK_TOKEN_PATH)[-1].body
        assert sent["access_token"] == ACCESS_TOKEN, "update mode names the connection's own Item"
        assert "products" not in sent, "update mode asks for no product"

        done = await reconnect_with_plaid(sam, connection_id, token=sam_token)
        assert done.status_code == 200, done.text
        assert done.json()["connection"]["state"] == "ACTIVE"

    after = await sync.connection_row(database, connection_id)
    assert after is not None
    assert before is not None
    assert after["state"] == "ACTIVE"
    assert after["last_attempt_outcome"] == "SUCCEEDED"
    assert after["encrypted_access_url"] == before["encrypted_access_url"], "the token moved"
    assert the_cipher(database).decrypt(str(after["encrypted_access_url"])) == ACCESS_TOKEN
    assert [one["cursor"] for one in await item_rows(database)] == ["cursor-held-from-a-sync"]
    reported_after = await sync.reported_account_rows(database)
    assert {str(one["id"]) for one in reported_after} == {str(one["id"]) for one in reported_before}
    assert len(plaid.requests_to(EXCHANGE_PATH)) == 1, "update mode made a second connection"
    assert len(await sync.connection_rows(database)) == 1


@pytest.mark.anyio
async def test_PLD_S10_a_login_plaid_still_refuses_leaves_the_connection_needing_it(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-R08`, `SYN-R33`: only a read that Plaid answers ends `NEEDS_REATTACH`."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        connection_id = (await connect_a_bank(sam, token=sam_token)).json()["connection"]["id"]
        async with database.connect() as connection, connection.begin():
            await connection.execute(sa.update(tables.connections).values(state="NEEDS_REATTACH"))
        plaid.always[ACCOUNTS_PATH] = (400, "ITEM_LOGIN_REQUIRED")
        refused = await reconnect_with_plaid(sam, connection_id, token=sam_token)
        assert refused.status_code == 502, refused.text
        assert refused.json()["error"]["code"] == "plaid_refused"
    row = await sync.connection_row(database, connection_id)
    assert row is not None
    assert row["state"] == "NEEDS_REATTACH"


@pytest.mark.anyio
async def test_PLD_S10_update_mode_is_for_a_plaid_connection_the_viewer_may_act_on(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`IDN-R49`, `SYN-R01`, `SYN-R12`: another service's connection is absent, a member refused."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        connection_id = (await connect_a_bank(sam, token=sam_token)).json()["connection"]["id"]
        simplefin = await _a_simplefin_connection(database)
        for connection_id_asked in (simplefin, "00000000-0000-4000-8000-000000000000"):
            for act in (ask_for_an_update_link_token, reconnect_with_plaid):
                gone = await act(sam, connection_id_asked, token=sam_token)
                assert gone.status_code == 404, gone.text
                assert gone.json()["error"]["code"] == "connection_not_found"
        await identity.add_member(database, login_name="alex", created_at=NOW)
    async with api.joined(app, login_name="alex") as (client, their_token):
        for act in (ask_for_an_update_link_token, reconnect_with_plaid):
            refused = await act(client, connection_id, token=their_token)
            assert refused.status_code == 403, refused.text


@pytest.mark.anyio
async def test_PLD_S03_no_answer_log_audit_or_row_holds_an_access_or_public_token(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-R02`, `SYN-R11`, `SPD-R30`: the two tokens Link handles, in every place but one."""
    stream = io.StringIO()
    app = plaid_app(database, plaid=plaid, clock=clock)
    configure_logging(level="info", stream=stream)
    answers: list[str] = []
    async with api.signed_in(app) as (sam, sam_token):
        answers.append((await enter_plaid_keys(sam, token=sam_token)).text)
        made = await connect_a_bank(sam, token=sam_token)
        answers.append(made.text)
        connection_id = made.json()["connection"]["id"]
        refused = await connect_a_bank(sam, token=sam_token, public_token=A_REFUSED_PUBLIC_TOKEN)
        answers.append(refused.text)
        answers.append((await sync.read_connections(sam)).text)
        updated = await ask_for_an_update_link_token(sam, connection_id, token=sam_token)
        assert updated.json()["link_token"] == LINK_TOKEN, "the one answer that may carries it"
        answers.append((await reconnect_with_plaid(sam, connection_id, token=sam_token)).text)
        answers.append((await sync.disconnect_connection(sam, connection_id, token=sam_token)).text)
    audit = json.dumps(await identity.audit_rows(database), default=str)
    rows = json.dumps(
        [
            {key: value for key, value in one.items() if key != "encrypted_access_url"}
            for one in await sync.connection_rows(database)
        ]
        + await item_rows(database)
        + await sync.reported_account_rows(database)
        + await sync.run_rows(database),
        default=str,
    )
    places = {
        "an answer": " ".join(answers),
        "the log": stream.getvalue(),
        "the audit trail": audit,
        "a plain row": rows,
    }
    for where, text in places.items():
        for value in (ACCESS_TOKEN, PUBLIC_TOKEN, A_REFUSED_PUBLIC_TOKEN, SECRET, CLIENT_ID):
            assert value not in text, f"{where} holds {value!r}"
    assert ITEM_ID in rows, "the Item's id is what the plain row keeps"
