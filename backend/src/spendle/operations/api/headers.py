"""The security headers every browser response carries (`OPS-R39`).

A policy that allows only the application's own script and style and, for Plaid Link, three outside
sources and no more (`PLD-R05`): Link's script, Link's frame, and the one API host that `PLAID_ENV`
names. Also a sniffing refusal, a frame policy that forbids embedding, and a referrer policy. This
is a plain ASGI layer rather than a framework middleware, so it also covers the answers the
framework writes itself — a 404, a redirect and a 500 — and it overwrites any of these headers a
route set, because the promise is not a route's to make.
"""

from __future__ import annotations

from starlette.types import ASGIApp, Message, Receive, Scope, Send

#: `PLD-R05`: the one script Plaid asks every page to load from its own host, and its frame.
PLAID_LINK_SCRIPT = "https://cdn.plaid.com/link/v2/stable/link-initialize.js"
PLAID_LINK_FRAME = "https://cdn.plaid.com/"

#: The host `PLAID_ENV` names when it is not set, which is Plaid's production host (`PLD-R03`).
DEFAULT_PLAID_API_HOST = "https://production.plaid.com"


def content_security_policy(plaid_api_host: str) -> str:
    """`OPS-R39`, `PLD-R05`: the policy for an instance whose Plaid environment is `plaid_api_host`.

    The host is judged elsewhere (`sync.domain.plaid.base_address`), so this takes it as given: it
    is one of Plaid's two hosts, or the test-only loopback address the fake sits on. Nothing a
    member enters reaches here.
    """
    return (
        "default-src 'self'; "
        f"script-src 'self' {PLAID_LINK_SCRIPT}; "
        "style-src 'self'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        f"connect-src 'self' {plaid_api_host}; "
        f"frame-src {PLAID_LINK_FRAME}; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "form-action 'self'; "
        "frame-ancestors 'none'"
    )


def security_headers(plaid_api_host: str = DEFAULT_PLAID_API_HOST) -> dict[str, str]:
    """The four headers of `OPS-R39` for one Plaid environment.

    The same four are set on the frontend's own nginx server (`docker/nginx.conf`), because the
    browser also fetches the application shell from there; `test_headers.py` holds the two in step
    for each of Plaid's environments.
    """
    return {
        "Content-Security-Policy": content_security_policy(plaid_api_host),
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "same-origin",
    }


#: The headers of an instance on Plaid's production host, which is what an unset `PLAID_ENV` means.
CONTENT_SECURITY_POLICY = content_security_policy(DEFAULT_PLAID_API_HOST)
SECURITY_HEADERS: dict[str, str] = security_headers()


class SecurityHeaders:
    """ASGI middleware that replaces the security headers of every HTTP response."""

    def __init__(self, app: ASGIApp, *, headers: dict[str, str] | None = None) -> None:
        self._app = app
        self._headers = SECURITY_HEADERS if headers is None else headers

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                _replace_headers(message, self._headers)
            await send(message)

        await self._app(scope, receive, send_with_headers)


def _replace_headers(message: Message, headers: dict[str, str]) -> None:
    """Set every header of `headers`, dropping what the response already carried."""
    names = {name.lower().encode("latin-1") for name in headers}
    held = message.setdefault("headers", [])
    message["headers"] = [(name, value) for name, value in held if name not in names]
    for name, value in headers.items():
        message["headers"].append((name.lower().encode("latin-1"), value.encode("latin-1")))
