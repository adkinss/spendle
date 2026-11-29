"""The browser security headers: `OPS-R39` (`PLAN.md` slice 0.4).

Every browser response carries them, an answer nobody wrote (a 404) and one that failed (a 500)
included, so they are applied outside the framework's own error handling and cannot be weakened by
a route.
"""

from __future__ import annotations

import os
import re

import httpx
import pytest
from fastapi import FastAPI, Response
from starlette.types import ASGIApp

from spendle.operations.adapters.database import DatabaseProbe
from spendle.operations.adapters.environment import Settings, read_settings
from spendle.operations.api.app import build_api_app, create_app
from spendle.operations.api.headers import SECURITY_HEADERS, SecurityHeaders
from tests.support.environment import REPO_ROOT, environment_with

ASYNC_DATABASE_URL = os.environ["TEST_DATABASE_URL"].replace(
    "postgresql://", "postgresql+asyncpg://", 1
)

ALLOWED_REFERRER_POLICIES = {
    "no-referrer",
    "same-origin",
    "strict-origin",
    "strict-origin-when-cross-origin",
}


def settings_for_the_test_database() -> Settings:
    return read_settings(environment_with(DATABASE_URL=ASYNC_DATABASE_URL))


def probe() -> DatabaseProbe:
    return DatabaseProbe(ASYNC_DATABASE_URL)


def directives(policy: str) -> dict[str, list[str]]:
    """A Content Security Policy read as its directives and their sources."""
    read: dict[str, list[str]] = {}
    for part in policy.split(";"):
        entry = part.strip()
        if not entry:
            continue
        name, _, sources = entry.partition(" ")
        read[name] = sources.split()
    return read


async def get(app: ASGIApp, path: str, *, raise_app_exceptions: bool = True) -> httpx.Response:
    """One real HTTP request through the application's own ASGI stack."""
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=raise_app_exceptions)
    async with httpx.AsyncClient(transport=transport, base_url="http://spendle.test") as client:
        return await client.get(path)


@pytest.mark.anyio
async def test_OPS_R39_the_policy_allows_only_the_applications_own_script_and_style() -> None:
    """No inline script, no inline style, no outside origin: only the application's own files."""
    response = await get(create_app(settings_for_the_test_database(), probes=[probe()]), "/healthz")
    policy = directives(response.headers["content-security-policy"])
    assert policy["default-src"] == ["'self'"]
    assert policy["script-src"] == ["'self'"]
    assert policy["style-src"] == ["'self'"]
    text = response.headers["content-security-policy"]
    for forbidden in ("'unsafe-inline'", "'unsafe-eval'", "'unsafe-hashes'", "*"):
        assert forbidden not in text, f"the policy allows {forbidden}"


@pytest.mark.anyio
async def test_OPS_R39_nosniff_the_frame_policy_and_a_referrer_policy() -> None:
    """The other three headers of `OPS-R39`, each read from a real response."""
    response = await get(create_app(settings_for_the_test_database(), probes=[probe()]), "/healthz")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert directives(response.headers["content-security-policy"])["frame-ancestors"] == ["'none'"]
    assert response.headers["referrer-policy"] in ALLOWED_REFERRER_POLICIES


@pytest.mark.anyio
async def test_OPS_R39_an_answer_nobody_wrote_carries_them_too() -> None:
    """A 404 is still a browser response, so it carries every one of them."""
    response = await get(create_app(settings_for_the_test_database(), probes=[probe()]), "/nowhere")
    assert response.status_code == 404
    carried = {name.lower() for name in response.headers}
    for name in SECURITY_HEADERS:
        assert name.lower() in carried, f"{name} is missing from a 404"


@pytest.mark.anyio
async def test_OPS_R39_a_failed_response_carries_them_too() -> None:
    """A 500 is a browser response as well: the headers are applied outside the error handling."""
    inner = build_api_app(settings_for_the_test_database(), probes=[probe()])

    @inner.get("/boom")
    async def boom() -> None:
        raise RuntimeError("the route failed")

    response = await get(SecurityHeaders(inner), "/boom", raise_app_exceptions=False)
    assert response.status_code == 500
    carried = {name.lower() for name in response.headers}
    for name in SECURITY_HEADERS:
        assert name.lower() in carried, f"{name} is missing from a 500"


@pytest.mark.anyio
async def test_OPS_R39_a_route_cannot_weaken_the_policy() -> None:
    """A route's own weaker policy is overridden, because the promise is not the route's to make."""
    inner: FastAPI = build_api_app(settings_for_the_test_database(), probes=[probe()])

    @inner.get("/loose")
    async def loose(response: Response) -> dict[str, str]:
        response.headers["Content-Security-Policy"] = "default-src *"
        return {"status": "ok"}

    policy = SECURITY_HEADERS["Content-Security-Policy"]
    response = await get(SecurityHeaders(inner), "/loose")
    assert response.headers["content-security-policy"] == policy
    assert "default-src *" not in response.headers["content-security-policy"]


def test_OPS_R39_the_web_server_carries_the_same_headers() -> None:
    """The shell the browser loads comes from nginx, so its four headers must be the same ones."""
    configured = dict(
        re.findall(r'add_header\s+(\S+)\s+"([^"]*)"', (REPO_ROOT / "docker/nginx.conf").read_text())
    )
    assert configured == SECURITY_HEADERS
