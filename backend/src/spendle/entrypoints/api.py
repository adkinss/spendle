"""`python -m spendle.entrypoints.api`: the API process (`OPS-R01`, `OPS-R09`).

It reads the settings, refuses to start on a setting it cannot use, points the log at the
container's own output, and serves the application until it is stopped.
"""

from __future__ import annotations

import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from starlette.middleware import Middleware
from starlette.types import Lifespan

from spendle.identity.adapters.database import SqlDatabase, create_database
from spendle.identity.adapters.passwords import Argon2idHasher
from spendle.identity.api.gate import SetupGate
from spendle.identity.api.setup import setup_router
from spendle.identity.api.sign_in import sign_in_router
from spendle.identity.api.sign_out import sign_out_router
from spendle.identity.application.instance import InstanceState
from spendle.identity.application.setup import SetUpHousehold
from spendle.identity.application.sign_in import SignIn
from spendle.identity.application.sign_out import SignOut
from spendle.operations.adapters.database import DatabaseProbe
from spendle.operations.adapters.environment import Settings, read_settings
from spendle.operations.adapters.logging import configure_logging
from spendle.operations.api.app import create_app
from spendle.operations.api.headers import SecurityHeaders
from spendle.shared.domain.clock import Clock, SystemClock
from spendle.shared.domain.errors import InvalidSetting

# The API listens here inside the instance. Only the web service publishes a port, and only on the
# loopback address (`OPS-R04`), so this port is never exposed.
API_PORT = 8000
REFUSED_TO_START = 2


def build(settings: Settings, *, clock: Clock | None = None) -> SecurityHeaders:
    """Configure the log and build the application from `settings`, without serving it.

    This is the composition root of `PLAN.md` section 3: the only place that knows an area's
    adapters,
    its use cases and its routes at once. Everything the application runs on is made here — the
    engines, the hasher, the clock — and both engines are disposed when the server stops, so the
    process leaves nothing behind.

    The clock is a parameter because it is the seam that pins "now" (`FCT-R03`): a test hands in a
    fixed one, and the process hands in nothing and gets the system clock.
    """
    configure_logging(level=settings.log_level, secrets=settings.secrets())
    probe = DatabaseProbe(settings.database_url)
    database = create_database(settings.database_url)
    clock = clock or SystemClock()
    secret = settings.session_secret.encode("utf-8")
    hasher = Argon2idHasher()
    state = InstanceState(database)
    return create_app(
        settings,
        probes=[probe],
        routers=[
            setup_router(
                state=state,
                set_up=SetUpHousehold(database=database, hasher=hasher, clock=clock, secret=secret),
                default_time_zone=settings.default_time_zone,
            ),
            sign_in_router(
                sign_in=SignIn(database=database, hasher=hasher, clock=clock, secret=secret)
            ),
            sign_out_router(sign_out=SignOut(database=database, clock=clock, secret=secret)),
        ],
        middleware=[Middleware(SetupGate, state=state)],
        lifespan=_dispose_when_stopped(probe, database),
    )


def main() -> int:
    """Serve the application, or refuse to start with the setting that is wrong (`OPS-R02`)."""
    try:
        settings = read_settings(os.environ)
    except InvalidSetting as refusal:
        # The log is not configured yet, and a refusal must be readable: straight to stderr.
        print(f"spendle refuses to start: {refusal}", file=sys.stderr)
        return REFUSED_TO_START

    uvicorn.run(build(settings), host=settings.api_bind, port=API_PORT, log_config=None)
    return 0


def _dispose_when_stopped(probe: DatabaseProbe, database: SqlDatabase) -> Lifespan[FastAPI]:
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        await probe.dispose()
        await database.dispose()

    return lifespan


if __name__ == "__main__":
    raise SystemExit(main())
