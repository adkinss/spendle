"""The browser security headers: `OPS-S31` — `OPS-R39`, read from the real application.

`OPS-R39` names four headers that every browser response carries, and slice 0.4 built them as the
application's outermost ASGI layer, outside the framework's own error handling. What phase 9 owes is
the scenario lived: the four read from responses of the whole application the entrypoint builds —
the setup page, a refusal the gate wrote, an address nobody wrote and a route answering in earnest —
rather than from an application assembled for the test.
"""

from __future__ import annotations

import asyncio

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.operations.api.headers import SECURITY_HEADERS
from tests.support import api, identity
from tests.support.database import TestDatabase

#: The referrer policies `OPS-R39` is satisfied by: each forbids a cross-origin location rather than
#: leaking one. Which of them is chosen is the application's, and the choice is the same one the
#: frontend's own `nginx` sends (`docker/nginx.conf`).
ALLOWED_REFERRER_POLICIES = {
    "no-referrer",
    "same-origin",
    "strict-origin",
    "strict-origin-when-cross-origin",
}
#: What the policy must not allow: a page's own inline script or style, a string evaluated as one,
#: any origin at all, and any scheme that is not the application's own files.
FORBIDDEN_SOURCES = ("'unsafe-inline'", "'unsafe-eval'", "'unsafe-hashes'", "*", "http:")
#: `PLD-R05`, restated `OPS-R39`: the three outside sources, and the only ones. The host is the one
#: `PLAID_ENV` names, which is production for the application built here.
PLAID_SCRIPT = "https://cdn.plaid.com/link/v2/stable/link-initialize.js"
PLAID_FRAME = "https://cdn.plaid.com/"
PLAID_HOSTS = {"production": "https://production.plaid.com", "sandbox": "https://sandbox.plaid.com"}


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def app(database: TestDatabase) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database)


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


def the_four(response: httpx.Response, *, where: str, plaid_env: str = "production") -> None:
    """`OPS-R39`: the four headers of one browser response, as a policy rather than as a string."""
    policy = directives(response.headers["content-security-policy"])

    # Only the application's own script and style: nothing of the page's own, nothing from another
    # origin, and no plugin content at all.
    assert policy["default-src"] == ["'self'"], where
    assert policy["script-src"] == ["'self'", PLAID_SCRIPT], where
    assert policy["style-src"] == ["'self'"], where
    assert policy["object-src"] == ["'none'"], where
    outside = {s for sources in policy.values() for s in sources if "://" in s}
    assert outside == {PLAID_SCRIPT, PLAID_FRAME, PLAID_HOSTS[plaid_env]}, where
    for forbidden in FORBIDDEN_SOURCES:
        assert forbidden not in response.headers["content-security-policy"], f"{where}: {forbidden}"

    # A sniffing refusal, a frame policy that forbids embedding, and a referrer policy.
    assert response.headers["x-content-type-options"] == "nosniff", where
    assert response.headers["x-frame-options"] == "DENY", where
    assert policy["frame-ancestors"] == ["'none'"], where
    assert response.headers["referrer-policy"] in ALLOWED_REFERRER_POLICIES, where

    # All four of `OPS-R39` are there, named by the constant the layer applies, so a response that
    # happened to carry three of them cannot pass by being checked for the three.
    carried = {name.lower() for name in response.headers}
    for name in SECURITY_HEADERS:
        assert name.lower() in carried, f"{where}: {name} is missing"


@pytest.mark.anyio
async def test_OPS_S31_every_browser_response_carries_the_four_headers(app: ASGIApp) -> None:
    """`OPS-S31`, `OPS-R39`: four responses of the real application, and every one of them."""
    async with api.client(app) as browser:
        # The first browser response an instance ever answers, before any household exists.
        the_four(await api.open_setup(browser), where="the setup page")

        # A read the setup gate refuses, which is answered before any route was reached: while no
        # household exists every application route is refused (`IDN-R01`), so this refusal is the
        # gate's own answer rather than a route's.
        refused = await browser.get(api.HOUSEHOLD_PATH)
        assert refused.status_code == 409
        the_four(refused, where="a refusal the gate wrote")

        # An address nobody wrote at all, with the gate still shut: the gate answers for that path
        # too, and the headers do not depend on which layer wrote the answer.
        gated = await browser.get("/nothing-here")
        assert gated.status_code == 409, "the gate lets an unknown path through before setup"
        the_four(gated, where="an answer nobody wrote, with the gate shut")

        # And a route of the application answering in earnest, once there is a household.
        assert (await api.set_up(browser)).status_code == 201
        listed = await api.read_members(browser)
        assert listed.status_code == 200
        the_four(listed, where="a route of the application")

        nobody = await browser.get("/nothing-here")
        assert nobody.status_code == 404
        the_four(nobody, where="an answer nobody wrote")


@pytest.mark.anyio
async def test_PLD_S06_the_api_names_the_host_of_the_environment_it_runs_in(
    database: TestDatabase,
) -> None:
    """`PLD-S06`, `PLD-R05`: `PLAID_ENV=sandbox` puts the sandbox host in the policy alone."""
    for plaid_env in ("production", "sandbox"):
        app = api.app_on(database, PLAID_ENV=plaid_env)
        async with api.client(app) as browser:
            the_four(await api.open_setup(browser), where=plaid_env, plaid_env=plaid_env)
            nothing = await browser.get("/nothing-here")
            policy = directives(nothing.headers["content-security-policy"])
        assert policy["connect-src"] == ["'self'", PLAID_HOSTS[plaid_env]]
        assert policy["frame-src"] == [PLAID_FRAME]
