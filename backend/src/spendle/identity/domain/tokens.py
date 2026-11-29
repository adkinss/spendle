"""The tokens behind invite links, reset links and sessions: `IDN-R20`, `IDN-R27`, `IDN-R38`.

A token is `TOKEN_BYTES` bytes from the operating system's random source, written in the URL-safe
alphabet because it travels inside a link. Only its hash is ever stored, and the hash is keyed with
the instance's session secret, which the caller passes in: the domain reads no settings
(`PLAN.md` section 3).
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

TOKEN_BYTES = 32


def new_token() -> str:
    """A fresh token: 256 bits of randomness, in the URL-safe alphabet, since a link carries it."""
    return secrets.token_urlsafe(TOKEN_BYTES)


def token_hash(token: str, *, key: bytes) -> str:
    """What a record keeps in place of the token: HMAC-SHA256 of it, keyed with the secret."""
    return hmac.new(key, token.encode("utf-8"), hashlib.sha256).hexdigest()
