"""The Plaid client, the local fake and the one address (`PLD-R03`, `PLD-S04`).

`specs/016-plaid.md` section 4 puts the fake on a loopback address and says the client is
pointed at it with `PLAID_ALLOW_LOCAL_ADDRESSES` on; with it off, `PLD-R03`'s two addresses are
the only ones allowed. The fake is a real HTTPS server on a real socket and the client is the
one the application builds, so nothing here is doubled: what a test proves, it proves about the
code that will call Plaid.

This slice proves the transport and the one call the keys are checked with (`PLD-R01`'s call),
because every later call is made the same way: a `POST` of a JSON body, the household's keys in
the two headers Plaid names, and an `error_code` read from a refusal (`PLD-R18`). The calls that
read and store are the slices that follow.
"""

from __future__ import annotations

import pytest

from spendle.entrypoints.api import build
from spendle.operations.adapters.environment import read_settings
from spendle.shared.domain.errors import InvalidSetting
from spendle.sync.adapters.plaid import PlaidProvider
from spendle.sync.domain.errors import (
    PlaidEnvNotAllowed,
    PlaidRefused,
    ProviderAnswerUnreadable,
    ProviderUnreachable,
)
from spendle.sync.domain.plaid import PRODUCTION_BASE, SANDBOX_BASE, PlaidKeys, base_address
from tests.support.environment import environment_with
from tests.support.plaid_fake import CLIENT_ID, KEYS_PATH, SECRET, FakePlaid

#: Keys the fake accepts. Neither is a secret, because the fake has nothing to protect.
KEYS = PlaidKeys(client_id=CLIENT_ID, secret=SECRET)
WRONG_KEYS = PlaidKeys(client_id=CLIENT_ID, secret=SECRET + "-and-then-some")


def client(*, base: str, allow_local: bool = True, timeout: float = 5.0) -> PlaidProvider:
    """The real client, pointed at an address a test chooses."""
    return PlaidProvider(base=base, allow_local_addresses=allow_local, timeout=timeout)


def test_PLD_S04_the_setting_allows_plaids_two_environments_and_nothing_else() -> None:
    """`PLD-R03`: `production` is the default, `sandbox` the other, and anything else is refused."""
    assert base_address(None) == PRODUCTION_BASE == "https://production.plaid.com"
    assert base_address("") == PRODUCTION_BASE
    assert base_address("production") == PRODUCTION_BASE
    assert base_address("sandbox") == SANDBOX_BASE == "https://sandbox.plaid.com"
    with pytest.raises(PlaidEnvNotAllowed) as refused:
        base_address("development")
    assert "PLAID_ENV" in str(refused.value), "the refusal does not name the setting"
    assert "development" in str(refused.value), "the refusal does not name the value"


def test_PLD_S04_spendle_refuses_to_start_on_an_environment_plaid_does_not_have() -> None:
    """`PLD-R03`: the start itself stops, naming `PLAID_ENV`, before any request is made."""
    settings = read_settings(environment_with(PLAID_ENV="development"))
    with pytest.raises(PlaidEnvNotAllowed) as refused:
        build(settings)
    assert "PLAID_ENV" in str(refused.value)


def test_PLD_S07_a_redirect_uri_that_is_not_https_refuses_the_start_in_production() -> None:
    """`PLD-R06`: `http` is for Sandbox only, and the refusal names `PLAID_REDIRECT_URI`."""
    for environment in (None, "", "production"):
        settings = read_settings(
            environment_with(PLAID_ENV=environment, PLAID_REDIRECT_URI="http://localhost:8080/")
        )
        with pytest.raises(InvalidSetting) as refused:
            build(settings)
        assert "PLAID_REDIRECT_URI" in str(refused.value), f"PLAID_ENV={environment!r}"


def test_PLD_S07_an_https_uri_is_allowed_in_production_and_any_uri_in_the_sandbox() -> None:
    """`PLD-R06`: the rule is about `production` and `http` together, and about nothing else."""
    allowed = (
        ("production", "https://spendle.example/plaid/"),
        ("sandbox", "https://spendle.example/plaid/"),
        ("sandbox", "http://localhost:8080/"),
        ("production", None),
    )
    for environment, uri in allowed:
        settings = read_settings(environment_with(PLAID_ENV=environment, PLAID_REDIRECT_URI=uri))
        assert build(settings) is not None, (environment, uri)


def test_PLD_S07_a_redirect_uri_that_is_not_an_address_is_refused_by_the_reader() -> None:
    """`PLD-R06`: empty means no redirect URI, and a value that is no address is refused."""
    assert read_settings(environment_with()).plaid_redirect_uri is None
    held = read_settings(environment_with(PLAID_REDIRECT_URI="https://spendle.example/plaid/"))
    assert held.plaid_redirect_uri == "https://spendle.example/plaid/"
    with pytest.raises(InvalidSetting) as refused:
        read_settings(environment_with(PLAID_REDIRECT_URI="spendle.example"))
    assert "PLAID_REDIRECT_URI" in str(refused.value)


