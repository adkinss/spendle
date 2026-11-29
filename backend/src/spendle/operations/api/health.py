"""The liveness and readiness routes (`OPS-R09` to `OPS-R11`).

They live outside `/api` so a load balancer reaches them without a session, and their bodies carry a
verdict and nothing else (`OPS-R10`).
"""

from __future__ import annotations

from collections.abc import Sequence

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from spendle.operations.application.health import check_readiness
from spendle.operations.application.ports import ReadinessProbe

OK = 200
UNAVAILABLE = 503


def health_router(probes: Sequence[ReadinessProbe]) -> APIRouter:
    """Build the router over the parts readiness must confirm."""
    router = APIRouter()

    @router.get("/healthz", response_model=None)
    async def liveness() -> JSONResponse:
        """`OPS-R09`: the process is running. It checks nothing, so it answers whenever it is up."""
        return JSONResponse({"status": "ok"}, status_code=OK)

    @router.get("/readyz", response_model=None)
    async def readiness() -> JSONResponse:
        """`OPS-R09` to `OPS-R11`: every part answers, or the failing part is named with a 503."""
        result = await check_readiness(probes)
        return JSONResponse(result.as_body(), status_code=OK if result.ready else UNAVAILABLE)

    return router
