"""The claim flow through the route: `SYN-S01` to `S05` and `S09` (`PLAN.md` slice 3.2).

A member pastes a setup token and Spendle claims it: the token is decoded, the address it names is
judged (`SYN-R02`, `SYN-R03`), exactly one `POST` goes to that address (`SYN-R04`), and the answer's
body is read as the Access URL. The bank is the fake of `003` section 4, reached over a real socket,
and every claim here is made against a server that is listening — so "no request was made" is
proven against a reachable host rather than against a name that cannot resolve.

Two things this file decides rather than quotes, and both are in the slice's note:

- **The claim is the route `POST /api/connections/claim`, and slice 3.2 stores nothing.** The record
  a claim becomes — its name, its state, its encrypted Access URL — is `SYN-R07`'s and `SYN-R08`'s,
  and it needs the key of slice 3.3 and the tables of slice 3.4. What this route does is the claim
  itself: `SYN-R01` to `R05` in full, with the credential read and never written down (`SYN-R11`).
- **`S01`'s create clause only.** Changing and deleting a connection need a connection to change, so
  both are slice 3.4's; what is held here is that a MEMBER and a VIEWER may not claim a token at
  all, and that no request reached the bank on their behalf.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from urllib.parse import urlsplit

import pytest
from starlette.types import ASGIApp

from spendle.shared.domain.viewer import Role
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: A paste that is not Base64 at all (`SYN-S03`). A name rather than a literal, so that a value
#: which reads like a credential is not mistaken for one by a linter walking the source.
NOT_A_TOKEN = "not-a-token!!"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application with `SYN-R03`'s test-only setting on, which is how a test reaches the fake.

    The setting is off in every deployment, and the test that holds the rule builds a second
    application with it off: a loopback claim address is the fake's, and refusing one is `SYN-S04`.
    """
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


@pytest.mark.anyio
async def test_SYN_S09_a_claim_is_exactly_one_post_and_the_answer_carries_no_credential(
    app: ASGIApp,
) -> None:
    """`SYN-R04`, `SYN-R05`, `SYN-R11`: one `POST` to the claim address, and no credential in it."""
    with FakeBank() as bank:
        token = sync.setup_token_for(bank.claim_address)
        async with api.signed_in(app) as (sam, sam_token):
            claimed = await sync.claim_connection(sam, setup_token=token, token=sam_token)
        assert claimed.status_code == 200, claimed.text
        # `SYN-R04`, `SYN-R05`: the claim address was sent one request, and it was the claim.
        assert [request.method for request in bank.requests] == ["POST"]
        assert bank.requests[0].path == urlsplit(bank.claim_address).path
        # `SYN-R11`: the answer names the address that was claimed, and holds no part of the secret.
        assert claimed.json()["claim"]["claim_address"] == urlsplit(bank.claim_address).netloc
        assert bank.access_url not in claimed.text
        password = urlsplit(bank.access_url).password or ""
        assert password, "the fake's Access URL carries no credentials to hold the answer to"
        assert password not in claimed.text
        assert token not in claimed.text
        assert "authorization" not in claimed.text.lower()


