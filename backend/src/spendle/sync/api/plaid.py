"""The Plaid page's routes: the household's keys, and the link token (`PLD-R01` to `R05`, `R21`).

Three routes. `PUT /api/plaid/keys` enters the household's keys, checked by exactly one call to
Plaid, and replaces any held (`PLD-S01`, `PLD-S02`). `GET /api/plaid/keys` answers what Spendle
holds about them and never the keys (`PLD-R21`, `PLD-S25`). `POST /api/plaid/link-token` is the
first step of *Connect a bank* (`PLD-R05`), and its answer is the **one** place a link token
appears, which is the exception the amended `PLD-R02` names.

Every route resolves the viewer before it does anything, and every write asks for the right one
(`writes=True`, `IDN-R41`); only an Owner gets past the use cases' own rule (`SYN-R01`). What a
route does not decide is anything a rule decides: the two values are read as text and judged by
the check itself, so a paste Plaid refuses is the refusal `PLD-R01` asks for and not the
framework's own body shape (`SPD-R27`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.sync.api.facts import MadeConnectionFacts, connection_facts
from spendle.sync.api.viewer import RequestViewer
from spendle.sync.application.plaid import (
    AskForALinkToken,
    AskForAnUpdateLinkToken,
    ConnectABank,
    EnterPlaidKeys,
    KeysFacts,
    ReadPlaidKeys,
    ReconnectWithPlaid,
)

#: `PLD-R01`, `PLD-R21`: the household's keys, entered and read on the Plaid page.
PLAID_KEYS_PATH = "/api/plaid/keys"
#: `PLD-R05`: *Connect a bank* asks for a link token here, and nowhere else.
PLAID_LINK_PATH = "/api/plaid/link-token"
#: `PLD-R07`, `PLD-R08`: Link's success is sent here, and so is update mode's.
PLAID_CONNECTIONS_PATH = "/api/plaid/connections"
CREATED = 201


class PlaidKeysSubmission(BaseModel):
    """`PLD-R01`: the client ID and secret an Owner entered, and nothing else.

    `extra="forbid"`, because what this act stores is two values, and a body carrying a third would
    be asking for an act that does not exist.
    """

    model_config = ConfigDict(extra="forbid")

    client_id: str
    secret: str


class LinkSuccess(BaseModel):
    """`PLD-R07`: what Link's success hands the page, and so what the page sends on.

    The institution's name is the one Link showed the member, and it is optional, because a
    connection without one is named *Plaid*. `extra="forbid"`: a third value is an act that does
    not exist.
    """

    model_config = ConfigDict(extra="forbid")

    public_token: str
    institution_name: str | None = None


class PlaidKeysFacts(BaseModel):
    """`PLD-R21`: what the page is told about the keys. A household with none is told only that."""

    held: bool
    client_id_ends_in: str | None = None
    checked_at: str | None = None
    checked_by: str | None = None


def keys_facts(facts: KeysFacts) -> dict[str, object]:
    """`PLD-R21`: the facts as an answer holds them, and nothing for keys that are not held."""
    if not facts.held:
        return {"keys": {"held": False}}
    held = PlaidKeysFacts(
        held=True,
        client_id_ends_in=facts.client_id_ends_in,
        checked_at=None if facts.checked_at is None else facts.checked_at.isoformat(),
        checked_by=facts.checked_by,
    )
    return {"keys": held.model_dump()}


def plaid_router(
    *,
    viewer_for: RequestViewer,
    enter_plaid_keys: EnterPlaidKeys,
    read_plaid_keys: ReadPlaidKeys,
    ask_for_a_link_token: AskForALinkToken,
    connect_a_bank: ConnectABank,
    ask_for_an_update_link_token: AskForAnUpdateLinkToken,
    reconnect_with_plaid: ReconnectWithPlaid,
) -> APIRouter:
    """The router over the household's Plaid keys and the first step of a connection."""
    router = APIRouter()

    @router.put(PLAID_KEYS_PATH, response_model=None)
    async def enter_the_keys(request: Request, submission: PlaidKeysSubmission) -> Response:
        """`PLD-S01`, `PLD-S02`, `PLD-R01`: keys checked once, stored, and any held replaced."""
        viewer = await viewer_for(request, writes=True)
        stored = await enter_plaid_keys(
            viewer=viewer, client_id=submission.client_id, secret=submission.secret
        )
        return JSONResponse(keys_facts(stored))

    @router.get(PLAID_KEYS_PATH, response_model=None)
    async def read_the_keys(request: Request) -> Response:
        """`PLD-S25`, `PLD-R21`: whether keys are held, how they end, who checked and when."""
        viewer = await viewer_for(request)
        return JSONResponse(keys_facts(await read_plaid_keys(viewer=viewer)))

    @router.post(PLAID_LINK_PATH, response_model=None)
    async def ask_for_the_link_token(request: Request) -> Response:
        """`PLD-S05`, `PLD-R05`: one link token, in the one answer that may carry it."""
        viewer = await viewer_for(request, writes=True)
        return JSONResponse({"link_token": await ask_for_a_link_token(viewer=viewer)})

    @router.post(PLAID_CONNECTIONS_PATH, response_model=None)
    async def connect_the_bank(request: Request, success: LinkSuccess) -> Response:
        """`PLD-S08`, `PLD-R07`: the public token exchanged once, and the connection it makes."""
        viewer = await viewer_for(request, writes=True)
        made = await connect_a_bank(
            viewer=viewer,
            public_token=success.public_token,
            institution_name=success.institution_name,
        )
        return JSONResponse(
            MadeConnectionFacts(connection=connection_facts(made)).model_dump(),
            status_code=CREATED,
        )

    @router.post(f"{PLAID_CONNECTIONS_PATH}/{{connection_id}}/link-token", response_model=None)
    async def ask_for_the_update_token(request: Request, connection_id: str) -> Response:
        """`PLD-R08`: one link token in update mode, for the connection's own Item."""
        viewer = await viewer_for(request, writes=True)
        token = await ask_for_an_update_link_token(viewer=viewer, connection_id=connection_id)
        return JSONResponse({"link_token": token})

    @router.post(f"{PLAID_CONNECTIONS_PATH}/{{connection_id}}/reconnect", response_model=None)
    async def reconnect_the_bank(request: Request, connection_id: str) -> Response:
        """`PLD-S10`, `PLD-R08`: update mode's success, and the connection `ACTIVE` again."""
        viewer = await viewer_for(request, writes=True)
        held = await reconnect_with_plaid(viewer=viewer, connection_id=connection_id)
        return JSONResponse(MadeConnectionFacts(connection=connection_facts(held)).model_dump())

    return router
