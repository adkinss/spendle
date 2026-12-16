"""What a connection's bank reported, and the three decisions an Owner makes about it. `SYN-R14` to
`SYN-R20`, four routes under the connection they belong to: the reported list (`SYN-R14`, `R19`),
the mapping that makes a linked account (`SYN-R15`, `R17`, `R18`), the decision to ignore one
(`SYN-R16`) and the unmap that stops it syncing (`SYN-R20`). The second level under a connection is
what the approved mock draws — Map accounts and Run history are two screens of one connection — so
the paths hang off the connection rather than off a resource of their own. Every route resolves the
viewer before it does anything, and the three acts ask for a write (`writes=True`, `IDN-R41`): a
request with no identity and a request with no session token are both refused before a row is read,
and only an Owner gets past the use cases' own rule (`SYN-R01`). No route names a status or a rule:
what a currency the household does not keep, a reported account that is already mapped and a twin
connection mean is `sync.domain`'s, and it arrives here as a code a client branches on and a
sentence a member reads (`SPD-R27`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.sync.api.facts import (
    MadeReportedAccountFacts,
    reported_account_facts,
    reported_accounts_facts,
)
from spendle.sync.api.viewer import RequestViewer
from spendle.sync.application.mapping import (
    THE_DEFAULT_VISIBILITY,
    IgnoreReportedAccount,
    MapReportedAccount,
    MoveFeed,
    ReadReportedAccounts,
    UnmapReportedAccount,
)

#: `SYN-R14`: the accounts one connection's bank reported, which is a resource of that connection.
REPORTED_ACCOUNTS_PATH = "/api/connections/{connection_id}/reported-accounts"


def connection_reported_accounts_path(connection_id: str) -> str:
    """`SYN-R14`: the accounts one connection's bank reported, and what each became."""
    return f"/api/connections/{connection_id}/reported-accounts"


def reported_account_path(connection_id: str, reported_account_id: str) -> str:
    """`SYN-R15`, `SYN-R20`: one reported account, addressed by the row's own id. The row's id and
    not the source's own, because two connections may report the same source account id (`SYN-R19`)
    and a route has to name one of the two.
    """
    return f"{connection_reported_accounts_path(connection_id)}/{reported_account_id}"


class MappingSubmission(BaseModel):
    """`SYN-R15`: the facts a mapping gives the new linked account. `visibility` and
    `owner_member_id` are optional because `ACC-R04` and `ACC-R01` already say what an account is
    when the form says nothing: shared with the household, and owned by the member who made it —
    here, the Owner who is mapping.
    """

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    type: str | None = None
    visibility: str = THE_DEFAULT_VISIBILITY
    owner_member_id: str | None = None
    #: `SYN-R60`: an account that exists takes the feed instead of a new account being made.
    existing_account_id: str | None = None


class MoveSubmission(BaseModel):
    """`SYN-R61`: the reported account of another live connection that takes the feed."""

    model_config = ConfigDict(extra="forbid")

    to_connection_id: str
    to_reported_account_id: str


def reported_accounts_router(
    *,
    viewer_for: RequestViewer,
    read_reported_accounts: ReadReportedAccounts,
    map_reported_account: MapReportedAccount,
    ignore_reported_account: IgnoreReportedAccount,
    unmap_reported_account: UnmapReportedAccount,
    move_feed: MoveFeed,
) -> APIRouter:
    """The router over the accounts a connection's bank reported, and the acts on them."""
    router = APIRouter()

    @router.get(REPORTED_ACCOUNTS_PATH, response_model=None)
    async def the_reported_accounts(request: Request, connection_id: str) -> Response:
        """`SYN-R14`, `R19`, `R45`: what the bank reported, and what became of each account."""
        viewer = await viewer_for(request)
        seen = await read_reported_accounts(viewer=viewer, connection_id=connection_id)
        return JSONResponse(reported_accounts_facts(seen).model_dump())

    @router.post(f"{REPORTED_ACCOUNTS_PATH}/{{reported_account_id}}/map", response_model=None)
    async def map_a_reported_account(
        request: Request,
        connection_id: str,
        reported_account_id: str,
        submission: MappingSubmission,
    ) -> Response:
        """`SYN-S14`, `S16`, `S17`, `S18`, `SYN-R15`: one mapping, and the account it makes."""
        viewer = await viewer_for(request, writes=True)
        mapped = await map_reported_account(
            viewer=viewer,
            connection_id=connection_id,
            reported_account_id=reported_account_id,
            name=submission.name,
            type=submission.type,
            visibility=submission.visibility,
            owner_member_id=submission.owner_member_id,
            existing_account_id=submission.existing_account_id,
        )
        return JSONResponse(
            MadeReportedAccountFacts(reported_account=reported_account_facts(mapped)).model_dump()
        )

    @router.post(f"{REPORTED_ACCOUNTS_PATH}/{{reported_account_id}}/ignore", response_model=None)
    async def ignore_a_reported_account(
        request: Request, connection_id: str, reported_account_id: str
    ) -> Response:
        """`SYN-R16`: nothing of this account is tracked, and nothing is created."""
        viewer = await viewer_for(request, writes=True)
        ignored = await ignore_reported_account(
            viewer=viewer,
            connection_id=connection_id,
            reported_account_id=reported_account_id,
        )
        return JSONResponse(
            MadeReportedAccountFacts(reported_account=reported_account_facts(ignored)).model_dump()
        )

    @router.post(f"{REPORTED_ACCOUNTS_PATH}/{{reported_account_id}}/unmap", response_model=None)
    async def unmap_a_reported_account(
        request: Request, connection_id: str, reported_account_id: str
    ) -> Response:
        """`SYN-R20`: the mapping goes, and the linked account keeps its whole history."""
        viewer = await viewer_for(request, writes=True)
        unmapped = await unmap_reported_account(
            viewer=viewer,
            connection_id=connection_id,
            reported_account_id=reported_account_id,
        )
        return JSONResponse(
            MadeReportedAccountFacts(reported_account=reported_account_facts(unmapped)).model_dump()
        )

    @router.post(f"{REPORTED_ACCOUNTS_PATH}/{{reported_account_id}}/move", response_model=None)
    async def move_a_feed(
        request: Request, connection_id: str, reported_account_id: str, submission: MoveSubmission
    ) -> Response:
        """`SYN-S61`, `SYN-R61`: the feed of a mapped account moves to another connection."""
        viewer = await viewer_for(request, writes=True)
        moved = await move_feed(
            viewer=viewer,
            connection_id=connection_id,
            reported_account_id=reported_account_id,
            to_connection_id=submission.to_connection_id,
            to_reported_account_id=submission.to_reported_account_id,
        )
        return JSONResponse(
            MadeReportedAccountFacts(reported_account=reported_account_facts(moved)).model_dump()
        )

    return router
