"""The port a credential is written down through (`SYN-R09`, `LLM-R08`).

A credential belonging to an outside system — the bank's Access URL, and the narration provider's
key — is encrypted before it is stored and read back when it is used. The key that does it is the
instance's rather than the database's (`SPD-R30`). The port is here rather than in one area because
two areas meet it, and its shape is the whole of what they agree on: text in, text out, and nothing
about the cipher crossing it. `spendle.shared.adapters.encryption` is the implementation.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class CredentialCipher(Protocol):
    """`SYN-R09`: the one way a stored credential is written down and read back."""

    def encrypt(self, credential: str) -> str:
        """The text to store in place of `credential`, which nothing without the key can read."""
        ...

    def decrypt(self, stored: str) -> str:
        """The credential `stored` holds.

        Raises `CredentialUnreadable` when this instance cannot read it: a value it did not write,
        one that was changed, or one that was written with another key.
        """
        ...
