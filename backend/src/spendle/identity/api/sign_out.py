"""Signing out: `IDN-R36`, `IDN-R40`, `IDN-R41`.

One route, and it answers the same way twice: `204`, which says the session is not there any more
whether this call is what ended it or an earlier one did. That is what "safe to repeat" means in
`IDN-R36`, and it is why the browser's cookie is cleared on the way out rather than left behind.

A session that ran out of time is refused instead (`IDN-R40`), and a request without the session's
own token is refused before anything is deleted (`IDN-R41`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import Response

from spendle.identity.api.cookies import SESSION_COOKIE, clear_csrf_cookie, clear_session_cookie
from spendle.identity.api.csrf import CSRF_HEADER
from spendle.identity.application.sign_out import SignOut

ENDED = 204


def sign_out_router(*, sign_out: SignOut) -> APIRouter:
    """The router over the one route that ends a session."""
    router = APIRouter()

    @router.post("/api/sign-out", response_model=None, status_code=ENDED)
    async def signing_out(request: Request) -> Response:
        """`IDN-R36`: end this session, once or twice, and be safe both times."""
        await sign_out(
            session_token=request.cookies.get(SESSION_COOKIE),
            csrf_token=request.headers.get(CSRF_HEADER),
        )
        response = Response(status_code=ENDED)
        clear_session_cookie(response)
        clear_csrf_cookie(response)
        return response

    return router
