"""PayPal's own routes, and the application pointed at the fake (`PLAN.md` §4, slice 23.3).

`specs/014-paypal.md` section 4 names the fake, and this is how a test reaches it: `paypal_app`
builds the real application with `PPL-R03`'s two test-only settings on and `PAYPAL_API_BASE` pointed
at the fake's loopback server, and the helpers below drive the routes of
`spendle.sync.api.connections`, so a test names an act rather than a string. Nothing here is
doubled: the client, the socket and the fake are the real ones, and the address a connection is
pointed at is the setting `PPL-R03` names rather than a seam of the test's own.
"""

from __future__ import annotations

from pathlib import Path

import httpx
from starlette.types import ASGIApp

from spendle.shared.domain.clock import Clock
from spendle.sync.application.retrying import Sleeper
from tests.support import api
from tests.support.database import TestDatabase
from tests.support.paypal_fake import FakePayPal

#: `PPL-R01`: the two ways a PayPal connection is made, each its own act and its own form.
PAYPAL_SYNC_PATH = "/api/connections/paypal/sync"
PAYPAL_FILE_PATH = "/api/connections/paypal/file"


def paypal_credential_path(connection_id: str) -> str:
    """`PPL-R07`: a new client ID and secret for one connection by sync."""
    return f"/api/connections/{connection_id}/paypal-credential"


def paypal_app(
    database: TestDatabase,
    *,
    paypal: FakePayPal,
    clock: Clock | None = None,
    sleeper: Sleeper | None = None,
) -> ASGIApp:
    """The application pointed at the fake, with the two test-only settings `PPL-R03` names.

    The base address is the *setting* rather than a parameter of `build`: `PPL-R03` says the address
    comes from `PAYPAL_API_BASE` and nothing a member enters, so a test that reached the fake any
    other way would prove nothing about the code a deployment runs.

    `sleeper` is the second seam beside the clock (`SYN-R42`): the waits between a run's retries are
    handed in as a callable, so a test that reads `PPL-R18`'s retries records them instead of
    spending them, and the process hands in nothing and waits for real.
    """
    return api.app_on(
        database,
        clock=clock,
        sleeper=sleeper,
        SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1",
        PAYPAL_ALLOW_LOCAL_ADDRESSES="1",
        PAYPAL_API_BASE=paypal.base,
    )


async def add_paypal_connection(
    client: httpx.AsyncClient,
    *,
    client_id: str,
    secret: str,
    token: str | None,
    name: str | None = None,
) -> httpx.Response:
    """`POST /api/connections/paypal/sync`: `PPL-R01`'s way by sync, checked once (`PPL-R02`)."""
    body: dict[str, object] = {"client_id": client_id, "secret": secret}
    if name is not None:
        body["name"] = name
    return await client.post(PAYPAL_SYNC_PATH, json=body, headers=api.headers(token))


async def add_paypal_file_connection(
    client: httpx.AsyncClient, *, token: str | None, name: str | None = None
) -> httpx.Response:
    """`POST /api/connections/paypal/file`: `PPL-R01`'s way by file, which asks for a name alone."""
    body: dict[str, object] = {}
    if name is not None:
        body["name"] = name
    return await client.post(PAYPAL_FILE_PATH, json=body, headers=api.headers(token))


async def replace_paypal_credential(
    client: httpx.AsyncClient,
    connection_id: str,
    *,
    client_id: str,
    secret: str,
    token: str | None,
) -> httpx.Response:
    """`POST /api/connections/{id}/paypal-credential`: `PPL-R07`'s new client ID and secret."""
    body = {"client_id": client_id, "secret": secret}
    return await client.post(
        paypal_credential_path(connection_id), json=body, headers=api.headers(token)
    )


async def a_paypal_connection(
    client: httpx.AsyncClient, *, token: str | None, name: str = "Shop PayPal"
) -> str:
    """One PayPal connection by sync, made through the route, answering its id (`PPL-S01`)."""
    made = await add_paypal_connection(
        client, client_id=A_CLIENT_ID, secret=A_SECRET, token=token, name=name
    )
    assert made.status_code == 201, made.text
    return str(made.json()["connection"]["id"])


async def a_paypal_connection_by_file(
    client: httpx.AsyncClient, *, token: str | None, name: str = "Alex's PayPal"
) -> str:
    """One PayPal connection by file, made through the route, answering its id (`PPL-S05`)."""
    made = await add_paypal_file_connection(client, token=token, name=name)
    assert made.status_code == 201, made.text
    return str(made.json()["connection"]["id"])


#: `PPL-R02`: a client ID and secret a test pastes. Neither is a secret — the fake of section 4 has
#: nothing to protect — and neither is a value any deployment holds.
A_CLIENT_ID = "AYx7kN2qD8vLmP0rT5wZ3bE9hJ6cF1sG4uR8nV2yK0aQ"
A_SECRET = "EXAMPLE-SECRET-VALUE-0000"

#: `PPL-R20`: the activity files the tests import, written from the documented columns of
#: `docs/research/paypal.md` section 3 rather than downloaded from PayPal.
ACTIVITY_FILES = Path(__file__).parent / "paypal_activity"


def the_activity_file(name: str = "Download.CSV") -> tuple[str, bytes]:
    """One fixture file, by the name a browser sends and its own bytes (`PPL-R20`)."""
    path = ACTIVITY_FILES / name
    assert path.is_file(), f"there is no fixture file {name}"
    return name, path.read_bytes()


def connection_import_path(connection_id: str) -> str:
    """`PPL-R20`: **Import file** on one connection, which is where a file's rows are stored."""
    return f"/api/connections/{connection_id}/import"


def connection_import_preview_path(connection_id: str) -> str:
    """`PPL-R20`, `ACC-R41`: the same file, read to be checked, storing nothing."""
    return f"{connection_import_path(connection_id)}/preview"


async def preview_an_activity_file(
    client: httpx.AsyncClient,
    connection_id: str,
    *,
    token: str | None,
    content: bytes,
    file_name: str = "Download.CSV",
) -> httpx.Response:
    """`POST /api/connections/{id}/import/preview`: the file's first rows and its counts."""
    return await client.post(
        connection_import_preview_path(connection_id),
        files={"file": (file_name, content, "text/csv")},
        headers=api.headers(token),
    )


async def import_an_activity_file(
    client: httpx.AsyncClient,
    connection_id: str,
    *,
    token: str | None,
    content: bytes,
    file_name: str = "Download.CSV",
) -> httpx.Response:
    """`POST /api/connections/{id}/import`: the file is stored, and the answer is its report."""
    return await client.post(
        connection_import_path(connection_id),
        files={"file": (file_name, content, "text/csv")},
        headers=api.headers(token),
    )
