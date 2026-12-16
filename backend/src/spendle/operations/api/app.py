"""The application factory, and the layer the security headers are applied in (`OPS-R39`)."""

from __future__ import annotations

from collections.abc import Sequence

from fastapi import APIRouter, FastAPI
from starlette.middleware import Middleware
from starlette.types import Lifespan

from spendle.operations.adapters.environment import Settings
from spendle.operations.api.errors import install_error_handlers
from spendle.operations.api.headers import DEFAULT_PLAID_API_HOST, SecurityHeaders, security_headers
from spendle.operations.api.health import health_router
from spendle.operations.application.ports import ReadinessProbe


def build_api_app(
    settings: Settings,
    *,
    probes: Sequence[ReadinessProbe],
    routers: Sequence[APIRouter] = (),
    middleware: Sequence[Middleware] = (),
    lifespan: Lifespan[FastAPI] | None = None,
) -> FastAPI:
    """The FastAPI application: its settings, its routes, its refusal translation, and no headers.

    Interactive documentation is off. No requirement asks for it, it would be an unauthenticated
    surface on a self-hosted instance, and its pages need inline script, which `OPS-R39` forbids.

    The areas' routers and their middleware are handed in rather than imported, because this module
    belongs to the operations area and a bounded context does not reach into another's api layer
    (`PLAN.md` section 3). Assembling them is the entrypoint's job.
    """
    app = FastAPI(
        title="Spendle",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        middleware=list(middleware),
        lifespan=lifespan,
    )
    # Later slices read the settings from here: the base URL of invite links (`IDN-R19`), the
    # household time zone, and the mode that decides whether the session cookie is `Secure`.
    app.state.settings = settings
    install_error_handlers(app)
    app.include_router(health_router(probes))
    for router in routers:
        app.include_router(router)
    return app


def create_app(
    settings: Settings,
    *,
    probes: Sequence[ReadinessProbe],
    routers: Sequence[APIRouter] = (),
    middleware: Sequence[Middleware] = (),
    lifespan: Lifespan[FastAPI] | None = None,
    plaid_api_host: str = DEFAULT_PLAID_API_HOST,
) -> SecurityHeaders:
    """The ASGI application the server runs: `build_api_app` inside the security headers.

    The headers are the outer layer rather than a middleware inside the framework, because a failure
    the framework answers for itself — a 500 from a route that raised — is still a browser response
    and must carry them (`OPS-R39`). They also cover the gate's own refusal, which never reaches a
    route at all. `plaid_api_host` is the one Plaid host the policy names (`PLD-R05`).
    """
    return SecurityHeaders(
        build_api_app(
            settings, probes=probes, routers=routers, middleware=middleware, lifespan=lifespan
        ),
        headers=security_headers(plaid_api_host),
    )