@pytest.mark.anyio
async def test_SYN_S01_a_member_and_a_viewer_may_not_claim_a_token(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-R01`, `IDN-R11`, `IDN-R50`: neither role claims, and the bank is never called."""
    with FakeBank() as bank:
        token = sync.setup_token_for(bank.claim_address)
        async with api.signed_in(app):
            await identity.add_member(database, login_name="alex", created_at=NOW)
            await identity.add_member(database, login_name="pat", created_at=NOW, role=Role.VIEWER)
        for login_name, role in (("alex", Role.MEMBER), ("pat", Role.VIEWER)):
            async with api.joined(app, login_name=login_name) as (client, their_token):
                refused = await sync.claim_connection(client, setup_token=token, token=their_token)
            assert refused.status_code == 403, refused.text
            assert refused.json()["error"]["code"] == "forbidden"
            assert "Only an Owner" in refused.json()["error"]["message"]
            assert role.value not in refused.json()["error"]["message"]
        assert bank.requests == (), "a claim reached the bank for a member who may not claim"


@pytest.mark.anyio
async def test_SYN_S02_a_token_that_decodes_to_an_http_address_is_refused(app: ASGIApp) -> None:
    """`SYN-R02`: an address that is not `https` is refused, and nothing is sent to it."""
    with FakeBank() as bank:
        # `S02`'s own address, and the fake's own address under `http`: the second is a server
        # that is listening, so "no request was made" is held against something that could answer.
        addresses = (
            "http://bridge.example/claim/abc",
            bank.claim_address.replace("https://", "http://"),
        )
        async with api.signed_in(app) as (sam, sam_token):
            for address in addresses:
                refused = await sync.claim_connection(
                    sam, setup_token=sync.setup_token_for(address), token=sam_token
                )
                assert refused.status_code == 422, refused.text
                assert refused.json()["error"]["field"] == "setup_token"
                assert "https" in refused.json()["error"]["message"]
        assert bank.requests == (), "a request was made to an address that is not https"


@pytest.mark.anyio
async def test_SYN_S03_a_token_that_is_not_base64_is_refused(app: ASGIApp) -> None:
    """`SYN-R02`: a token that is not Base64 is refused with a reason, and nothing is sent."""
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            refused = await sync.claim_connection(sam, setup_token=NOT_A_TOKEN, token=sam_token)
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["field"] == "setup_token"
        assert "not a setup token" in refused.json()["error"]["message"]
        assert bank.requests == (), "a request was made for a token that names no address"


@pytest.mark.anyio
async def test_SYN_S04_a_loopback_claim_address_is_refused_off_and_claimed_on(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-R03`: the fake's address claims with the setting on and is refused with it off."""
    with FakeBank() as bank:
        token = sync.setup_token_for(bank.claim_address)
        # The setting on: the same loopback address claims, which is the second half of `S04`.
        async with api.signed_in(app) as (sam, sam_token):
            claimed = await sync.claim_connection(sam, setup_token=token, token=sam_token)
            assert claimed.status_code == 200, claimed.text
            assert len(bank.requests) == 1
        # The setting off, which is what a deployment runs: the rule refuses, naming the address.
        off = api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="0")
        async with api.joined(off) as (client, their_token):
            refused = await sync.claim_connection(client, setup_token=token, token=their_token)
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["field"] == "setup_token"
        assert "public" in refused.json()["error"]["message"]
        assert "127.0.0.1" in refused.json()["error"]["message"]
        assert len(bank.requests) == 1, "a request reached the address the rule refused"


@pytest.mark.anyio
async def test_SYN_S05_a_claim_answered_403_says_the_token_is_used_or_invalid(
    app: ASGIApp,
) -> None:
    """`SYN-R04`: the `403` is reported in its own words, it may mean a leak, and is not retried."""
    with FakeBank() as bank:
        bank.claim_status = 403
        async with api.signed_in(app) as (sam, sam_token):
            refused = await sync.claim_connection(
                sam, setup_token=sync.setup_token_for(bank.claim_address), token=sam_token
            )
        assert refused.status_code == 422, refused.text
        message = refused.json()["error"]["message"]
        assert "already been used or is not valid" in message
        assert "leaked" in message
        assert refused.json()["error"]["field"] == "setup_token"
        assert len(bank.requests) == 1, "the refused claim was tried again"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("status", "code"),
    [(400, "provider_refused"), (503, "provider_unreachable")],
)
async def test_a_claim_the_bank_does_not_accept_is_an_external_failure(
    app: ASGIApp, status: int, code: str
) -> None:
    """`SPD-R27`: the bank's own failure is a `502` a member can read, not an accidental `500`."""
    with FakeBank() as bank:
        bank.claim_status = status
        async with api.signed_in(app) as (sam, sam_token):
            refused = await sync.claim_connection(
                sam, setup_token=sync.setup_token_for(bank.claim_address), token=sam_token
            )
        assert refused.status_code == 502, refused.text
        assert refused.json()["error"]["code"] == code
        assert len(bank.requests) == 1, "the failed claim was tried again"
