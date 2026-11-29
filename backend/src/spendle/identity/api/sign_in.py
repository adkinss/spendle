"""Signing in: `IDN-R34` to `IDN-R37`.

One route, and one refusal that covers four causes. The response is the shape setup's is: who is
signed in, and the per-session token a later request that changes data must carry (`IDN-R41`), with
the session cookie of `IDN-R39` beside it. Those two facts are `api/facts.py`'s `SignedInFacts`,
which is the same answer accepting an invitation gives (`IDN-R23`): one shape for one thing.

Sign-in carries no token of its own. `IDN-R41` is written for a request that has a session's token
to carry, and this is the request that makes one; there is also nothing here for a page on another
origin to win, because the instance holds one household and a member can only be signed in as
themselves. The progress note records the reading, and `IDN-R41` is enforced from the first route
that has a session: signing out, and every write after it.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from spendle.identity.api.client import client_address
from spendle.identity.api.cookies import is_https, set_csrf_cookie, set_session_cookie
from spendle.identity.api.facts import SignedInFacts, member_facts
from spendle.identity.application.sign_in import SignIn, SignInRequest


class SignInSubmission(BaseModel):
    """What the sign-in form submits: a login name and a password, and nothing else (`IDN-R34`)."""

    model_config = ConfigDict(extra="forbid")

    login_name: str
    password: str


def sign_in_router(*, sign_in: SignIn) -> APIRouter:
    """The router over the one route this slice signs in with."""
    router = APIRouter()

    @router.post("/api/sign-in", response_model=None)
    async def signing_in(request: Request, submission: SignInSubmission) -> Response:
        """`IDN-R34`: a session for the right password, and one refusal for everything else."""
        signed_in = await sign_in(
            SignInRequest(login_name=submission.login_name, password=submission.password),
            client_address=client_address(request),
        )
        response = JSONResponse(
            SignedInFacts(
                member=member_facts(signed_in.member), csrf_token=signed_in.csrf_token
            ).model_dump()
        )
        set_session_cookie(response, signed_in.session_token, secure=is_https(request))
        set_csrf_cookie(response, signed_in.csrf_token, secure=is_https(request))
        return response

    return router
