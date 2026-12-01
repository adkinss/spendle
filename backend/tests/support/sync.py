"""The connection area's routes, and the rows a test arranges (`PLAN.md` §4, slices 3.2 to 3.4).

`setup_token_for` makes the Base64 value the SimpleFIN Bridge hands a member (`SYN-R02`), and the
helpers below drive the real HTTP layer with the paths of `spendle.sync.api.connections`, so a test
names an act rather than a string. Nothing here is doubled: the token is the real encoding, and an
act made with it reaches the real client and the fake bank of `tests/support/simplefin_fake/`.

The row readers below them are the other half, and they exist for `SYN-S10`: "WHEN the database is
read directly" is a fact about the ciphertext in the row, so a test has to be able to read it
without the repository in the way. `tests/support/accounts.py` is the same shape for phase 2, and
`identity.py` for phase 1.
"""

from __future__ import annotations

import base64
from typing import Any

import httpx
import sqlalchemy as sa

from spendle.sync.adapters import tables
from tests.support import api
from tests.support.database import TestDatabase

#: `SYN-R01`: the connection resource, and every act this slice has on it.
CONNECTIONS_PATH = "/api/connections"
CLAIM_PATH = f"{CONNECTIONS_PATH}/claim"


def connection_validate_path(connection_id: str) -> str:
    """`SYN-R08`: the validation call of one connection."""
    return f"{CONNECTIONS_PATH}/{connection_id}/validate"


def connection_abandon_path(connection_id: str) -> str:
    """`SYN-R08`: the abandonment of one staged connection."""
    return f"{CONNECTIONS_PATH}/{connection_id}/abandon"


def connection_path(connection_id: str) -> str:
    """`SYN-R12`: one connection, addressed by its own id."""
    return f"{CONNECTIONS_PATH}/{connection_id}"


def setup_token_for(claim_address: str) -> str:
    """`SYN-R02`: the Base64 token that decodes to `claim_address`, as the Bridge hands one over.

    A test makes its own token by encoding the address it wants claimed, which is exactly what the
    Bridge does: what the application decodes is a real Base64 token, and no fixture stands in for
    the encoding a member's paste carries.
    """
    return base64.b64encode(claim_address.encode("utf-8")).decode("ascii")


async def claim_connection(
    client: httpx.AsyncClient,
    *,
    setup_token: str,
    token: str | None,
    connection_id: str | None = None,
    name: str | None = None,
) -> httpx.Response:
    """`POST /api/connections/claim`: a pasted setup token, claimed in one request (`SYN-R04`).

    `connection_id` is `SYN-R33`'s re-attach and `name` is `SYN-R07`'s; each is left out of the body
    unless a test names it, so a test says what it is about and nothing else.
    """
    body: dict[str, object] = {
        "setup_token": setup_token,
        **({} if connection_id is None else {"connection_id": connection_id}),
        **({} if name is None else {"name": name}),
    }
    return await client.post(CLAIM_PATH, json=body, headers=api.headers(token))


async def read_connections(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/connections`: the household's connections (`SYN-R07`, `SYN-R13`)."""
    return await client.get(CONNECTIONS_PATH)


async def validate_connection(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/connections/{id}/validate`: one call, and the state it leaves (`SYN-R08`)."""
    return await client.post(connection_validate_path(connection_id), headers=api.headers(token))


async def abandon_connection(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/connections/{id}/abandon`: a staged connection and its credential go (`R08`)."""
    return await client.post(connection_abandon_path(connection_id), headers=api.headers(token))


async def disconnect_connection(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE /api/connections/{id}`: the credential goes and the history stays (`SYN-R12`)."""
    return await client.delete(connection_path(connection_id), headers=api.headers(token))


async def rows(database: TestDatabase, table: sa.Table) -> list[dict[str, Any]]:
    """Every row of `table` as the database holds it, read straight from where the request wrote."""
    async with database.connect() as connection:
        result = await connection.execute(sa.select(table))
        return [dict(row) for row in result.mappings()]


async def connection_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored connection, oldest first (`SYN-R07`)."""
    held = await rows(database, tables.connections)
    return sorted(held, key=lambda row: (row["created_at"], str(row["id"])))


async def connection_row(database: TestDatabase, connection_id: str) -> dict[str, Any] | None:
    """One connection as the database holds it, ciphertext and all (`SYN-S10`)."""
    held = [
        row for row in await rows(database, tables.connections) if str(row["id"]) == connection_id
    ]
    assert len(held) <= 1, f"{len(held)} connections share the id {connection_id}"
    return held[0] if held else None
