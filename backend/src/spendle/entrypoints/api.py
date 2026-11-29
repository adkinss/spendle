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
from starlette.types import Lifespan

from spendle.operations.adapters.database import DatabaseProbe
from spendle.operations.adapters.environment import Settings, read_settings
from spendle.operations.adapters.logging import configure_logging
from spendle.operations.api.app import create_app
from spendle.operations.api.headers import SecurityHeaders
from spendle.shared.domain.errors import InvalidSetting

# The API listens here inside the instance. Only the web service publishes a port, and only on the
# loopback address (`OPS-R04`), so this port is never exposed.
API_PORT = 8000
REFUSED_TO_START = 2


def build(settings: Settings) -> SecurityHeaders:
    """Configure the log and build the application from `settings`, without serving it.

    The engine is disposed when the server stops, so the process leaves nothing behind.
    """
    configure_logging(level=settings.log_level, secrets=settings.secrets())
    probe = DatabaseProbe(settings.database_url)
    return create_app(settings, probes=[probe], lifespan=_dispose_when_stopped(probe))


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


def _dispose_when_stopped(probe: DatabaseProbe) -> Lifespan[FastAPI]:
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        await probe.dispose()

    return lifespan


if __name__ == "__main__":
    raise SystemExit(main())
