"""Turning a request into the identity behind it: `IDN-R41` and `IDN-R48`, in one place.

Every route that needs to know who is asking goes through `asking_for`. The cookie's name, the
header's name and what "this request changes data" means are decided here rather than in each route,
so no route can enforce `IDN-R41` a little differently from its neighbour, and a route that reads
cannot accidentally require a token.

`writes=True` is for every request that changes data, which is what `IDN-R41` is about; a read
passes nothing and needs no token.
"""

from __future__ import annotations

from fastapi import Request

from spendle.identity.api.cookies import SESSION_COOKIE
from spendle.identity.api.csrf import CSRF_HEADER
from spendle.identity.application.who_is_asking import Asking, WhoIsAsking


async def asking_for(request: Request, *, who: WhoIsAsking, writes: bool = False) -> Asking:
    """`IDN-R48`: the identity behind this request, or the refusal that there is none.

    The session token comes from the `HttpOnly` cookie (`IDN-R39`), which a page on another origin
    cannot read, and the per-session token of `IDN-R41` from the header the same page must set.
    """
    return await who(
        session_token=request.cookies.get(SESSION_COOKIE),
        csrf_token=request.headers.get(CSRF_HEADER),
        writes=writes,
    )
