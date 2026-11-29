"""The API process: what it refuses, and what it serves (`OPS-R02`, `OPS-R09`; slice 0.4).

The refusal of a bad setting is the first thing an operator meets (`OPS-S02`), and the routes the
process builds are the ones the container's healthcheck asks for. Both are checked here against the
real application, with the settings read from a real environment mapping.
"""

from __future__ import annotations

import os

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.entrypoints import api
from spendle.operations.adapters.environment import read_settings
from tests.support.environment import environment_with

ASYNC_DATABASE_URL = os.environ["TEST_DATABASE_URL"].replace(
    "postgresql://", "postgresql+asyncpg://", 1
)
UNREACHABLE_DATABASE_URL = "postgresql+asyncpg://spendle:spendle_test@127.0.0.1:1/spendle"


async def get(app: ASGIApp, path: str) -> httpx.Response:
    """One real HTTP request through the application's own ASGI stack."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://spendle.test") as client:
        return await client.get(path)


def test_OPS_R02_the_process_refuses_to_start_and_names_the_setting(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`OPS-S02`: a start that cannot go on stops, names the setting, and exits non-zero."""
    for name, value in environment_with(ENCRYPTION_KEY=None).items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("ENCRYPTION_KEY", raising=False)

    assert api.main() == api.REFUSED_TO_START
    refusal = capsys.readouterr().err
    assert "ENCRYPTION_KEY" in refusal
    assert "refuses to start" in refusal


@pytest.mark.anyio
async def test_OPS_R09_the_process_serves_the_health_routes_from_its_settings() -> None:
    """The routes the container's healthcheck asks for answer on what this process builds."""
    settings = read_settings(environment_with(DATABASE_URL=ASYNC_DATABASE_URL))
    app = api.build(settings)

    assert (await get(app, "/healthz")).json() == {"status": "ok"}
    assert (await get(app, "/readyz")).json() == {"status": "ok", "checks": {"database": "ok"}}


@pytest.mark.anyio
async def test_OPS_R11_the_process_reports_a_database_it_cannot_reach() -> None:
    """A database that is not there is a failing check, not a process that refuses to start."""
    settings = read_settings(environment_with(DATABASE_URL=UNREACHABLE_DATABASE_URL))
    response = await get(api.build(settings), "/readyz")
    assert response.status_code == 503
    assert response.json()["checks"] == {"database": "failed"}
