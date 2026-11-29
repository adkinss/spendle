"""`IDN-R01`: while no household exists, nothing but setup answers.

The gate sits in front of every route of the application, because the rule is about the application
rather than about a route: there is no list of routes to keep in step, and a page that arrives in a
later slice is refused from the day it is added. The health routes are the one exception, and
they are
not application routes: they are what the container's own healthcheck asks, so refusing them would
leave an instance that cannot be reached to be set up.
"""

from __future__ import annotations

from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from spendle.identity.application.instance import InstanceState
from spendle.identity.domain.errors import SetupRequired

SETUP_PATH = "/api/setup"
#: The routes that are the container's, not the application's (`OPS-R09`).
OPEN_PATHS = frozenset({"/healthz", "/readyz"})
SETUP_REQUIRED_STATUS = 409


def answers_before_setup(path: str) -> bool:
    """Whether this path may answer while no household exists (`IDN-R01`)."""
    return path in OPEN_PATHS or path == SETUP_PATH or path.startswith(f"{SETUP_PATH}/")


class SetupGate:
    """Refuse every application route until a household exists, then stand out of the way."""

    def __init__(self, app: ASGIApp, *, state: InstanceState) -> None:
        self._app = app
        self._state = state

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or answers_before_setup(str(scope["path"])):
            await self._app(scope, receive, send)
            return
        if await self._state.is_set_up():
            await self._app(scope, receive, send)
            return
        refusal = SetupRequired()
        await JSONResponse(refusal.as_body(), status_code=SETUP_REQUIRED_STATUS)(
            scope, receive, send
        )
