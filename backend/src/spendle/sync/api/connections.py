"""The connection resource, and the act that makes one: the claim of a setup token (`SYN-S01`).

One route, and it is the only one slice 3.2 has: `POST /api/connections/claim` reads a pasted setup
token, claims it with one request to the address it names, and answers with the address it claimed.
It resolves the viewer before it does anything and it is a write, so a request with no identity and
a request with no session token are both refused before a token is read (`IDN-R41`, `IDN-R48`), and
only an Owner gets past the use case's own rule (`SYN-R01`).

What the route does not decide is anything a rule decides. The token is read as text and judged by
`sync.domain`, so a paste that is not Base64, a paste that names an address that is not `https` and
a paste that names a loopback address are one kind of refusal — a code a client branches on, a
sentence a member reads and the field the form marks — rather than the framework's own body shape
(`SPD-R27`).

The record a claim becomes — its name, its state, the encrypted Access URL — is `SYN-R07`'s and
`SYN-R08`'s, and it arrives with the tables of slice 3.4. This route does the claim itself, which is
`SYN-R01` to `R05` in full.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.sync.api.facts import MadeClaimFacts, claim_facts
from spendle.sync.api.viewer import RequestViewer
from spendle.sync.application.claim import ClaimConnection

#: `SYN-R01`: the connection resource, and the one act on it this slice has.
CONNECTIONS_PATH = "/api/connections"
CLAIM_PATH = f"{CONNECTIONS_PATH}/claim"


class ClaimSubmission(BaseModel):
    """`SYN-R02`: the one thing a claim carries — the setup token a member pasted."""

    model_config = ConfigDict(extra="forbid")

    setup_token: str


def connections_router(
    *, viewer_for: RequestViewer, claim_connection: ClaimConnection
) -> APIRouter:
    """The router over the connections and the acts on them."""
    router = APIRouter()

    @router.post(CLAIM_PATH, response_model=None)
    async def claim_a_token(request: Request, submission: ClaimSubmission) -> Response:
        """`SYN-S01` to `S05`, `S09`, `SYN-R01` to `SYN-R05`: a pasted token, claimed once."""
        viewer = await viewer_for(request, writes=True)
        claim = await claim_connection(viewer=viewer, setup_token=submission.setup_token)
        return JSONResponse(MadeClaimFacts(claim=claim_facts(claim)).model_dump())

    return router
