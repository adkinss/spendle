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
async def client(app: ASGIApp, *, base_url: str = BASE_URL) -> AsyncIterator[httpx.AsyncClient]:
    """A client over the application's own ASGI stack, keeping cookies as a browser does."""
    transport = httpx.ASGITransport(app=app)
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
