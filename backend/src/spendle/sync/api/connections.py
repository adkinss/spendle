"""The connection resource and the acts on it: the claim, the list, the four acts on one, its run
history, and PayPal's three and Venmo's one.

Eleven routes, and the ones this area's slices added in turn. `POST /api/connections/claim` reads a
pasted setup token, claims it with one request to the address it names, and writes the connection it
becomes down (`SYN-S06`, `SYN-S09`). Beside it are the list (`SYN-R07`), the validation call of
`SYN-R08` (`SYN-S29`, `SYN-S30`), the abandonment of a staged connection (`SYN-S08`), the disconnect
(`SYN-S13`), the manual sync (`SYN-R22`) and the run history (`SYN-R48`). **Slice 3.9 adds the
seventh**, `PATCH /api/connections/{id}`: `SYN-R01` grants an Owner "create, edit or delete", the
approved Connections screen draws a Rename control, and until this route existed the middle word of
that list had nothing behind it. It is the only act here that reaches no bank and changes no state —
one column of `SYN-R07`'s record, judged by the same name rule a claim's name meets. **Slice 23.3
adds the next three**: PayPal's two ways of being made (`PPL-R01`) — a client ID and secret, and a
name alone — and the new client ID and secret Edit offers a connection by sync (`PPL-R07`). The two
creation routes are separate addresses rather than one body with a way in it, because the way is
chosen once and never changes, and each form draws exactly its own fields. **Slice 24.2 adds the
last**: `POST /api/connections/venmo` (`VNM-R01`), which is one address and one field because Venmo
has one way in — a name alone, and no credential to paste anywhere.

Every route resolves the viewer before it does anything, and every write asks for the right one
(`writes=True`, `IDN-R41`): a request with no identity and a request with no session token are both
refused before a token is read (`IDN-R41`, `IDN-R48`), and only an Owner gets past the use cases'
own rule (`SYN-R01`).

What a route does not decide is anything a rule decides. The token is read as text and judged by
`sync.domain`, so a paste that is not Base64, a paste that names an address that is not `https` and
a paste that names a loopback address are one kind of refusal — a code a client branches on, a
sentence a member reads and the field the form marks — rather than the framework's own body shape
(`SPD-R27`). No route names a status the bank answered with either: the adapter translates those,
and what a `402` or a `403` means is `sync.domain.states`'s.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.sync.api.facts import (
    AbandonedFacts,
    ConnectionsFacts,
    DisconnectedFacts,
    MadeClaimFacts,
    MadeConnectionFacts,
    MadeRunFacts,
    claim_facts,
    connection_facts,
    run_facts,
    runs_facts,
)
from spendle.sync.api.viewer import RequestViewer
from spendle.sync.application.claim import ClaimConnection
from spendle.sync.application.connections import (
    AbandonConnection,
    DisconnectConnection,
    ReadConnections,
    RenameConnection,
    ValidateConnection,
)
from spendle.sync.application.history import ReadRuns
from spendle.sync.application.paypal import (
    AddPayPalConnection,
    AddPayPalFileConnection,
    ReplacePayPalCredential,
)
from spendle.sync.application.syncing import SynchroniseConnection
from spendle.sync.application.venmo import AddVenmoConnection

#: `SYN-R01`: the connection resource, and every act this slice has on it.
CONNECTIONS_PATH = "/api/connections"
CLAIM_PATH = f"{CONNECTIONS_PATH}/claim"
#: `PPL-R01`: PayPal's two ways, each its own act and its own form, and `PPL-R07`'s credential.
PAYPAL_SYNC_PATH = f"{CONNECTIONS_PATH}/paypal/sync"
PAYPAL_FILE_PATH = f"{CONNECTIONS_PATH}/paypal/file"
#: `VNM-R01`: Venmo's one way in, which is a name alone — there is no second way to offer.
VENMO_PATH = f"{CONNECTIONS_PATH}/venmo"
#: `SYN-R08`: a deletion has nothing to say, and `204` is how it says that.
NO_CONTENT = 204
#: `PPL-R01`: a connection that was just made, which is what the two ways answer with.
CREATED = 201


def paypal_credential_path(connection_id: str) -> str:
    """`PPL-R07`: a new client ID and secret for one connection by sync."""
    return f"{CONNECTIONS_PATH}/{connection_id}/paypal-credential"


def connection_validate_path(connection_id: str) -> str:
    """`SYN-R08`: the validation call of one connection."""
    return f"{CONNECTIONS_PATH}/{connection_id}/validate"


def connection_abandon_path(connection_id: str) -> str:
    """`SYN-R08`: the abandonment of one staged connection."""
    return f"{CONNECTIONS_PATH}/{connection_id}/abandon"


class ClaimSubmission(BaseModel):
    """`SYN-R02`, `SYN-R07`: the token a member pasted, and what to call what it makes.

    `connection_id` is `SYN-R33`'s re-attach: a new setup token for a connection that already
    exists, which is the only thing that returns a `NEEDS_REATTACH` connection to `ACTIVE`. `name`
    is `SYN-R07`'s, and is left out by a form that has no name field — the address the token named
    is then the name.
    """

    model_config = ConfigDict(extra="forbid")

    setup_token: str
    connection_id: str | None = None
    name: str | None = None


class RenameSubmission(BaseModel):
    """`SYN-R01`, `SYN-R07`: the one fact of a connection a form may change.

    `extra="forbid"`, like the claim's submission, so a client that sends something this act does
    not change is told so rather than quietly ignored: a rename writes one column, and a body that
    carried a state or a credential would be a body asking for an act that does not exist.
    """

    model_config = ConfigDict(extra="forbid")

    name: str


class PayPalCredentialSubmission(BaseModel):
    """`PPL-R02`, `PPL-R05`: the client ID and secret a member pasted, and what to name it.

    `extra="forbid"`, for the rename's reason: what this act stores is a credential, a name and the
    way, and a body carrying a way or a state would be asking for an act that does not exist. The
    two values are read as text and judged by the check itself — a paste that PayPal refuses is the
    refusal `PPL-R02` asks for, not the framework's own body shape (`SPD-R27`).
    """

    model_config = ConfigDict(extra="forbid")

    client_id: str
    secret: str
    name: str | None = None


class PayPalNewCredentialSubmission(BaseModel):
    """`PPL-R07`: a new client ID and secret for a connection that already exists."""

    model_config = ConfigDict(extra="forbid")

    client_id: str
    secret: str


class PayPalNameSubmission(BaseModel):
    """`PPL-R04`: the name alone a connection by file is made from.

    Every field is optional, because a connection by file is made from a name and the name itself is
    optional: the approved page says the field may be left empty, and Spendle then uses the word
    *PayPal* (`PPL-R02`). A body of nothing at all is therefore a valid way to make one.
    """

    model_config = ConfigDict(extra="forbid")

    name: str | None = None


class VenmoNameSubmission(BaseModel):
    """`VNM-R01`: the name alone a Venmo connection is made from, and nothing else.

    The same shape as PayPal's by-file submission and deliberately its own class: a Venmo connection
    has one way in, so there is no second form whose fields could be confused with this one, and
    `extra="forbid"` means a body carrying a credential or a way is refused rather than quietly
    ignored. A body of nothing at all is a valid way to make one — the name falls back to *Venmo*.
    """

    model_config = ConfigDict(extra="forbid")

    name: str | None = None


def connections_router(
    *,
    viewer_for: RequestViewer,
    claim_connection: ClaimConnection,
    read_connections: ReadConnections,
    validate_connection: ValidateConnection,
    abandon_connection: AbandonConnection,
    disconnect_connection: DisconnectConnection,
    rename_connection: RenameConnection,
    synchronise_connection: SynchroniseConnection,
    read_runs: ReadRuns,
    add_paypal_connection: AddPayPalConnection,
    add_paypal_file_connection: AddPayPalFileConnection,
    replace_paypal_credential: ReplacePayPalCredential,
    add_venmo_connection: AddVenmoConnection,
) -> APIRouter:
    """The router over the connections and the acts on them."""
    router = APIRouter()

    @router.post(CLAIM_PATH, response_model=None)
    async def claim_a_token(request: Request, submission: ClaimSubmission) -> Response:
        """`SYN-S01` to `S07`, `S09`, `SYN-R01` to `R07`: a pasted token, claimed once."""
        viewer = await viewer_for(request, writes=True)
        claim = await claim_connection(
            viewer=viewer,
            setup_token=submission.setup_token,
            connection_id=submission.connection_id,
            name=submission.name,
        )
        return JSONResponse(MadeClaimFacts(claim=claim_facts(claim)).model_dump())

    @router.post(PAYPAL_SYNC_PATH, response_model=None)
    async def add_a_paypal_connection(
        request: Request, submission: PayPalCredentialSubmission
    ) -> Response:
        """`PPL-S01`, `S02`, `PPL-R01`, `R02`: a pasted client ID and secret, checked once.

        A creation rather than an update, so the answer is `201` and the body is the connection the
        approved page lands on — the same shape every other act on one connection answers with.
        """
        viewer = await viewer_for(request, writes=True)
        made = await add_paypal_connection(
            viewer=viewer,
            client_id=submission.client_id,
            secret=submission.secret,
            name=submission.name,
        )
        return JSONResponse(
            MadeConnectionFacts(connection=connection_facts(made)).model_dump(),
            status_code=CREATED,
        )

    @router.post(PAYPAL_FILE_PATH, response_model=None)
    async def add_a_paypal_file_connection(
        request: Request, submission: PayPalNameSubmission
    ) -> Response:
        """`PPL-S05`, `PPL-R01`, `R04`: a name alone, one account, and no request at all."""
        viewer = await viewer_for(request, writes=True)
        made = await add_paypal_file_connection(viewer=viewer, name=submission.name)
        return JSONResponse(
            MadeConnectionFacts(connection=connection_facts(made)).model_dump(),
            status_code=CREATED,
        )

    @router.post(VENMO_PATH, response_model=None)
    async def add_a_venmo_connection(request: Request, submission: VenmoNameSubmission) -> Response:
        """`VNM-S01`, `VNM-R01`, `R02`: a name alone, one balance, and no request at all.

        One route rather than two, because Venmo has one way in (`VNM-R01`): there is no credential
        to paste and nothing to choose between, so a client sends a name and lands on the new
        connection's Edit page — the same `201` and the same body the other creations answer with.
        """
        viewer = await viewer_for(request, writes=True)
        made = await add_venmo_connection(viewer=viewer, name=submission.name)
        return JSONResponse(
            MadeConnectionFacts(connection=connection_facts(made)).model_dump(),
            status_code=CREATED,
        )

    @router.post(f"{CONNECTIONS_PATH}/{{connection_id}}/paypal-credential", response_model=None)
    async def replace_a_paypal_credential(
        request: Request, connection_id: str, submission: PayPalNewCredentialSubmission
    ) -> Response:
        """`PPL-S08`, `PPL-R07`: a new client ID and secret, checked as the first was."""
        viewer = await viewer_for(request, writes=True)
        held = await replace_paypal_credential(
            viewer=viewer,
            connection_id=connection_id,
            client_id=submission.client_id,
            secret=submission.secret,
        )
        return JSONResponse(MadeConnectionFacts(connection=connection_facts(held)).model_dump())

    @router.get(CONNECTIONS_PATH, response_model=None)
    async def the_connection_list(request: Request) -> Response:
        """`SYN-R07`, `SYN-R13`: the household's connections, removed ones among them."""
        viewer = await viewer_for(request)
        held = await read_connections(viewer=viewer)
        return JSONResponse(
            ConnectionsFacts(connections=[connection_facts(one) for one in held]).model_dump()
        )

    @router.post(f"{CONNECTIONS_PATH}/{{connection_id}}/validate", response_model=None)
    async def validate_a_connection(request: Request, connection_id: str) -> Response:
        """`SYN-S29`, `S30`, `SYN-R08`, `SYN-R32`, `SYN-R33`: one call, and the state it leaves."""
        viewer = await viewer_for(request, writes=True)
        held = await validate_connection(viewer=viewer, connection_id=connection_id)
        return JSONResponse(MadeConnectionFacts(connection=connection_facts(held)).model_dump())

    @router.post(f"{CONNECTIONS_PATH}/{{connection_id}}/abandon", response_model=None)
    async def abandon_a_connection(request: Request, connection_id: str) -> Response:
        """`SYN-S08`, `SYN-R08`: a staged connection and its credential are gone."""
        viewer = await viewer_for(request, writes=True)
        removal = await abandon_connection(viewer=viewer, connection_id=connection_id)
        if removal is None:
            return Response(status_code=NO_CONTENT)
        # `PLD-R20`: a Plaid connection's answer says what became of its Item.
        return JSONResponse(AbandonedFacts(item_removal=removal.value).model_dump())

    @router.delete(f"{CONNECTIONS_PATH}/{{connection_id}}", response_model=None)
    async def disconnect_a_connection(request: Request, connection_id: str) -> Response:
        """`SYN-S13`, `SYN-R12`, `SYN-R13`: the credential goes and the history stays."""
        viewer = await viewer_for(request, writes=True)
        held = await disconnect_connection(viewer=viewer, connection_id=connection_id)
        return JSONResponse(
            DisconnectedFacts(
                connection=connection_facts(held.connection),
                item_removal=None if held.item_removal is None else held.item_removal.value,
            ).model_dump()
        )

    @router.patch(f"{CONNECTIONS_PATH}/{{connection_id}}", response_model=None)
    async def rename_a_connection(
        request: Request, connection_id: str, submission: RenameSubmission
    ) -> Response:
        """`SYN-R01`, `SYN-R07`: the edit an Owner has, and the name's own shape.

        The one act on a connection that reaches no bank and moves no state, which is why it is a
        `PATCH` of the resource rather than a `POST` of its own: what it changes is the record the
        resource already is.
        """
        viewer = await viewer_for(request, writes=True)
        held = await rename_connection(
            viewer=viewer, connection_id=connection_id, name=submission.name
        )
        return JSONResponse(MadeConnectionFacts(connection=connection_facts(held)).model_dump())

    @router.post(f"{CONNECTIONS_PATH}/{{connection_id}}/sync", response_model=None)
    async def sync_a_connection(request: Request, connection_id: str) -> Response:
        """`SYN-S15`, `S19`, `S22` to `S25`, `S36` to `S42`: one sync, and the run it left behind.

        The answer is the run rather than the connection: what an Owner wants to read after starting
        one is what it did, and the connection's own state comes back on the next read of it.
        """
        viewer = await viewer_for(request, writes=True)
        run = await synchronise_connection(viewer=viewer, connection_id=connection_id)
        return JSONResponse(MadeRunFacts(run=run_facts(run)).model_dump())

    @router.get(f"{CONNECTIONS_PATH}/{{connection_id}}/runs", response_model=None)
    async def the_run_history(request: Request, connection_id: str) -> Response:
        """`SYN-S45`, `SYN-R48`: the last thirty runs of one connection, which only an Owner reads.

        A read, so no write token is asked for (`IDN-R41`), and an Owner's all the same: `SYN-R48`
        names the role, and `SYN-R01` refuses a `MEMBER` and a `VIEWER` the connection resource
        entirely.
        """
        viewer = await viewer_for(request)
        held = await read_runs(viewer=viewer, connection_id=connection_id)
        return JSONResponse(runs_facts(connection_id, held).model_dump())

    return router
