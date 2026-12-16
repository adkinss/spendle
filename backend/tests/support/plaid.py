"""Plaid's own routes, and the application pointed at the fake (`PLAN.md` §4, slice 27.3).

`specs/016-plaid.md` section 4 names the fake, and this is how a test reaches it: `plaid_app` builds
the real application with `PLD-R03`'s test-only setting on and `PLAID_ENV` holding the fake's
loopback address, and the helpers below drive the routes of `spendle.sync.api.plaid`, so a test
names an act rather than a string. Nothing here is doubled: the client, the socket and the fake are
the real ones, and the address Plaid is called at is the setting `PLD-R03` names.
"""

from __future__ import annotations

import httpx
from starlette.types import ASGIApp

from spendle.shared.domain.clock import Clock
from spendle.sync.application.retrying import Sleeper
from tests.support import api
from tests.support.database import TestDatabase
from tests.support.plaid_fake import CLIENT_ID, INSTITUTION_NAME, PUBLIC_TOKEN, SECRET, FakePlaid

#: `PLD-R01`, `PLD-R21`: the household's keys, entered and read on the Plaid page.
PLAID_KEYS_PATH = "/api/plaid/keys"
#: `PLD-R05`: *Connect a bank* asks the server for a link token here, and nowhere else.
PLAID_LINK_PATH = "/api/plaid/link-token"
#: `PLD-R07`: Link's success is sent here, and a connection is made by it.
PLAID_CONNECTIONS_PATH = "/api/plaid/connections"


def plaid_app(
    database: TestDatabase,
    *,
    plaid: FakePlaid,
    clock: Clock | None = None,
    sleeper: Sleeper | None = None,
) -> ASGIApp:
    """The application pointed at the fake, with the test-only setting `PLD-R03` names on.

    The address is the *setting* rather than a parameter of `build`: `PLD-R03` says it comes from
    `PLAID_ENV` and from nothing a member enters, so a test that reached the fake any other way
    would prove nothing about the code a deployment runs.
    """
    return api.app_on(
        database,
        clock=clock,
        sleeper=sleeper,
        PLAID_ALLOW_LOCAL_ADDRESSES="1",
        PLAID_ENV=plaid.base,
    )


async def enter_plaid_keys(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    client_id: str = CLIENT_ID,
    secret: str = SECRET,
) -> httpx.Response:
    """`PUT /api/plaid/keys`: `PLD-R01`'s keys, checked once, and replaced the same way."""
    body = {"client_id": client_id, "secret": secret}
    return await client.put(PLAID_KEYS_PATH, json=body, headers=api.headers(token))


async def read_plaid_keys(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/plaid/keys`: `PLD-R21`'s facts about the keys, and never the keys."""
    return await client.get(PLAID_KEYS_PATH)


async def ask_for_a_link_token(client: httpx.AsyncClient, *, token: str | None) -> httpx.Response:
    """`POST /api/plaid/link-token`: `PLD-R05`'s first step of *Connect a bank*."""
    return await client.post(PLAID_LINK_PATH, json={}, headers=api.headers(token))


def plaid_connection_path(connection_id: str, act: str) -> str:
    """`PLD-R08`: an act on one Plaid connection, `link-token` or `reconnect`."""
    return f"{PLAID_CONNECTIONS_PATH}/{connection_id}/{act}"


async def connect_a_bank(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    public_token: str = PUBLIC_TOKEN,
    institution_name: str | None = INSTITUTION_NAME,
) -> httpx.Response:
    """`POST /api/plaid/connections`: what Link's success sends, which is `PLD-R07`'s exchange."""
    body: dict[str, str] = {"public_token": public_token}
    if institution_name is not None:
        body["institution_name"] = institution_name
    return await client.post(PLAID_CONNECTIONS_PATH, json=body, headers=api.headers(token))


async def ask_for_an_update_link_token(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/plaid/connections/{id}/link-token`: `PLD-R08`'s Link in update mode."""
    return await client.post(
        plaid_connection_path(connection_id, "link-token"), json={}, headers=api.headers(token)
    )


async def reconnect_with_plaid(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/plaid/connections/{id}/reconnect`: what update mode's success sends."""
    return await client.post(
        plaid_connection_path(connection_id, "reconnect"), json={}, headers=api.headers(token)
    )