def test_PLD_S04_the_two_settings_are_read_with_their_defaults() -> None:
    """`PLD-R03`: `PLAID_ENV` and the test-only switch are in the reader, off by default."""
    settings = read_settings(environment_with())
    assert settings.plaid_env is None, "the default must be the empty value, which is production"
    assert settings.plaid_allow_local_addresses is False
    on = read_settings(environment_with(PLAID_ALLOW_LOCAL_ADDRESSES="1", PLAID_ENV="sandbox"))
    assert on.plaid_allow_local_addresses is True
    assert on.plaid_env == "sandbox"


@pytest.mark.anyio
async def test_PLD_S04_the_loopback_base_is_not_called_while_the_local_setting_is_off() -> None:
    """`PLD-R03`: with the test-only setting off, the fake's address is not called at all."""
    with FakePlaid() as bank:
        with pytest.raises(PlaidEnvNotAllowed):
            await client(base=bank.base, allow_local=False).check_keys(KEYS)
        assert bank.requests == (), "a request reached the fake while the setting was off"


@pytest.mark.anyio
async def test_PLD_R01_the_keys_are_checked_with_exactly_one_request_that_carries_them() -> None:
    """`PLD-R01`: one call, to the one path, with the two keys in the headers Plaid names."""
    with FakePlaid() as bank:
        await client(base=bank.base).check_keys(KEYS)
        assert [one.path for one in bank.requests] == [KEYS_PATH], "not exactly one request"
        sent = bank.requests[0]
        assert sent.method == "POST"
        assert sent.headers["plaid-client-id"] == CLIENT_ID
        assert sent.headers["plaid-secret"] == SECRET
        assert sent.headers["content-type"].startswith("application/json")


@pytest.mark.anyio
async def test_PLD_R18_a_refusal_is_read_by_its_error_code_and_never_says_the_secret() -> None:
    """`PLD-R18`, `PLD-R02`: the code decides what follows, and no sentence holds a key."""
    with FakePlaid() as bank:
        with pytest.raises(PlaidRefused) as refused:
            await client(base=bank.base).check_keys(WRONG_KEYS)
        assert refused.value.error_code == "INVALID_API_KEYS"
        assert refused.value.status == 401
        for key in (WRONG_KEYS.secret, WRONG_KEYS.client_id):
            assert key not in str(refused.value), "a key is in the refusal's sentence"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("code", "status"),
    [("ITEM_LOGIN_REQUIRED", 400), ("RATE_LIMIT_EXCEEDED", 429), ("INSTITUTION_DOWN", 400)],
)
async def test_PLD_R18_every_error_code_crosses_as_the_code_plaid_sent(
    code: str, status: int
) -> None:
    """`PLD-R18`: the client carries the code unchanged; what a code *means* is the sync's rule."""
    with FakePlaid() as bank:
        bank.always[KEYS_PATH] = (status, code)
        with pytest.raises(PlaidRefused) as refused:
            await client(base=bank.base).check_keys(KEYS)
        assert refused.value.error_code == code
        assert refused.value.status == status


@pytest.mark.anyio
async def test_SYN_R42_a_server_error_and_a_dropped_connection_are_one_unreachable_bank() -> None:
    """`SYN-R42`, `PLD-R18`: a `5xx` and a transport failure are the failures that are retried."""
    with FakePlaid() as bank:
        bank.always[KEYS_PATH] = (500, "INTERNAL_SERVER_ERROR")
        with pytest.raises(ProviderUnreachable):
            await client(base=bank.base).check_keys(KEYS)
    with FakePlaid() as bank:
        bank.drops = 1
        with pytest.raises(ProviderUnreachable):
            await client(base=bank.base).check_keys(KEYS)


@pytest.mark.anyio
async def test_SYN_R42_a_call_that_outlasts_its_deadline_is_an_unreachable_bank() -> None:
    """`SYN-R42`: the deadline is the client's own, and passing it is a failure to answer."""
    with FakePlaid() as bank:
        bank.delay = 1.0
        with pytest.raises(ProviderUnreachable):
            await client(base=bank.base, timeout=0.2).check_keys(KEYS)


@pytest.mark.anyio
async def test_SYN_R43_an_answer_that_is_not_json_changes_nothing_and_is_unreadable() -> None:
    """`SYN-R43`, `PLD-R18`: an answer that cannot be read is neither a pass nor a retry."""
    with FakePlaid() as bank:
        bank.malformed = True
        with pytest.raises(ProviderAnswerUnreadable):
            await client(base=bank.base).check_keys(KEYS)
