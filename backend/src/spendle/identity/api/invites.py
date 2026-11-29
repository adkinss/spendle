"""An Owner's invitations: creating one, reading them, and revoking one: `IDN-R19` to `IDN-R22`.

Three routes, all of them an active Owner's, and all three refused by role before anything is read
(`IDN-R50`): membership is not shared money data, and who may join the household is membership.

Creating an invitation answers with the token of its link exactly once (`IDN-R19`), which is what
the `links.html` screen copies. Reading them is what the members screen draws; revoking one is the
control beside a pending invitation, and the link stops working from that instant (`IDN-R21`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.identity.api.asking import asking_for
from spendle.identity.api.facts import (
    InvitationsFacts,
    MadeInvitationFacts,
    invitation_facts,
)
from spendle.identity.application.invitations import (
    CreateInvitation,
    ReadInvitations,
    RevokeInvitation,
)
from spendle.identity.application.who_is_asking import WhoIsAsking
from spendle.shared.domain.viewer import Role

#: `IDN-R19`: an invitation is created, and its one showing of the token is in the answer.
CREATED = 201


class InvitationSubmission(BaseModel):
    """`IDN-R19`, `IDN-R26`: the role to invite with, which is `MEMBER` or `VIEWER` and no other."""

    model_config = ConfigDict(extra="forbid")

    role: Role


def invites_router(
    *,
    who: WhoIsAsking,
    create_invitation: CreateInvitation,
    read_invitations: ReadInvitations,
    revoke_invitation: RevokeInvitation,
) -> APIRouter:
    """The router over an Owner's three acts on invitations."""
    router = APIRouter()

    @router.post("/api/invites", response_model=None, status_code=CREATED)
    async def create_an_invitation(request: Request, submission: InvitationSubmission) -> Response:
        """`IDN-R19`: a pending invitation, and the token of its link, which is shown once."""
        asking = await asking_for(request, who=who, writes=True)
        made = await create_invitation(asking=asking, role=submission.role)
        return JSONResponse(
            MadeInvitationFacts(
                invitation=invitation_facts(made.invitation), token=made.token
            ).model_dump(),
            status_code=CREATED,
        )

    @router.get("/api/invites", response_model=None)
    async def the_invitations(request: Request) -> Response:
        """`IDN-R20`: every invitation, each with the state it stands in now."""
        asking = await asking_for(request, who=who)
        held = await read_invitations(asking)
        return JSONResponse(
            InvitationsFacts(
                invitations=[invitation_facts(one.invitation, state=one.state) for one in held]
            ).model_dump()
        )

    @router.post("/api/invites/{invitation_id}/revoke", response_model=None)
    async def revoke_an_invitation(request: Request, invitation_id: str) -> Response:
        """`IDN-R21`: a pending invitation stops working, and the act is recorded."""
        asking = await asking_for(request, who=who, writes=True)
        revoked = await revoke_invitation(asking=asking, invitation_id=invitation_id)
        return JSONResponse(invitation_facts(revoked).model_dump())

    return router
