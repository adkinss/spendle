"""Members and roles, which are an active Owner's work: `IDN-R09` to `IDN-R11`, `IDN-R44`,
`IDN-R46`.

Four routes, and every one of them is refused by role before anything is read (`IDN-R50`): the
member list, a role change, a deactivation, and the reactivation that gives a member their access
back. What a MEMBER or a VIEWER gets back names the role that may not act, and no member row is read
to produce it.

The deactivation and the reactivation are one act each rather than one route that toggles:
`IDN-R46` restores a member whose sessions `IDN-R44` ended, and a route that guessed which of the
two was meant would either repeat an act or lose the instant that the first one happened.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.identity.api.asking import asking_for
from spendle.identity.api.facts import MembersFacts, member_facts
from spendle.identity.application.members import (
    ChangeMemberRole,
    DeactivateMember,
    ReactivateMember,
    ReadMembers,
)
from spendle.identity.application.who_is_asking import WhoIsAsking
from spendle.shared.domain.viewer import Role


class RoleSubmission(BaseModel):
    """`IDN-R09`: the role a member should hold; `IDN-R26` keeps invitations out of it."""

    model_config = ConfigDict(extra="forbid")

    role: Role


def members_router(
    *,
    who: WhoIsAsking,
    read_members: ReadMembers,
    change_role: ChangeMemberRole,
    deactivate_member: DeactivateMember,
    reactivate_member: ReactivateMember,
) -> APIRouter:
    """The router over the member list, a role, a deactivation and a reactivation."""
    router = APIRouter()

    @router.get("/api/members", response_model=None)
    async def the_member_list(request: Request) -> Response:
        """`IDN-S08`, `IDN-R47`: every member, deactivated ones marked rather than hidden."""
        asking = await asking_for(request, who=who)
        held = await read_members(asking)
        return JSONResponse(MembersFacts(members=[member_facts(one) for one in held]).model_dump())

    @router.patch("/api/members/{member_id}/role", response_model=None)
    async def change_a_role(
        request: Request, member_id: str, submission: RoleSubmission
    ) -> Response:
        """`IDN-R09`: another member's role, which nobody may change for themselves (`IDN-R10`)."""
        asking = await asking_for(request, who=who, writes=True)
        changed = await change_role(asking=asking, member_id=member_id, role=submission.role)
        return JSONResponse(member_facts(changed).model_dump())

    @router.post("/api/members/{member_id}/deactivate", response_model=None)
    async def deactivate_a_member(request: Request, member_id: str) -> Response:
        """`IDN-R44`: the member cannot sign in any more, and every session of theirs is gone."""
        asking = await asking_for(request, who=who, writes=True)
        deactivated = await deactivate_member(asking=asking, member_id=member_id)
        return JSONResponse(member_facts(deactivated).model_dump())

    @router.post("/api/members/{member_id}/reactivate", response_model=None)
    async def reactivate_a_member(request: Request, member_id: str) -> Response:
        """`IDN-R46`: their access comes back with their role, and their sessions do not."""
        asking = await asking_for(request, who=who, writes=True)
        reactivated = await reactivate_member(asking=asking, member_id=member_id)
        return JSONResponse(member_facts(reactivated).model_dump())

    return router
