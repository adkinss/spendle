"""Where a request came from: the client address of `IDN-R35` and `IDN-R37`.

The address is read from the request's own `scope["client"]`, which the ASGI server fills from the
socket. Behind the reverse proxy of `docker/nginx.conf` it is filled from `X-Forwarded-For`, which
uvicorn is trusted to read for the same reason it is trusted to read `X-Forwarded-Proto`
(`identity/api/cookies.py`): the proxy is part of this deployment, and it sets both headers itself.

A request with no client at all is not something a socket produces, so the fallback is a name rather
than a refusal: an address that cannot be read must not be a way to skip the lockout of `IDN-R35`.
"""

from __future__ import annotations

from fastapi import Request

#: What an address is recorded as when the server reports none.
NO_CLIENT = "unknown"


def client_address(request: Request) -> str:
    """The address this request came from, as `IDN-R35` counts and `IDN-R37` records it."""
    client = request.client
    return NO_CLIENT if client is None else client.host
