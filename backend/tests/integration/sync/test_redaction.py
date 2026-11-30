"""What a claim is allowed to write down: `SYN-S12` (`PLAN.md` slice 3.3).

`SYN-R11` names five places a credential may never appear — an API response, a log line, an error
message, an exception trace and an audit record — and this file holds the two a claim can reach
today: the line the act writes to the log, and the error body of every way the route refuses. The
audit record arrives with the connection act of slice 3.4 and the run records with the sync of 3.6,
and each of those slices reads its own back against this rule.

The bank is the fake of `003` section 4 over a real socket, and the log is the one the process
configures (`OPS-R37`), over a stream the test reads: the same handler, the same formatter and the
same redactor, so what is asserted is the line a reader of the container's output would see rather
than a captured record. The handler is installed by `build`, which is why the `log` fixture is set
up after the application is.
"""

from __future__ import annotations

import asyncio
import io
import json
from urllib.parse import urlsplit

import pytest
from starlette.types import ASGIApp

from spendle.operations.adapters.logging import configure_logging
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.simplefin_fake import FakeBank

#: The logger the claim's own line comes from (`spendle.sync.application.claim`).
CLAIM_LOGGER = "spendle.sync.application.claim"
#: A paste that is not Base64 at all (`SYN-S03`). A name rather than a literal, so that a value
#: which reads like a credential is not mistaken for one by a linter walking the source.
NOT_A_TOKEN = "not-a-token!!"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def app(database: TestDatabase) -> ASGIApp:
    """The application with `SYN-R03`'s test-only setting on, so a test can reach the fake."""
    return api.app_on(database, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


@pytest.fixture
def log(app: ASGIApp) -> io.StringIO:
    """The log, over a stream a test reads: the same handler the process installs (`OPS-R37`).

    `build` configures the log when the application is made, and this configures it again over a
    stream of the test's own, so a test reads the line the formatter and the redactor wrote. The
    instance's own secret values are the subject of `tests/unit/test_logging.py`; what this file is
    about is a line whose address went through `redacted` (`SYN-R11`).
    """
    stream = io.StringIO()
    configure_logging(level="info", stream=stream)
    return stream


def lines_of(written: str, *, logger_name: str) -> list[dict[str, object]]:
    """The structured lines one logger wrote, as the reader of the container's output sees them."""
    read = [json.loads(line) for line in written.splitlines() if line.startswith("{")]
    return [line for line in read if line.get("logger") == logger_name]


@pytest.mark.anyio
async def test_SYN_S12_a_claim_writes_one_line_and_the_address_in_it_is_redacted(
    app: ASGIApp, log: io.StringIO
) -> None:
    """`SYN-R11`: the act writes one line, it names the host and port, and it holds no secret."""
    with FakeBank() as bank:
        token = sync.setup_token_for(bank.claim_address)
        password = urlsplit(bank.access_url).password or ""
        async with api.signed_in(app) as (sam, sam_token):
            claimed = await sync.claim_connection(sam, setup_token=token, token=sam_token)
        assert claimed.status_code == 200, claimed.text
        written = log.getvalue()

        assert password, "the fake's Access URL carries no credentials to hold the log to"
        # One line for the one act, and the address in it is the host and port and no more: the
        # token in the path of the claim address is the credential, and it is not written down.
        lines = lines_of(written, logger_name=CLAIM_LOGGER)
        assert len(lines) == 1, written
        assert lines[0]["fields"] == {"claim_address": urlsplit(bank.claim_address).netloc}
        # Nothing written is the credential: not the Access URL, not its password, not the setup
        # token, and no Authorization header.
        for secret in (bank.access_url, password, token):
            assert secret not in written
        assert "authorization" not in written.lower()
        assert "basic" not in written.lower()
        # And no other writer wrote the address: a client library logs every request it makes at the
        # level this instance writes at, with the whole URL, and the path of a claim address is the
        # Bridge's one-time token. The one line that names the address is Spendle's own, redacted.
        assert written.count(urlsplit(bank.claim_address).netloc) == 1
        assert urlsplit(bank.claim_address).path not in written


@pytest.mark.anyio
async def test_SYN_S12_every_way_the_claim_refuses_holds_no_credential(
    app: ASGIApp, log: io.StringIO
) -> None:
    """`SYN-R11`: no refusal's body, and no line a refused claim wrote, holds the secret."""
    with FakeBank() as bank:
        token = sync.setup_token_for(bank.claim_address)
        password = urlsplit(bank.access_url).password or ""
        bodies: list[str] = []
        async with api.signed_in(app) as (sam, sam_token):
            # A paste that is not Base64: refused by the rule, before anything is sent.
            unreadable = await sync.claim_connection(sam, setup_token=NOT_A_TOKEN, token=sam_token)
            assert unreadable.status_code == 422, unreadable.text
            bodies.append(unreadable.text)
            # The Bridge's `403`, which is `SYN-R04`'s own sentence.
            bank.claim_status = 403
            refused_token = await sync.claim_connection(sam, setup_token=token, token=sam_token)
            assert refused_token.status_code == 422, refused_token.text
            bodies.append(refused_token.text)
            # A status this client does not accept, answered as the bank's own failure.
            bank.claim_status = 400
            refused_status = await sync.claim_connection(sam, setup_token=token, token=sam_token)
            assert refused_status.status_code == 502, refused_status.text
            bodies.append(refused_status.text)
            # `SYN-R11`: the token went in the path of the claim address, and no Authorization
            # header was sent with it. Two requests reached the bank: the paste that is not Base64
            # was refused before anything was sent.
            assert [request.method for request in bank.requests] == ["POST"] * 2
            for request in bank.requests:
                assert "authorization" not in {name.lower() for name in request.headers}
        written = log.getvalue()

    for body in bodies:
        for secret in (bank.access_url, password, token):
            assert secret not in body
        assert "authorization" not in body.lower()
    # A claim that failed writes no line of its own, and nothing of the secret reached the log.
    for secret in (bank.access_url, password, token):
        assert secret not in written
    assert lines_of(written, logger_name=CLAIM_LOGGER) == []
    # Nor did a library write the addresses those two calls were made to.
    assert urlsplit(bank.claim_address).path not in written
