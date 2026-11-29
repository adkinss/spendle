"""The security headers every browser response carries (`OPS-R39`).

A policy that allows only the application's own script and style, a sniffing refusal, a frame policy
that forbids embedding, and a referrer policy. This is a plain ASGI layer rather than a framework
middleware, so it also covers the answers the framework writes itself — a 404, a redirect and a 500
— and it overwrites any of these headers a route set, because the promise is not a route's to make.
"""

from __future__ import annotations

from starlette.types import ASGIApp, Message, Receive, Scope, Send

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)

# The same headers are set on the frontend's own nginx server (`docker/nginx.conf`), because the
# browser also fetches the application shell from there; `test_headers.py` holds the two in step.
SECURITY_HEADERS: dict[str, str] = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
}


class SecurityHeaders:
    """ASGI middleware that replaces the security headers of every HTTP response."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                _replace_headers(message)
            await send(message)

        await self._app(scope, receive, send_with_headers)


def _replace_headers(message: Message) -> None:
    """Set every header of `SECURITY_HEADERS`, dropping what the response already carried."""
    names = {name.lower().encode("latin-1") for name in SECURITY_HEADERS}
    headers = message.setdefault("headers", [])
    message["headers"] = [(name, value) for name, value in headers if name not in names]
    for name, value in SECURITY_HEADERS.items():
        message["headers"].append((name.lower().encode("latin-1"), value.encode("latin-1")))
