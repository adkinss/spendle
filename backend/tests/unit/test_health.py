"""Health and readiness, and what they must not say: `OPS-R09` to `OPS-R11` (slice 0.4).

The liveness check answers whenever the process runs, the readiness check also confirms PostgreSQL
is reachable, and neither body carries household data, a member count, an account name or a setting
value (`OPS-R10`). The database these tests use is the real test service, not a double.
"""

from __future__ import annotations

import io
import json
import logging
import os

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.operations.adapters.database import DatabaseProbe
from spendle.operations.adapters.environment import read_settings
from spendle.operations.adapters.logging import configure_logging
from spendle.operations.api.app import create_app
from tests.support.environment import environment_with

TEST_DATABASE_PASSWORD = "spendle_test"
ASYNC_DATABASE_URL = os.environ["TEST_DATABASE_URL"].replace(
    "postgresql://", "postgresql+asyncpg://", 1
)
# A real address that refuses the connection: one is closed, and nothing listens on it.
UNREACHABLE_DATABASE_URL = (
    f"postgresql+asyncpg://spendle:{TEST_DATABASE_PASSWORD}@127.0.0.1:1/spendle"
)


def app_on(database_url: str) -> ASGIApp:
    """The whole application, exactly as the entrypoint builds it, pointed at `database_url`."""
    settings = read_settings(environment_with(DATABASE_URL=database_url))
    return create_app(settings, probes=[DatabaseProbe(database_url)])


async def get(app: ASGIApp, path: str) -> httpx.Response:
    """One real HTTP request through the application's own ASGI stack."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://spendle.test") as client:
        return await client.get(path)


@pytest.mark.anyio
async def test_OPS_R09_the_liveness_check_answers_while_the_process_runs() -> None:
    """The liveness check does not touch the database, so it answers on its own."""
    response = await get(app_on(UNREACHABLE_DATABASE_URL), "/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.anyio
async def test_OPS_R09_readiness_confirms_the_database_is_reachable() -> None:
    """The readiness check runs a real query against the real database, which answers."""
    response = await get(app_on(ASYNC_DATABASE_URL), "/readyz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "ok"}}


@pytest.mark.parametrize("path", ["/healthz", "/readyz"])
@pytest.mark.anyio
async def test_OPS_R10_the_health_bodies_carry_nothing_but_a_verdict(path: str) -> None:
    """`OPS-R10`: no household data, no member count, no account name, no setting value."""
    settings = read_settings(environment_with(DATABASE_URL=ASYNC_DATABASE_URL))
    body = (await get(app_on(ASYNC_DATABASE_URL), path)).text
    parsed = json.loads(body)
    assert set(parsed) <= {"status", "checks"}
    assert set(parsed.get("checks", {})) <= {"database"}
    assert set(parsed.get("checks", {}).values()) <= {"ok", "failed"}
    assert parsed["status"] in {"ok", "unavailable"}
    for value in (settings.session_secret, settings.database_url, settings.app_base_url):
        assert value not in body


@pytest.mark.anyio
async def test_OPS_R11_readiness_names_the_database_when_it_cannot_be_reached() -> None:
    """`OPS-R11`: the readiness check fails, says which part failed, and liveness still answers."""
    app = app_on(UNREACHABLE_DATABASE_URL)
    response = await get(app, "/readyz")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "checks": {"database": "failed"}}
    assert (await get(app, "/healthz")).status_code == 200


@pytest.mark.anyio
async def test_OPS_R11_a_failed_readiness_is_logged_as_one_structured_line() -> None:
    """The failure is written to the log with the part that failed, in the usual structured form."""
    stream = io.StringIO()
    configure_logging(level="info", stream=stream, secrets=[TEST_DATABASE_PASSWORD])
    response = await get(app_on(UNREACHABLE_DATABASE_URL), "/readyz")
    assert response.status_code == 503
    lines = [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]
    assert lines, "the failed readiness check was not logged"
    named = [line for line in lines if line.get("fields", {}).get("probe") == "database"]
    assert named, f"no line names the failing part: {stream.getvalue()!r}"
    assert all(line["level"] == "WARNING" for line in named)
    assert "error" in named[0]
    assert TEST_DATABASE_PASSWORD not in "".join(str(line.get("error")) for line in named)
    assert logging.getLogger().level == logging.INFO
