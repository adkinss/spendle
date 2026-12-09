"""The provider port, the local fake and the rule about which addresses may be called (`SYN-S04`).

The fake SimpleFIN server of `003` section 4 sits on a loopback address, so with the test-only
setting off the rule refuses it and not one byte reaches the server, and with the setting on the
same claim succeeds — which is `SYN-S04`, the scenario this slice is for.

The tests after it are the port's other half and the two ways the rule is reached: a name that
resolves to a loopback address is refused exactly as the address itself is, a name that resolves to
nothing is a refusal rather than a 500, and the Account Set the fake reports is read into the
records the rules of 3.5 and 3.6 work from. Nothing here is doubled: the client is the one the
application builds, and the server is a real HTTPS server on a real socket.

The last three are section 5.8's, and each is a different half of `SYN-R50` and `SYN-R51`: one
redirect is followed when its target is the address that was called (`SYN-S47`), a target at another
address is judged by `SYN-R03` and refused before any packet is sent to it (`SYN-S48`), and a call
that fails at the transport names the kind of failure instead of leaving the sentence blank
(`SYN-S49`).
"""

from __future__ import annotations

import base64
from datetime import UTC, datetime
from urllib.parse import urlsplit

import pytest

from spendle.sync.adapters.simplefin import SimpleFinProvider
from spendle.sync.domain.errors import (
    AddressNotPublic,
    AddressNotResolvable,
    ProviderAnswerUnreadable,
    ProviderRefused,
    ProviderUnreachable,
)
from tests.support.simplefin_fake import REDIRECTED_ACCOUNTS_PATH, FakeBank

# The window a caller hands the port, which is `SYN-R23`'s business and not this slice's: what is
# held here is that the two instants are the two the request carries.
WINDOW_START = datetime(2026, 11, 1, 0, 0, tzinfo=UTC)
WINDOW_END = datetime(2026, 11, 29, 0, 0, tzinfo=UTC)


def client(*, allow_local: bool = False, timeout: float = 5.0) -> SimpleFinProvider:
    """The real client, with the test-only setting and the deadline a test chooses."""
    return SimpleFinProvider(allow_local_addresses=allow_local, timeout=timeout)


@pytest.mark.anyio
async def test_SYN_S04_a_loopback_claim_address_is_refused_and_no_request_is_made() -> None:
    """`SYN-R03`: with the setting off, the rule refuses and the server is never reached."""
    with FakeBank() as bank:
        with pytest.raises(AddressNotPublic) as refused:
            await client().claim(bank.claim_address)
        assert "public" in str(refused.value), "the refusal does not name the address rule"
        assert "127.0.0.1" in str(refused.value), "the refusal does not name the address"
        assert bank.requests == (), "a request reached the server the rule refused"


@pytest.mark.anyio
async def test_SYN_S04_the_same_address_claims_when_the_local_setting_is_on() -> None:
    """`SYN-R03`, `SYN-R04`: with the setting on the claim succeeds, in one `POST` and no other."""
    with FakeBank() as bank:
        claimed = await client(allow_local=True).claim(bank.claim_address)
        assert claimed == bank.access_url
        assert [request.method for request in bank.requests] == ["POST"]
        assert bank.requests[0].path == urlsplit(bank.claim_address).path


@pytest.mark.anyio
async def test_a_name_that_resolves_to_a_loopback_address_is_refused_too() -> None:
    """The rule is about the addresses a name resolves to, not about the text of the name."""
    with FakeBank() as bank:
        named = bank.claim_address.replace("127.0.0.1", "localhost")
        with pytest.raises(AddressNotPublic) as refused:
            await client().claim(named)
        assert "localhost" in str(refused.value)
        assert "127.0.0.1" in str(refused.value)
        assert bank.requests == ()


