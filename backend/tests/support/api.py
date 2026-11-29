"""The real application, built for one test file's database, and the setup handshake (`PLAN.md` §4).

Tests drive the real HTTP layer: the application the entrypoint builds, over a database the
migrations made, with the clock handed in as the seam (`FCT-R03`). Nothing of ours is doubled.

The two helpers below are the first-run flow of `IDN-S02` as a client lives it: a page asks
`GET /api/setup` for the page's facts and its setup token, and the submission carries that token
back in the header `IDN-R41` names. Every screen after this one is reached with a session cookie, so
`client` keeps cookies the way a browser does.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from starlette.types import ASGIApp

from spendle.entrypoints.api import build
from spendle.operations.adapters.environment import read_settings
from spendle.shared.domain.clock import Clock
from tests.support.database import TestDatabase
from tests.support.environment import environment_with

BASE_URL = "http://spendle.test"
HTTPS_BASE_URL = "https://spendle.test"
CSRF_HEADER = "X-CSRF-Token"
# The address a client reports unless a test says otherwise (`IDN-R35`, `IDN-R37`), and the port
# that goes with it, which is part of `scope["client"]` and which nothing in the application reads.
CLIENT_ADDRESS = "203.0.113.7"
CLIENT_PORT = 41100
# The setup page's own cookie, and the session it turns into (`IDN-R39`, `IDN-R41`).
SETUP_COOKIE = "spendle_setup"
SESSION_COOKIE = "spendle_session"
# A password that satisfies `IDN-R16` and is not either name of `IDN-S02`.
PASSWORD = "a-long-enough-passphrase"

SETUP_FIELDS: dict[str, str] = {
    "household_name": "The Smiths",
    "time_zone": "America/New_York",
    "login_name": "sam",
    "display_name": "Sam",
    "password": PASSWORD,
}


def app_on(database: TestDatabase, *, clock: Clock | None = None) -> ASGIApp:
    """The whole application, as the entrypoint builds it, pointed at this file's database."""
    settings = read_settings(environment_with(DATABASE_URL=database.url))
    return build(settings, clock=clock)


@asynccontextmanager
async def client(
    app: ASGIApp, *, base_url: str = BASE_URL, client_address: str = CLIENT_ADDRESS
) -> AsyncIterator[httpx.AsyncClient]:
    """A client over the application's own ASGI stack, keeping cookies as a browser does.

    The address is settable because `IDN-R35` locks one client address on its own, and because
    `IDN-R37` records it: a test that needs two addresses is two clients, which is exactly what the
    request's own `scope["client"]` is. A real deployment fills it from the socket, or from
    `X-Forwarded-For` when the reverse proxy of `docker/nginx.conf` sits in front.
    """
    transport = httpx.ASGITransport(app=app, client=(client_address, CLIENT_PORT))
    async with httpx.AsyncClient(transport=transport, base_url=base_url) as made:
        yield made


async def open_setup(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/setup`: the page's facts and the token its submission must carry (`IDN-R01`)."""
    return await client.get("/api/setup")


async def submit_setup(
    client: httpx.AsyncClient, *, token: str | None, **fields: str
) -> httpx.Response:
    """`POST /api/setup` with `SETUP_FIELDS` and whatever a test changes."""
    body = {**SETUP_FIELDS, **fields}
    headers = {} if token is None else {CSRF_HEADER: token}
    return await client.post("/api/setup", json=body, headers=headers)


async def set_up(client: httpx.AsyncClient, **fields: str) -> httpx.Response:
    """The whole first-run flow: ask for the token, then submit with it."""
    opened = await open_setup(client)
    return await submit_setup(client, token=opened.json()["csrf_token"], **fields)


async def sign_in(
    client: httpx.AsyncClient, *, login_name: str = "sam", password: str = PASSWORD
) -> httpx.Response:
    """`POST /api/sign-in` with the member of `SETUP_FIELDS` unless a test names another."""
    return await client.post("/api/sign-in", json={"login_name": login_name, "password": password})


async def sign_out(client: httpx.AsyncClient, *, token: str | None) -> httpx.Response:
    """`POST /api/sign-out`, carrying the session's own token in the header of `IDN-R41`."""
    headers = {} if token is None else {CSRF_HEADER: token}
    return await client.post("/api/sign-out", headers=headers)


def csrf_token_of(response: httpx.Response) -> str:
    """The per-session token a sign-in or a setup answers with, which a write must carry."""
    return str(response.json()["csrf_token"])
