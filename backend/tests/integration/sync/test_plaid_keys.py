"""The household's Plaid keys, the service's room and the one link token (slice 27.3).

`PLD-R01`, `R02`, `R04` and `R21`, with `SYN-R06`, `SYN-R09` and `SYN-R53`. Every act goes through
the real HTTP layer, over a database the real migrations made, against the fake of
`specs/016-plaid.md` section 4 over a real socket, so "exactly one request" and "the stored value
is not the secret" are facts about a request and a row rather than about a double.

Three things this file decides rather than quotes, and all three are in the slice's note:

- **The keys are one encrypted value in one row per household** (`PLD-R01`, `PLD-R02`). The last
  four characters `PLD-R21` shows are read back out of the decrypted client ID, so no part of the
  client ID is stored in the clear.
- **The link token is asked for here and used in slice 27.4.** `PLD-S05` is about *Connect a bank*
  being asked for, so the ask refuses before it reaches Plaid, and the one answer that returns the
  token is the amended `PLD-R02`'s exception.
- **Two connections are written with SQL for `PLD-S02` and `PLD-S05`**, because a connection is
  made by Link's exchange, which is slice 27.4. Each is a row the schema accepts and the cipher
  sealed, which is what the keys' replacement has to leave alone.
"""

from __future__ import annotations

import asyncio
import io
import json
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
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
    enter_plaid_keys,
    plaid_app,
    read_plaid_keys,
)
from tests.support.plaid_fake import (
    CLIENT_ID,
    KEYS_PATH,
    LINK_TOKEN,
    LINK_TOKEN_PATH,
    SECRET,
    FakePlaid,
)

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
#: `PLD-S02`: the second pair of keys a test replaces the first with. Names rather than literals, so
#: that a value which reads like a secret is not mistaken for one by a linter walking the source.
A_SECOND_CLIENT_ID = "a-second-plaid-client-id"
A_SECOND_SECRET = "a-second-plaid-secret"
#: `PLD-S25`: the last four characters of `CLIENT_ID`, which is all the page may be told of it.
THE_ENDING = CLIENT_ID[-4:]


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


def the_cipher(database: TestDatabase) -> AesGcmCipher:
    """The instance's own cipher, built the way the composition root builds it (`SYN-R09`)."""
    settings = read_settings(environment_with(DATABASE_URL=database.url))
    return AesGcmCipher(settings.encryption_key)


async def key_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored set of keys, as the database holds it, ciphertext and all (`PLD-R02`)."""
    return await sync.rows(database, tables.plaid_keys)


async def add_plaid_connection(
    database: TestDatabase, *, name: str, state: str = "ACTIVE", token: str | None = None
) -> str:
    """One `PLAID` connection by sync, written with SQL as Link's exchange will write it (27.4)."""
    household = await identity.the_household(database)
    sam = await identity.member_row(database, "sam")
    connection_id = str(uuid.uuid4())
    sealed = (
        None
        if state == "DISCONNECTED"
        else the_cipher(database).encrypt(token or f"access-token-of-{name}")
    )
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.connections).values(
                id=connection_id,
                household_id=str(household["id"]),
                name=name,
                service="PLAID",
                way="SYNC",
                encrypted_access_url=sealed,
                state=state,
                created_by_member_id=str(sam["id"]),
                created_at=NOW,
            )
        )
    return connection_id


@pytest.fixture
def plaid() -> Iterator[FakePlaid]:
    """The fake of `specs/016-plaid.md` section 4, started for one test and stopped after it."""
    with FakePlaid() as running:
        yield running