@pytest.mark.anyio
async def test_a_name_that_resolves_to_nothing_is_refused_rather_than_failing_the_request() -> None:
    """A host that resolves to nothing is a sentence a form can show, not a 500 (`SPD-R27`)."""
    with pytest.raises(AddressNotResolvable) as refused:
        await client().claim("https://no-such-host.invalid/simplefin/claim/claim-token-1")
    assert "no-such-host.invalid" in str(refused.value)


@pytest.mark.anyio
async def test_the_account_set_the_fake_reports_is_read_as_the_source_reported_it() -> None:
    """`SYN-R14`, `SYN-R24`: the answer becomes the records the rules work from, values as sent."""
    with FakeBank() as bank:
        reported = await client(allow_local=True).accounts(
            bank.access_url, since=WINDOW_START, until=WINDOW_END
        )
    assert [connection.name for connection in reported.connections] == ["Northfield Bank"]
    assert reported.errors == ()
    checking, travel = reported.accounts
    assert (checking.id, checking.name, checking.currency) == (
        "1291-8823",
        "Everyday Checking",
        "USD",
    )
    assert checking.conn_id == "CON-NORTHFIELD"
    assert checking.balance == "4215.60"
    assert checking.balance_date == datetime(2026, 11, 29, 6, 14, tzinfo=UTC)
    assert [row.id for row in checking.transactions] == [
        "1291-8823-1",
        "1291-8823-2",
        "1291-8823-3",
    ]
    assert checking.transactions[0].posted == datetime(2026, 12, 1, 3, 0, tzinfo=UTC)
    assert checking.transactions[0].amount == "100.23"
    assert checking.transactions[0].description == "ACME STORE 12"
    assert checking.transactions[0].payee == "Acme Store"
    assert checking.transactions[1].payee is None
    assert (travel.name, travel.currency) == ("Euro Travel", "EUR")
    assert travel.transactions == ()


@pytest.mark.anyio
async def test_the_account_request_carries_the_window_it_was_given_and_no_pending() -> None:
    """The two instants are the two the request carries, and `SYN-R25`'s parameter is not sent."""
    with FakeBank() as bank:
        await client(allow_local=True).accounts(
            bank.access_url, since=WINDOW_START, until=WINDOW_END
        )
    asked = bank.requests[0]
    assert asked.method == "GET"
    assert asked.path == "/simplefin/accounts"
    assert asked.query["start-date"] == [str(int(WINDOW_START.timestamp()))]
    assert asked.query["end-date"] == [str(int(WINDOW_END.timestamp()))]
    assert "pending" not in asked.query
    # `SYN-R04`: the Access URL's own Basic-Auth credentials are what the request carries.
    credentials = urlsplit(bank.access_url)
    sent = base64.b64encode(f"{credentials.username}:{credentials.password}".encode()).decode()
    assert asked.headers["authorization"] == f"Basic {sent}"


@pytest.mark.anyio
async def test_a_dropped_connection_is_a_failure_of_the_bank_and_not_of_this_client() -> None:
    """`SYN-R42`'s first half, at the port: a connection that drops is reported as a failed call."""
    with FakeBank() as bank:
        bank.drops = 1
        with pytest.raises(ProviderUnreachable):
            await client(allow_local=True).claim(bank.claim_address)
        assert len(bank.requests) == 1


@pytest.mark.anyio
async def test_an_answer_that_never_comes_is_a_failure_of_the_bank() -> None:
    """The deadline is this client's, so a bank that does not answer in time is a failed call."""
    with FakeBank() as bank:
        bank.delay = 0.5
        with pytest.raises(ProviderUnreachable):
            await client(allow_local=True, timeout=0.1).claim(bank.claim_address)


@pytest.mark.anyio
async def test_a_status_this_client_does_not_accept_is_reported_as_a_refusal() -> None:
    """A claim answered `403` is a refusal the caller reads, and the claim is not retried."""
    with FakeBank() as bank:
        bank.claim_status = 403
        with pytest.raises(ProviderRefused) as refused:
            await client(allow_local=True).claim(bank.claim_address)
        assert "403" in str(refused.value)
        assert len(bank.requests) == 1, "the refused claim was tried more than once"


