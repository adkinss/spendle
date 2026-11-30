"""AES-256-GCM, and the form a stored credential is written in (`SYN-R09`, `SPD-R30`).

An authenticated cipher is the whole of what `SYN-R09` asks for: a value that was changed, or that
was written with another instance's key, does not decrypt into a credential to call a bank with — it
is refused. AES-GCM is what `cryptography` offers for that, its nonce is fresh for every value, and
the version below is bound into the ciphertext as its associated data, so the version a value was
written with cannot be edited either.

**The form**, which is the whole of what a table holds: `v1.<base64 nonce>.<base64 ciphertext>`. The
version is there because an operator rotates a key and a later release may replace the cipher, and a
stored value that says which one wrote it needs no guess to be read. Nothing of the plaintext is in
the stored text — no prefix, and no length that gives a hint — and the key never leaves this process
(`SYN-R11`).
"""

from __future__ import annotations

import base64
import binascii
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from spendle.shared.domain.errors import CredentialUnreadable, InvalidSetting

VERSION = "v1"
SEPARATOR = "."
#: AES-GCM's own recommendation for a random nonce, and the length a stored value must carry.
NONCE_BYTES = 12
#: AES-256, which is the length `ENCRYPTION_KEY` decodes to (`SYN-R10`).
KEY_BYTES = 32
KEY_SETTING = "ENCRYPTION_KEY"
KEY_PROBLEM = "must be 32 bytes, as `openssl rand -base64 32` writes it"
#: What a refusal says. None of the three names the value, and none of them names the key.
NOT_A_STORED_VALUE = "The stored credential is not one this instance wrote."
NOT_THIS_KEY = "The stored credential could not be opened with this instance's key."
NOT_TEXT = "The stored credential does not hold text."


class AesGcmCipher:
    """`SYN-R09`: the one way a credential is written down and read back."""

    def __init__(self, key: bytes) -> None:
        """The cipher of `key`, which must be the 32 bytes `ENCRYPTION_KEY` decodes to."""
        if len(key) != KEY_BYTES:
            raise InvalidSetting(KEY_SETTING, KEY_PROBLEM)
        self._cipher = AESGCM(key)

    def encrypt(self, credential: str) -> str:
        """`SYN-R09`: the text to store in place of `credential`, with a nonce of its own."""
        nonce = secrets.token_bytes(NONCE_BYTES)
        sealed = self._cipher.encrypt(nonce, credential.encode("utf-8"), _version())
        return SEPARATOR.join((VERSION, _written(nonce), _written(sealed)))

    def decrypt(self, stored: str) -> str:
        """The credential `stored` holds, or the refusal that this instance cannot read it."""
        nonce, sealed = _parts(stored)
        try:
            opened = self._cipher.decrypt(nonce, sealed, _version())
        except InvalidTag as refused:
            raise CredentialUnreadable(NOT_THIS_KEY) from refused
        try:
            return opened.decode("utf-8")
        except UnicodeDecodeError as refused:
            raise CredentialUnreadable(NOT_TEXT) from refused


def _version() -> bytes:
    """The version as the ciphertext's associated data, so the version cannot be edited either."""
    return VERSION.encode("ascii")


def _written(value: bytes) -> str:
    """Bytes as the text a table holds them as."""
    return base64.b64encode(value).decode("ascii")


def _unwritten(value: str) -> bytes:
    """The bytes a stored part holds, or the refusal that it is not one this cipher wrote."""
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as refused:
        raise CredentialUnreadable(NOT_A_STORED_VALUE) from refused


def _parts(stored: str) -> tuple[bytes, bytes]:
    """The nonce and the ciphertext of a stored value, or the refusal that it is not one."""
    parts = stored.split(SEPARATOR)
    if len(parts) != 3 or parts[0] != VERSION:
        raise CredentialUnreadable(NOT_A_STORED_VALUE)
    nonce, sealed = _unwritten(parts[1]), _unwritten(parts[2])
    if len(nonce) != NONCE_BYTES:
        raise CredentialUnreadable(NOT_A_STORED_VALUE)
    return nonce, sealed
