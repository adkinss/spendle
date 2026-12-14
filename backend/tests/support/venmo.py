"""Venmo's one route, and the application pointed at nothing (`PLAN.md` §4, slice 24.2).

`specs/015-venmo.md` section 4 names **no fake**, and that is the point: a Venmo connection makes no
outbound request (`VNM-R01`), so there is no server for a double to stand in for. `venmo_app` builds
the real application with no address of Venmo's anywhere, and a test that makes a Venmo connection
proves "no request is made anywhere" by showing that the two clients the application *does* have —
the bank's and PayPal's — are untouched (`VNM-S01`, `VNM-S04`).

The helper below drives the route of `spendle.sync.api.connections`, so a test names an act rather
than a string.
"""

from __future__ import annotations

import httpx
from starlette.types import ASGIApp

from spendle.shared.domain.clock import Clock
from tests.support import api
from tests.support.database import TestDatabase

#: `SYN-R55`, `VNM-R01`: the Venmo page's own act, which is a name alone.
VENMO_PATH = "/api/connections/venmo"


def venmo_app(database: TestDatabase, *, clock: Clock | None = None) -> ASGIApp:
    """The whole application on this file's database, with nothing pointed at Venmo.

    The test-only setting `SYN-R03` names is on, so the same application can also claim a SimpleFIN
    connection through the fake bank of `003` section 4 — which is what `VNM-S02`'s second half
    needs to show that Venmo's room is not SimpleFIN's.
    """
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


async def add_venmo_connection(
    client: httpx.AsyncClient, *, token: str | None, name: str | None = None
) -> httpx.Response:
    """`POST /api/connections/venmo`: `VNM-R01`'s one way, which asks for a name alone.

    Every field is optional, as PayPal's by-file form is: the approved page says the name may be
    left empty, and Spendle then uses the word *Venmo*.
    """
    body: dict[str, object] = {}
    if name is not None:
        body["name"] = name
    return await client.post(VENMO_PATH, json=body, headers=api.headers(token))


async def a_venmo_connection(
    client: httpx.AsyncClient, *, token: str | None, name: str = "Alex's Venmo"
) -> str:
    """One Venmo connection, made through the route, answering its id (`VNM-S01`)."""
    made = await add_venmo_connection(client, token=token, name=name)
    assert made.status_code == 201, made.text
    return str(made.json()["connection"]["id"])
