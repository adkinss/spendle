"""Argon2id, and the parameters this instance uses: `IDN-R17`.

`argon2-cffi`'s own defaults are Argon2id with a fresh salt per call, which is what the requirement
asks for: the plaintext is never stored, and two members with the same password do not hold the same
hash. The parameters are left at the library's defaults on purpose. Raising them is an instance's
decision with a memory cost on its host, and nothing in version 1 asks for one; what the tests
hold is
the shape — the `$argon2id$` prefix and a non-empty salt — which the schema checks as well.
"""

from __future__ import annotations

from argon2 import PasswordHasher


class Argon2idHasher:
    """`IDN-R17`: a password in, an Argon2id hash with its own salt out."""

    def __init__(self) -> None:
        self._hasher = PasswordHasher()

    def hash(self, password: str) -> str:
        """The hash to store in place of the password."""
        return self._hasher.hash(password)
