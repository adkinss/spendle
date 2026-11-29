"""Argon2id, and the parameters this instance uses: `IDN-R17`, `IDN-R34`.

`argon2-cffi`'s own defaults are Argon2id with a fresh salt per call, which is what `IDN-R17` asks
for: the plaintext is never stored, and two members with the same password do not hold the same
hash. The parameters are left at the library's defaults on purpose. Raising them is an instance's
decision with a memory cost on its host, and nothing in version 1 asks for one; what the tests hold
is the shape — the `$argon2id$` prefix and a non-empty salt — which the schema checks as well.

`verify_nobody` is the one surprising thing here, and `IDN-R34` is why it exists: the refusal for a
login name that belongs to nobody must cost what the refusal for a wrong password costs, or the
clock would say whether the name exists. It verifies against a hash this class made, of a secret
nobody typed, so the work is identical and the answer can only be no.
"""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from spendle.identity.domain.tokens import new_token


class Argon2idHasher:
    """`IDN-R17`: a password in, an Argon2id hash with its own salt out."""

    def __init__(self) -> None:
        self._hasher = PasswordHasher()
        # The hash an unknown login name is verified against (`IDN-R34`), made the first time one is
        # asked for: an instance whose members always type the right name never needs it.
        self._nobody: str | None = None

    def hash(self, password: str) -> str:
        """The hash to store in place of the password."""
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        """`IDN-R34`: whether this password is the one that hash was made from.

        A value that is not a hash at all raises out of here rather than answering no: the column
        refuses anything but an Argon2id hash (`IDN-R17`), so a value like that is a fault to read
        in the log rather than a password to reject.
        """
        try:
            return self._hasher.verify(password_hash, password)
        except VerifyMismatchError:
            return False

    def verify_nobody(self, password: str) -> bool:
        """`IDN-R34`: verify a password against nobody, and always refuse it."""
        if self._nobody is None:
            self._nobody = self._hasher.hash(new_token())
        return self.verify(self._nobody, password)
