"""The connection area's route, and the token a test pastes into it (`PLAN.md` §4, slice 3.2).

`setup_token_for` makes the Base64 value the SimpleFIN Bridge hands a member (`SYN-R02`), and
`claim_connection` drives the real HTTP layer with the path of `spendle.sync.api.connections`, so a
test names an act rather than a string. Nothing here is doubled: the token is the real encoding, and
a claim made with it reaches the real client and the fake bank of `tests/support/simplefin_fake/`.

`tests/support/accounts.py` is the same shape for phase 2, and `identity.py` for phase 1.
"""

from __future__ import annotations

import base64

import httpx

from tests.support import api

#: `SYN-R01`: the connection resource, and the one act slice 3.2 adds to it — the claim of a token.
CONNECTIONS_PATH = "/api/connections"
CLAIM_PATH = f"{CONNECTIONS_PATH}/claim"


def setup_token_for(claim_address: str) -> str:
    """`SYN-R02`: the Base64 token that decodes to `claim_address`, as the Bridge hands one over.

    A test makes its own token by encoding the address it wants claimed, which is exactly what the
    Bridge does: what the application decodes is a real Base64 token, and no fixture stands in for
    the encoding a member's paste carries.
    """
    return base64.b64encode(claim_address.encode("utf-8")).decode("ascii")


async def claim_connection(
    client: httpx.AsyncClient, *, setup_token: str, token: str | None
) -> httpx.Response:
    """`POST /api/connections/claim`: a pasted setup token, claimed in one request (`SYN-R04`)."""
    body = {"setup_token": setup_token}
    return await client.post(CLAIM_PATH, json=body, headers=api.headers(token))
