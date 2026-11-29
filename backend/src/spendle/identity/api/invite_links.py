"""The address inside an invitation link: `IDN-R23` to `IDN-R26`.

Two routes and no session between them. The first is the accept page's facts: whose household, which
role, and when the link stops working. The second is the one form that makes the member, marks the
invitation `ACCEPTED` and signs the new member in, all in one transaction (`IDN-R23`).

Neither carries the per-session token of `IDN-R41`, for the reason `POST /api/sign-in` does not:
there is no identity behind this request yet, and the request is the one that makes it. The refusal
is the same for an unknown link, an expired one, a revoked one and a used one, in body, status and
headers (`IDN-R24`), which is why both routes refuse through `LinkRefused` and neither adds a field
to it.

The token is in the path, so it is in the address the Owner copies and nowhere else: nothing here
logs it, and no answer after this one contains it.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.identity.api.cookies import is_https, set_csrf_cookie, set_session_cookie
from spendle.identity.api.facts import SignedInFacts, invite_page_facts, member_facts
from spendle.identity.application.acceptance import (
    AcceptInvitation,
    JoinRequest,
    ReadInvitationLink,
)

#: `IDN-R23`: the member is created, and the response carries a session for them.
CREATED = 201


class JoinSubmission(BaseModel):
    """`IDN-R23`: the display name, the login name and the password the new member chooses."""

    model_config = ConfigDict(extra="forbid")

    display_name: str
    login_name: str
    password: str


def invite_links_router(*, read_link: ReadInvitationLink, accept: AcceptInvitation) -> APIRouter:
    """The router over the two routes a link's address offers."""
    router = APIRouter()

    @router.get("/api/invite-links/{invite_token}", response_model=None)
    async def the_link_page(invite_token: str) -> Response:
        """`IDN-R23`: what the accept page needs, or the one refusal of `IDN-R24`."""
        page = await read_link(invite_token)
        return JSONResponse(invite_page_facts(page).model_dump())

    @router.post(
        "/api/invite-links/{invite_token}/accept", response_model=None, status_code=CREATED
    )
    async def accept_the_link(
        request: Request, invite_token: str, submission: JoinSubmission
    ) -> Response:
        """`IDN-R23`: the member, the acceptance and the session, or the refusal that made none."""
        signed_in = await accept(
            invite_token,
            JoinRequest(
                login_name=submission.login_name,
                display_name=submission.display_name,
                password=submission.password,
            ),
        )
        response = JSONResponse(
            SignedInFacts(
                member=member_facts(signed_in.member), csrf_token=signed_in.csrf_token
            ).model_dump(),
            status_code=CREATED,
        )
        set_session_cookie(response, signed_in.session_token, secure=is_https(request))
        set_csrf_cookie(response, signed_in.csrf_token, secure=is_https(request))
        return response

    return router
