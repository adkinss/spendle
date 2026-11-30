"""The cipher a stored credential is written with: `SYN-S10`, `SYN-S11` (`PLAN.md` slice 3.3).

`SYN-R09` asks for an authenticated cipher over a key read from the environment, `SYN-R10` for a
start that refuses a key it cannot use, and `SYN-R11` for a credential that appears nowhere it could
be read. This file holds the cipher's half of all three: what a stored value is, what it refuses,
and which keys a start accepts.

What it cannot hold is the first clause of `SYN-S10` — "GIVEN a stored connection, WHEN the database
is read directly" — because there is no connection table until slice 3.4. What is here is the value
that table will hold, and slice 3.4's own test reads the row back.
"""

from __future__ import annotations

import base64
import traceback
from urllib.parse import urlsplit

import pytest

from spendle.entrypoints import api
from spendle.operations.adapters.environment import read_settings
from spendle.shared.adapters.encryption import AesGcmCipher
from spendle.shared.application.ports import CredentialCipher
from spendle.shared.domain.errors import CredentialUnreadable, InvalidSetting
from tests.support.environment import environment_with, example_environment

#: An Access URL as the Bridge answers with one: `https`, with Basic-Auth credentials in it.
ACCESS_URL = "https://bridge-user:a-bridge-password@bridge.simplefin.org/simplefin"
PASSWORD = urlsplit(ACCESS_URL).password or ""
#: Two keys of the right length with nothing in common, so one cannot read what the other wrote.
KEY = bytes(range(32))
OTHER_KEY = bytes(range(1, 33))
#: `SYN-S11`'s three shapes: missing, short, and a value that decodes to the wrong length.
SHORT_KEY = base64.b64encode(b"a-short-key").decode("ascii")
WRONG_LENGTH_KEY = base64.b64encode(b"x" * 16).decode("ascii")
WRONG_KEYS = [
    (None, "required"),
    (SHORT_KEY, "32 bytes"),
    (WRONG_LENGTH_KEY, "decodes to"),
]


def cipher_for(key: bytes = KEY) -> AesGcmCipher:
    """The cipher of this file's key, or of another when a test is about two of them."""
    return AesGcmCipher(key)


def test_SYN_S10_a_stored_credential_holds_no_plain_text_of_the_access_url() -> None:
    """`SYN-R09`, `SYN-R11`: the stored value is not the Access URL, and holds no part of it."""
    stored = cipher_for().encrypt(ACCESS_URL)

    assert PASSWORD, "the Access URL this file uses carries no credentials to hold the cipher to"
    assert stored != ACCESS_URL
    assert ACCESS_URL not in stored
    assert PASSWORD not in stored
    assert "bridge.simplefin.org" not in stored
    # And nothing is lost: the key that wrote it reads back exactly what was written.
    assert cipher_for().decrypt(stored) == ACCESS_URL


def test_SYN_S10_a_value_written_with_another_key_is_refused_without_quoting_it() -> None:
    """`SYN-R09`, `SYN-R11`: the cipher is authenticated, and its refusal names no credential."""
    stored = cipher_for(OTHER_KEY).encrypt(ACCESS_URL)

    with pytest.raises(CredentialUnreadable) as refused:
        cipher_for().decrypt(stored)

    assert refused.value.code == "credential_unreadable"
    assert PASSWORD not in str(refused.value)
    assert stored not in str(refused.value)


def test_SYN_S12_a_refusal_carries_no_credential_in_its_trace() -> None:
    """`SYN-R11`: an exception trace is a place a credential may not reach either.

    The refusal is raised inside a `try`, exactly as a caller meets it, and the trace is formatted
    the way the log writes one: neither the credential nor the stored value is anywhere in it.
    """
    stored = cipher_for(OTHER_KEY).encrypt(ACCESS_URL)
    try:
        cipher_for().decrypt(stored)
    except CredentialUnreadable as refused:
        trace = "".join(traceback.format_exception(refused))

    assert PASSWORD not in trace
    assert stored not in trace
    assert ACCESS_URL not in trace


def test_encryption_two_writes_of_one_credential_are_two_different_values() -> None:
    """`SYN-R09`: a fresh nonce per value, so a stored value says nothing by repeating itself."""
    cipher = cipher_for()
    assert cipher.encrypt(ACCESS_URL) != cipher.encrypt(ACCESS_URL)


def test_encryption_a_stored_value_that_was_changed_is_refused() -> None:
    """`SYN-R09`: a value that was edited is refused rather than read as something it is not."""
    version, nonce, sealed = cipher_for().encrypt(ACCESS_URL).split(".")
    edited = ".".join((version, nonce, ("B" if sealed[0] == "A" else "A") + sealed[1:]))

    with pytest.raises(CredentialUnreadable):
        cipher_for().decrypt(edited)


@pytest.mark.parametrize(
    "stored",
    [
        "",
        "not-a-stored-credential",
        "v1.AAAAAAAAAAAAAAAA",
        "v1.AAAAAAAAAAAAAAAA.not-base64!!",
        "v2.AAAAAAAAAAAAAAAA.AAAAAAAAAAAAAAAAAAAAAAAA",
    ],
)
def test_encryption_a_value_that_is_not_a_stored_credential_is_refused(stored: str) -> None:
    """`SYN-R09`: a value this cipher did not write is one refusal, whatever is wrong with it."""
    with pytest.raises(CredentialUnreadable):
        cipher_for().decrypt(stored)


def test_encryption_the_adapter_is_the_port_slice_3_4_will_hand_over() -> None:
    """`SYN-R09`: what a repository is given is the port, and this class is its implementation."""
    assert isinstance(cipher_for(), CredentialCipher)


def test_encryption_a_key_that_is_not_32_bytes_is_refused_naming_the_setting() -> None:
    """`SYN-R10`: the cipher refuses a key it cannot use, and the refusal names `ENCRYPTION_KEY`."""
    with pytest.raises(InvalidSetting) as refused:
        AesGcmCipher(b"too short")
    assert refused.value.setting == "ENCRYPTION_KEY"


@pytest.mark.parametrize(("key", "fragment"), WRONG_KEYS)
def test_SYN_S11_a_key_that_is_missing_short_or_the_wrong_length_stops_the_start(
    key: str | None, fragment: str
) -> None:
    """`SYN-R10`: each of the three is refused, and each refusal names the setting."""
    with pytest.raises(InvalidSetting) as refused:
        read_settings(environment_with(ENCRYPTION_KEY=key))
    assert refused.value.setting == "ENCRYPTION_KEY"
    assert fragment in refused.value.message


def test_SYN_S11_a_valid_key_starts_the_application_and_is_the_one_the_cipher_uses() -> None:
    """`SYN-R10`: with a key of its own the process builds, and the key it read is the cipher's."""
    settings = read_settings(example_environment())
    cipher = cipher_for(settings.encryption_key)

    assert len(settings.encryption_key) == 32
    assert cipher.decrypt(cipher.encrypt(ACCESS_URL)) == ACCESS_URL
    # `build` is what `main` serves, and a key it cannot use is one of the things a start refuses
    # on (`SYN-R10`): this is that start, made without serving anything and without a database.
    api.build(settings)
