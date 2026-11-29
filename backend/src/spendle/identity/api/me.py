"""The member's own screens: who they are, their profile, their password and their sessions.

Four groups of routes, all of them about the member asking and none of them about another member:

- `GET /api/me` — the viewer identity of `IDN-R48`, which is what the shell renders the header from;
- `PATCH /api/me` — the display name and time zone of `IDN-R13`, carried in full;
- `POST /api/me/password` — the password change of `IDN-R18`, which ends every other session;
- `GET /api/me/sessions`, `DELETE /api/me/sessions/{id}` and `DELETE /api/me/sessions` — the
  sessions of `IDN-R43`: see them, end one, or end all others.

The reads carry no token; the three writes carry the session's own (`IDN-R41`), which is what
`writes=True` asks `WhoIsAsking` for before any use case runs.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.identity.api.asking import asking_for
from spendle.identity.api.facts import SessionsFacts, session_facts, viewer_facts
from spendle.identity.application.own_sessions import (
    EndOtherSessions,
    EndOwnSession,
    ReadOwnSessions,
)
from spendle.identity.application.password_change import ChangePassword
from spendle.identity.application.profile import ChangeOwnProfile, own_profile
from spendle.identity.application.who_is_asking import WhoIsAsking

ENDED = 204


class ProfileSubmission(BaseModel):
    """`IDN-R13`: the profile in full. A zone of null means the household's, not "leave as is"."""

    model_config = ConfigDict(extra="forbid")

    display_name: str
    time_zone: str | None


class PasswordSubmission(BaseModel):
    """`IDN-R18`: the current password, and the new one."""

    model_config = ConfigDict(extra="forbid")

    current_password: str
    new_password: str


def me_router(
    *,
    who: WhoIsAsking,
    read_sessions: ReadOwnSessions,
    end_session: EndOwnSession,
    end_others: EndOtherSessions,
    change_profile: ChangeOwnProfile,
    change_password: ChangePassword,
) -> APIRouter:
    """The router over the member's own routes, and nothing about anyone else."""
    router = APIRouter()

    @router.get("/api/me", response_model=None)
    async def the_viewer(request: Request) -> Response:
        """`IDN-R48`: the household, the member, the role and the time zone this request carries."""
        asking = await asking_for(request, who=who)
        return JSONResponse(viewer_facts(own_profile(asking)).model_dump())

    @router.patch("/api/me", response_model=None)
    async def change_my_profile(request: Request, submission: ProfileSubmission) -> Response:
        """`IDN-R13`: the two facts a member may change about themselves."""
        asking = await asking_for(request, who=who, writes=True)
        changed = await change_profile(
            asking=asking,
            display_name=submission.display_name,
            time_zone=submission.time_zone,
        )
        return JSONResponse(viewer_facts(changed).model_dump())

    @router.post("/api/me/password", response_model=None, status_code=ENDED)
    async def change_my_password(request: Request, submission: PasswordSubmission) -> Response:
        """`IDN-R18`: the new password is set, and every other session of this member ends."""
        asking = await asking_for(request, who=who, writes=True)
        await change_password(
            asking=asking,
            current_password=submission.current_password,
            new_password=submission.new_password,
        )
        return Response(status_code=ENDED)

    @router.get("/api/me/sessions", response_model=None)
    async def my_sessions(request: Request) -> Response:
        """`IDN-R43`: the sessions this member is signed in on, the one in use marked."""
        asking = await asking_for(request, who=who)
        held = await read_sessions(asking)
        return JSONResponse(
            SessionsFacts(sessions=[session_facts(one) for one in held]).model_dump()
        )

    @router.delete("/api/me/sessions/{session_id}", response_model=None, status_code=ENDED)
    async def end_one_session(request: Request, session_id: str) -> Response:
        """`IDN-R43`: one of this member's own sessions ends; the one in use does not."""
        asking = await asking_for(request, who=who, writes=True)
        await end_session(asking=asking, session_id=session_id)
        return Response(status_code=ENDED)

    @router.delete("/api/me/sessions", response_model=None, status_code=ENDED)
    async def end_every_other_session(request: Request) -> Response:
        """`IDN-R43`: every session of this member ends except the one asking."""
        asking = await asking_for(request, who=who, writes=True)
        await end_others(asking)
        return Response(status_code=ENDED)

    return router
