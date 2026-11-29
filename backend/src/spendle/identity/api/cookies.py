"""How a token travels: the two cookies of the identity area (`IDN-R39`, `IDN-R41`).

The session cookie is `HttpOnly` and `SameSite=Lax`, and `Secure` whenever the request arrived over
HTTPS — which is what the requirement says, and what a browser behind an HTTPS reverse proxy
reports.
The setup cookie carries the same kind of secret for the one write that happens before any session
exists: the setup page hands it out, and the submission must bring it back.
"""

from __future__ import annotations

from typing import Literal

from fastapi import Request, Response

SESSION_COOKIE = "spendle_session"
SETUP_COOKIE = "spendle_setup"
#: The session's own token, handed out where a script can read it (`IDN-R41`).
#:
#: The token a write carries cannot live in the session cookie, because that one is `HttpOnly` and
#: JavaScript never sees it (`IDN-R39`) — and a tab that has been reloaded, or a second tab on the
#: same session, holds nothing but cookies. So the token is handed out a second time in a cookie a
#: script may read, and the script repeats it in the header. This is the classic double submit, and
#: it is safe for the reason the header check is: a page on another origin can neither read our
#: cookies nor put the value in a header.
CSRF_COOKIE = "spendle_csrf"
COOKIE_PATH = "/"
SAME_SITE: Literal["lax", "strict", "none"] = "lax"


def is_https(request: Request) -> bool:
    """Whether this request reached the application over HTTPS (`IDN-R39`).

    Behind the reverse proxy the scheme comes from `X-Forwarded-Proto`, which uvicorn is trusted to
    read (`docker/nginx.conf` sets it), so a proxied request knows it was secure even though the
    application's own socket is plain.
    """
    return request.url.scheme == "https"


def set_session_cookie(response: Response, token: str, *, secure: bool) -> None:
    """Hand the browser its session token: `HttpOnly`, `SameSite=Lax`, and `Secure` over HTTPS."""
    response.set_cookie(
        SESSION_COOKIE,
        token,
        path=COOKIE_PATH,
        httponly=True,
        samesite=SAME_SITE,
        secure=secure,
    )


def set_setup_cookie(response: Response, token: str, *, secure: bool) -> None:
    """Hand the browser the token its setup submission must carry back (`IDN-R41`)."""
    response.set_cookie(
        SETUP_COOKIE,
        token,
        path=COOKIE_PATH,
        httponly=True,
        samesite=SAME_SITE,
        secure=secure,
    )


def clear_setup_cookie(response: Response) -> None:
    """Forget the setup token once setup has happened; it opens nothing any more."""
    response.delete_cookie(SETUP_COOKIE, path=COOKIE_PATH)


def clear_session_cookie(response: Response) -> None:
    """Forget the session token when the session ends (`IDN-R36`).

    The cookie is cleared even though the row is already gone: a token the browser still sent with
    every request would be for a session that cannot be used, and the client can only read its own
    state from what it holds.
    """
    response.delete_cookie(SESSION_COOKIE, path=COOKIE_PATH)


def set_csrf_cookie(response: Response, token: str, *, secure: bool) -> None:
    """Hand the browser the session's own token, where a script can read it (`IDN-R41`).

    Deliberately not `HttpOnly`, and carrying the same flags otherwise: `SameSite=Lax`, `Secure`
    over HTTPS, and the site's own path. It holds a secret only for the length of a session, and the
    secret is the same one the session's row keeps a hash of.
    """
    response.set_cookie(
        CSRF_COOKIE,
        token,
        path=COOKIE_PATH,
        httponly=False,
        samesite=SAME_SITE,
        secure=secure,
    )


def clear_csrf_cookie(response: Response) -> None:
    """Forget the session's token when the session ends, so no stale token is left behind."""
    response.delete_cookie(CSRF_COOKIE, path=COOKIE_PATH)
