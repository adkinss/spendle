"""The application factory, and the layer the security headers are applied in (`OPS-R39`)."""

from __future__ import annotations

from collections.abc import Sequence

from fastapi import FastAPI
from starlette.types import Lifespan

from spendle.operations.adapters.environment import Settings
from spendle.operations.api.headers import SecurityHeaders
from spendle.operations.api.health import health_router
from spendle.operations.application.ports import ReadinessProbe


def build_api_app(
    settings: Settings,
    *,
    probes: Sequence[ReadinessProbe],
    lifespan: Lifespan[FastAPI] | None = None,
) -> FastAPI:
    """The FastAPI application: its settings, its routes, and no outer header layer.

    Interactive documentation is off. No requirement asks for it, it would be an unauthenticated
    surface on a self-hosted instance, and its pages need inline script, which `OPS-R39` forbids.
    """
    app = FastAPI(
        title="Spendle",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    # Later slices read the settings from here: the base URL of invite links (`IDN-R19`), the
    # household time zone, and the mode that decides whether the session cookie is `Secure`.
    app.state.settings = settings
    app.include_router(health_router(probes))
    return app


def create_app(
    settings: Settings,
    *,
    probes: Sequence[ReadinessProbe],
    lifespan: Lifespan[FastAPI] | None = None,
) -> SecurityHeaders:
    """The ASGI application the server runs: `build_api_app` inside the security headers.

    The headers are the outer layer rather than a middleware inside the framework, because a failure
    the framework answers for itself — a 500 from a route that raised — is still a browser response
    and must carry them (`OPS-R39`).
    """
    return SecurityHeaders(build_api_app(settings, probes=probes, lifespan=lifespan))
