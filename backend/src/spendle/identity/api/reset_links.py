"""The address inside a reset link: `IDN-R29` and `IDN-R30`.

Two routes and no session between them, exactly like the invitation's link. The first is the
new-password page's facts: whose household, whose member, and when the link stops working. The
second is the one form that sets the password, ends every session of that member and signs them in,
all in one transaction (`IDN-R29`).

Neither carries the per-session token of `IDN-R41`, for the reason the invitation's acceptance does
not: there is no identity behind this request yet, and this request is the one that makes it. A link
that is unknown, expired or already used is refused with `IDN-R24`'s one sentence (`IDN-R30`), and
the refusal is made before the form is judged, so a dead link answers the same way whatever was sent
with it.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.identity.api.cookies import is_https, set_csrf_cookie, set_session_cookie
from spendle.identity.api.facts import SignedInFacts, member_facts, reset_page_facts
from spendle.identity.application.resets import ReadResetLink, SetPasswordFromReset


class NewPasswordSubmission(BaseModel):
    """`IDN-R29`: the password the member chose, which `IDN-R16` judges."""

    model_config = ConfigDict(extra="forbid")

    new_password: str


def reset_links_router(
    *, read_link: ReadResetLink, set_password: SetPasswordFromReset
) -> APIRouter:
    """The router over the two routes a reset link's address offers."""
    router = APIRouter()

    @router.get("/api/reset-links/{reset_token}", response_model=None)
    async def the_link_page(reset_token: str) -> Response:
        """`IDN-R29`: what the new-password page needs, or the one refusal of `IDN-R30`."""
        page = await read_link(reset_token)
        return JSONResponse(reset_page_facts(page).model_dump())

    @router.post("/api/reset-links/{reset_token}", response_model=None)
    async def set_the_password(
        request: Request, reset_token: str, submission: NewPasswordSubmission
    ) -> Response:
        """`IDN-R29`: the new password, the ended sessions and the session, or the refusal."""
        signed_in = await set_password(reset_token, new_password=submission.new_password)
        response = JSONResponse(
            SignedInFacts(
                member=member_facts(signed_in.member), csrf_token=signed_in.csrf_token
            ).model_dump()
        )
        set_session_cookie(response, signed_in.session_token, secure=is_https(request))
        set_csrf_cookie(response, signed_in.csrf_token, secure=is_https(request))
        return response

    return router
