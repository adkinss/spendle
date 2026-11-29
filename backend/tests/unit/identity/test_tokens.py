"""The tokens behind links and sessions: `IDN-R20`, `IDN-R27`, `IDN-R38` (`PLAN.md` slice 1.1).

A token is random enough that it cannot be guessed, and only its hash is ever stored. The hash is
keyed with the instance's session secret, which is passed in rather than read here, so the domain
keeps to the standard library and holds no settings.
"""

from __future__ import annotations

import hashlib
import hmac
import string

from spendle.identity.domain.tokens import TOKEN_BYTES, new_token, token_hash

KEY = b"a-session-secret-that-exists-for-this-test-only"
ANOTHER_KEY = b"a-second-session-secret-for-this-test-only"
URLSAFE = set(string.ascii_letters + string.digits + "-_")


def test_IDN_R38_tokens_are_unpredictable_and_never_repeat() -> None:
    """`IDN-R38`: 500 tokens are 500 different values, each of `TOKEN_BYTES` random bytes."""
    tokens = {new_token() for _ in range(500)}
    assert len(tokens) == 500
    fewest_characters = -(-TOKEN_BYTES * 4 // 3)  # what the URL-safe alphabet needs
    for token in tokens:
        assert set(token) <= URLSAFE
        assert len(token) >= fewest_characters


def test_IDN_R20_only_a_hash_of_a_token_is_stored() -> None:
    """`IDN-R20`: the token itself never reaches the record, and its hash is repeatable."""
    token = new_token()
    digest = token_hash(token, key=KEY)
    assert digest != token
    assert token not in digest
    assert len(digest) == 64
    assert digest == hmac.new(KEY, token.encode(), hashlib.sha256).hexdigest()
    assert token_hash(token, key=KEY) == digest


def test_IDN_R38_a_token_hash_changes_with_the_instance_secret() -> None:
    """`IDN-R38`: a stolen row is not enough, because the hash is keyed with the instance secret."""
    token = new_token()
    assert token_hash(token, key=ANOTHER_KEY) != token_hash(token, key=KEY)
    assert token_hash("a-token-nobody-else-has", key=KEY) != token_hash(token, key=KEY)