@pytest.mark.anyio
async def test_an_answer_that_is_not_an_account_set_is_a_failure_rather_than_an_empty_one() -> None:
    """`SYN-R43` at the port: a body that cannot be read is refused, not read as no accounts."""
    with FakeBank() as bank:
        bank.accounts_body = "this is not JSON at all"
        with pytest.raises(ProviderAnswerUnreadable):
            await client(allow_local=True).accounts(
                bank.access_url, since=WINDOW_START, until=WINDOW_END
            )


@pytest.mark.anyio
async def test_an_answer_with_no_accounts_list_is_a_failure_too() -> None:
    """`SYN-R43`: "nothing to report" and "not a report" are two different answers."""
    with FakeBank() as bank:
        bank.accounts_body = '{"errlist": [], "connections": []}'
        with pytest.raises(ProviderAnswerUnreadable):
            await client(allow_local=True).accounts(
                bank.access_url, since=WINDOW_START, until=WINDOW_END
            )


@pytest.mark.anyio
async def test_a_claim_that_answers_something_other_than_an_access_url_is_a_failure() -> None:
    """`SYN-R04`: the body is read as the Access URL, and a body that is not one is refused."""
    with FakeBank() as bank:
        bank.claim_body = "https://bridge.example/simplefin"
        with pytest.raises(ProviderAnswerUnreadable):
            await client(allow_local=True).claim(bank.claim_address)


@pytest.mark.anyio
async def test_SYN_S47_a_307_on_the_account_read_is_followed() -> None:
    """`SYN-R50`: one redirect is followed, to another path on the address that was called."""
    with FakeBank() as bank:
        bank.accounts_redirect = f"https://{bank.address}{REDIRECTED_ACCOUNTS_PATH}"
        reported = await client(allow_local=True).accounts(
            bank.access_url, since=WINDOW_START, until=WINDOW_END
        )
    assert [request.method for request in bank.requests] == ["GET", "GET"], "one hop, and no more"
    assert [request.path for request in bank.requests] == [
        "/simplefin/accounts",
        REDIRECTED_ACCOUNTS_PATH,
    ]
    assert [connection.name for connection in reported.connections] == ["Northfield Bank"]
    assert [account.id for account in reported.accounts] == ["1291-8823", "5510-2210"]


@pytest.mark.anyio
async def test_SYN_S48_a_307_to_a_refused_target_is_refused() -> None:
    """`SYN-R50`, `SYN-R03`: a target at another address is judged, and a loopback one refused."""
    with FakeBank() as bank:
        # Another address than the one the read called, which is what the rule is about: the same
        # host on a port nothing serves would still be reached, and this one is refused first.
        bank.accounts_redirect = "https://127.0.0.1:9/simplefin/accounts"
        with pytest.raises(AddressNotPublic) as refused:
            await client(allow_local=True).accounts(
                bank.access_url, since=WINDOW_START, until=WINDOW_END
            )
        assert "public" in str(refused.value), "the refusal does not name the address rule"
        assert "127.0.0.1" in str(refused.value), "the refusal does not name the address"
        assert [request.path for request in bank.requests] == ["/simplefin/accounts"], (
            "a request reached the address the rule refused"
        )


@pytest.mark.anyio
async def test_SYN_S49_a_deadline_names_itself() -> None:
    """`SYN-R51`, `SYN-R42`: a failure's sentence names the kind of failure, and is never blank."""
    with FakeBank() as bank:
        bank.delay = 0.5
        with pytest.raises(ProviderUnreachable) as failed:
            await client(allow_local=True, timeout=0.1).accounts(
                bank.access_url, since=WINDOW_START, until=WINDOW_END
            )
    sentence = str(failed.value)
    assert "did not finish inside the deadline" in sentence, (
        f"a deadline does not name itself: {sentence}"
    )
    assert not sentence.endswith(": ."), f"the failure's sentence is blank: {sentence}"
