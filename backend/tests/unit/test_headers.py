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
from spendle.operations.api.headers import SECURITY_HEADERS, SecurityHeaders, security_headers
from spendle.sync.domain.plaid import PRODUCTION_BASE, SANDBOX_BASE
from tests.support import nginx
from tests.support.environment import environment_with

ASYNC_DATABASE_URL = os.environ["TEST_DATABASE_URL"].replace(
    "postgresql://", "postgresql+asyncpg://", 1
)

#: `PLD-R05`: the three outside sources `OPS-R39` allows, and the only ones. The first two are Plaid
#: Link's script and its frame; the third, the API host, is the environment's own.
PLAID_SCRIPT = "https://cdn.plaid.com/link/v2/stable/link-initialize.js"
PLAID_FRAME = "https://cdn.plaid.com/"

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
    # `PLD-R05`, restated `OPS-R39`: the one outside script is Plaid Link's, and no other.
    assert policy["script-src"] == ["'self'", PLAID_SCRIPT]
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
    """The shell the browser loads comes from nginx, so its four headers must be the same ones.

    Rendered for each of Plaid's two environments and for none, which is production: the host the
    policy names is `PLAID_ENV`'s, so each rendering is held to the API's policy for that host.
    """
    for plaid_env, host in (
        (None, PRODUCTION_BASE),
        ("", PRODUCTION_BASE),
        ("production", PRODUCTION_BASE),
        ("sandbox", SANDBOX_BASE),
    ):
        assert nginx.rendered_headers(plaid_env) == security_headers(host), plaid_env
    assert security_headers(PRODUCTION_BASE) == SECURITY_HEADERS


def test_PLD_S06_the_policy_allows_plaid_link_and_the_one_host_of_the_environment() -> None:
    """`PLD-S06`, `PLD-R05`, `OPS-R39`: three outside sources, and no other."""
    for host in (PRODUCTION_BASE, SANDBOX_BASE):
        text = security_headers(host)["Content-Security-Policy"]
        policy = directives(text)
        assert policy["default-src"] == ["'self'"]
        assert policy["script-src"] == ["'self'", PLAID_SCRIPT]
        assert policy["frame-src"] == [PLAID_FRAME]
        assert policy["connect-src"] == ["'self'", host]
        assert policy["style-src"] == ["'self'"]
        assert policy["object-src"] == ["'none'"]
        outside = {source for sources in policy.values() for source in sources if "://" in source}
        assert outside == {PLAID_SCRIPT, PLAID_FRAME, host}, "a source the rule does not name"
        for forbidden in ("'unsafe-inline'", "'unsafe-eval'", "*"):
            assert forbidden not in text
    other = security_headers(SANDBOX_BASE)["Content-Security-Policy"]
    assert PRODUCTION_BASE not in other, "the sandbox policy also names production"


def test_PLD_S06_the_web_servers_script_refuses_an_environment_plaid_does_not_have() -> None:
    """`PLD-R03`: a value that is neither environment stops the web container, naming it."""
    refused = nginx.host_for("development")
    assert refused.returncode != 0
    assert "PLAID_ENV" in refused.stderr
    assert nginx.host_for(None).stdout == PRODUCTION_BASE
    assert nginx.host_for("sandbox").stdout == SANDBOX_BASE


def test_PLD_S06_the_template_has_one_variable_and_it_is_the_hosts() -> None:
    """`PLD-R05`: nginx's own `$uri` and `$host` are left alone, and only the host is filled in."""
    found = re.findall(r"\$\{(\w+)\}", nginx.TEMPLATE.read_text())
    assert found == ["PLAID_API_HOST"]


def test_PLD_S06_the_web_servers_script_is_one_the_image_will_run() -> None:
    """`PLD-R05`: nginx's entrypoint ignores a script that is not executable, so the policy would
    keep a variable nobody filled in. The Dockerfile copies it with the mode and the file holds it.
    """
    assert os.access(nginx.HOST_SCRIPT, os.X_OK), "05-plaid-host.envsh is not executable"
    dockerfile = (nginx.HOST_SCRIPT.parent / "frontend.Dockerfile").read_text()
    assert "/docker-entrypoint.d/05-plaid-host.envsh" in dockerfile
    assert "/etc/nginx/templates/default.conf.template" in dockerfile
    assert "NGINX_ENVSUBST_FILTER=^PLAID_API_HOST$" in dockerfile