@pytest.mark.anyio
async def test_PLD_S01_keys_the_fake_accepts_are_stored_after_exactly_one_request(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S01`, `PLD-R01`, `PLD-R02`: one request, one row, and a ciphertext the key opens."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        entered = await enter_plaid_keys(sam, token=sam_token)
        assert entered.status_code == 200, entered.text

    assert [one.path for one in plaid.requests] == [KEYS_PATH], "the check is exactly one call"
    rows = await key_rows(database)
    assert len(rows) == 1
    sealed = str(rows[0]["encrypted_keys"])
    assert CLIENT_ID not in sealed, "the client ID is stored in the clear"
    assert SECRET not in sealed, "the secret is stored in the clear"
    held = json.loads(the_cipher(database).decrypt(sealed))
    assert held == {"client_id": CLIENT_ID, "secret": SECRET}
    assert rows[0]["checked_at"] == NOW
    sam_id = str((await identity.member_row(database, "sam"))["id"])
    assert str(rows[0]["checked_by_member_id"]) == sam_id


@pytest.mark.anyio
async def test_PLD_S01_keys_the_fake_refuses_store_nothing_and_say_so(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S01`, `PLD-R01`: a refusal is one request, no row, and a sentence that names no key."""
    plaid.secret = "a-secret-the-fake-does-not-know"
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        refused = await enter_plaid_keys(sam, token=sam_token)
        assert refused.status_code == 422, refused.text
        refusal = refused.json()["error"]
        assert refusal["code"] == "plaid_keys_refused"
        assert "did not accept" in refusal["message"]
        assert "client ID and secret" in refusal["message"]
        assert refusal["field"] == "secret"
        for value in (CLIENT_ID, SECRET):
            assert value not in refused.text, "a refusal carries a key"

    assert len(plaid.requests) == 1, "a refused check is asked once and is not retried"
    assert await key_rows(database) == [], "a refused pair of keys was stored"


@pytest.mark.anyio
async def test_PLD_S01_a_member_and_a_viewer_are_refused_by_role_and_nothing_is_asked(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S01`, `SYN-R01`, `IDN-R50`: every act on the keys is an Owner's, and no call is made."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        await identity.add_member(database, login_name="alex", created_at=NOW)
        await identity.add_member(database, login_name="pat", created_at=NOW, role=Role.VIEWER)
    reached = len(plaid.requests)
    before = await key_rows(database)

    for login_name in ("alex", "pat"):
        async with api.joined(app, login_name=login_name) as (client, their_token):
            refused = [
                await enter_plaid_keys(
                    client, token=their_token, client_id=A_SECOND_CLIENT_ID, secret=A_SECOND_SECRET
                ),
                await read_plaid_keys(client),
                await ask_for_a_link_token(client, token=their_token),
            ]
        for answer in refused:
            assert answer.status_code == 403, answer.text
            assert answer.json()["error"]["code"] == "forbidden"
            assert "Only an Owner" in answer.json()["error"]["message"]

    assert len(plaid.requests) == reached, "a refused act reached Plaid"
    assert await key_rows(database) == before


@pytest.mark.anyio
async def test_PLD_S02_replacing_the_keys_leaves_every_connection_as_it_was(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S02`, `PLD-R01`: one set of keys, replaced by a checked pair, and no connection moves.

    The connections are written with SQL (see this file's docstring), one `ACTIVE` and one that
    waits to be signed in again. Their state and their sealed token are compared whole, which is
    what "no connection SHALL change" says. The cursor of `PLD-R09` does not exist until slice 27.5,
    and that slice adds its own half of this scenario.
    """
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        first = await add_plaid_connection(database, name="First Platypus Bank")
        second = await add_plaid_connection(
            database, name="Second Platypus Bank", state="NEEDS_REATTACH"
        )
        before = {one: await sync.connection_row(database, one) for one in (first, second)}
        first_check = (await key_rows(database))[0]["checked_at"]

        plaid.client_id = A_SECOND_CLIENT_ID
        plaid.secret = A_SECOND_SECRET
        clock.advance(timedelta(hours=1))
        replaced = await enter_plaid_keys(
            sam, token=sam_token, client_id=A_SECOND_CLIENT_ID, secret=A_SECOND_SECRET
        )
        assert replaced.status_code == 200, replaced.text

    assert {one: await sync.connection_row(database, one) for one in (first, second)} == before
    rows = await key_rows(database)
    assert len(rows) == 1, "the household holds at most one set of keys"
    assert rows[0]["checked_at"] > first_check
    held = json.loads(the_cipher(database).decrypt(str(rows[0]["encrypted_keys"])))
    assert held == {"client_id": A_SECOND_CLIENT_ID, "secret": A_SECOND_SECRET}
    assert len(plaid.requests_to(KEYS_PATH)) == 2, "each entry is checked once"


@pytest.mark.anyio
async def test_PLD_S02_a_refused_replacement_keeps_the_keys_that_were_held(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-R01`: a pair Plaid refuses stores nothing, so the first pair is still held."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        before = await key_rows(database)
        refused = await enter_plaid_keys(
            sam, token=sam_token, client_id=A_SECOND_CLIENT_ID, secret=A_SECOND_SECRET
        )
        assert refused.status_code == 422, refused.text

    assert await key_rows(database) == before


@pytest.mark.anyio
async def test_PLD_S03_no_answer_log_audit_or_row_holds_a_key_or_the_link_token(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S03`, `PLD-R02`, `SYN-R11`, `SPD-R30`: five places, and the one answer that may.

    The keys are entered, refused once and replaced, a link token is asked for, and a connection is
    disconnected, so every writer this slice has is reached. The secret, the client ID and the
    link token are searched for in every answer, in the log, in the audit trail and in every row
    but the one sealed column; and the link token has to be in the one answer that returns it
    (the amended `PLD-R02`) and in no other place.
    """
    stream = io.StringIO()
    app = plaid_app(database, plaid=plaid, clock=clock)
    configure_logging(level="info", stream=stream)
    answers: list[str] = []
    async with api.signed_in(app) as (sam, sam_token):
        entered = await enter_plaid_keys(sam, token=sam_token)
        answers.append(entered.text)
        answers.append((await read_plaid_keys(sam)).text)
        refused = await enter_plaid_keys(
            sam, token=sam_token, client_id=A_SECOND_CLIENT_ID, secret=A_SECOND_SECRET
        )
        assert refused.status_code == 422, refused.text
        answers.append(refused.text)
        gone = await add_plaid_connection(database, name="First Platypus Bank")
        answers.append((await sync.disconnect_connection(sam, gone, token=sam_token)).text)
        answers.append((await sync.read_connections(sam)).text)
        asked = await ask_for_a_link_token(sam, token=sam_token)
        assert asked.status_code == 200, asked.text
        assert asked.json()["link_token"] == LINK_TOKEN, "the one answer that may carries it"
    written = stream.getvalue()

    audit = json.dumps(
        [dict(one, details=one["details"]) for one in await identity.audit_rows(database)],
        default=str,
    )
    rows = json.dumps(
        [
            {key: value for key, value in one.items() if key != "encrypted_keys"}
            for one in await key_rows(database)
        ]
        + [
            {key: value for key, value in one.items() if key != "encrypted_access_url"}
            for one in await sync.connection_rows(database)
        ]
        + await sync.run_rows(database),
        default=str,
    )
    places = {
        "an answer": " ".join(answers),
        "the log": written,
        "the audit trail": audit,
        "a plain row": rows,
    }
    for where, text in places.items():
        for value in (SECRET, CLIENT_ID, A_SECOND_SECRET, A_SECOND_CLIENT_ID, LINK_TOKEN):
            assert value not in text, f"{where} holds {value!r}"
    sealed = json.dumps([str(one["encrypted_keys"]) for one in await key_rows(database)])
    for value in (SECRET, CLIENT_ID, LINK_TOKEN):
        assert value not in sealed, "the sealed column holds a value in the clear"


@pytest.mark.anyio
async def test_PLD_S05_a_household_with_no_keys_is_told_to_enter_them_first(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S05`, `PLD-R04`: no keys, no link token, and no request reaches Plaid."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        refused = await ask_for_a_link_token(sam, token=sam_token)
        assert refused.status_code == 409, refused.text
        refusal = refused.json()["error"]
        assert refusal["code"] == "plaid_keys_missing"
        assert "keys" in refusal["message"]
        assert "first" in refusal["message"]

    assert plaid.requests == (), "a refused ask reached Plaid"


@pytest.mark.anyio
async def test_PLD_S05_ten_live_connections_fill_the_room_and_one_disconnected_frees_a_place(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S05`, `PLD-R04`, `SYN-R06`, `SYN-R53`: the number is ten, and it is Plaid's own."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        assert (await enter_plaid_keys(sam, token=sam_token)).status_code == 200
        ids = [await add_plaid_connection(database, name=f"Bank {n}") for n in range(10)]
        reached = len(plaid.requests)

        refused = await ask_for_a_link_token(sam, token=sam_token)
        assert refused.status_code == 409, refused.text
        refusal = refused.json()["error"]
        assert refusal["code"] == "too_many_connections"
        assert "Plaid" in refusal["message"]
        assert "10" in refusal["message"]
        assert len(plaid.requests) == reached, "a full service asked Plaid for a link token"
        assert plaid.requests_to(LINK_TOKEN_PATH) == ()

        gone = await sync.disconnect_connection(sam, ids[0], token=sam_token)
        assert gone.status_code == 200, gone.text
        allowed = await ask_for_a_link_token(sam, token=sam_token)
        assert allowed.status_code == 200, allowed.text
        assert len(plaid.requests_to(LINK_TOKEN_PATH)) == 1


@pytest.mark.anyio
async def test_PLD_S25_the_keys_facts_hold_the_ending_the_time_and_the_owner_and_nothing_more(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S25`, `PLD-R21`: what the page is told of keys it holds, and of keys it does not."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        none = await read_plaid_keys(sam)
        assert none.status_code == 200, none.text
        assert none.json() == {"keys": {"held": False}}, "a household with no keys says only so"

        entered = await enter_plaid_keys(sam, token=sam_token)
        assert entered.status_code == 200, entered.text
        read = await read_plaid_keys(sam)
        assert read.status_code == 200, read.text
        for answer in (entered, read):
            assert answer.json() == {
                "keys": {
                    "held": True,
                    "client_id_ends_in": THE_ENDING,
                    "checked_at": NOW.isoformat(),
                    "checked_by": "Sam",
                }
            }
            for value in (SECRET, CLIENT_ID):
                assert value not in answer.text, "the answer holds a key"
