"""The port the sync talks to its bank through (`SYN-R04`, `SYN-R05`).

One port, and the client in `adapters/` is its only implementation: SimpleFIN is the provider this
version has, and the port is what a second one would implement (`003` section 1). What crosses it is
the protocol's own shapes — the Access URL as text, and the answer as the records of
`sync.domain.reported` — so a use case names no status code, no header and no JSON key, and the
translations of everything that can go wrong on the wire are the adapter's.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from spendle.sync.domain.reported import ReportedSet


@runtime_checkable
class BankProvider(Protocol):
    """The bank, as the application calls it: one claim, and one read of an Account Set."""

    async def claim(self, address: str) -> str:
        """`SYN-R04`: one `POST` to `address`, and the Access URL the answer carries.

        Raises `AddressNotPublic` or `AddressNotResolvable` when the address is not one Spendle will
        call (`SYN-R03`) — before anything is sent — `ProviderRefused` for a status this client does
        not accept, `ProviderUnreachable` when the bank does not answer, and
        `ProviderAnswerUnreadable` when what it answered is not an Access URL.
        """
        ...

    async def accounts(self, access_url: str, *, since: datetime, until: datetime) -> ReportedSet:
        """`SYN-R24`, `SYN-R25`: the accounts and transactions one window holds.

        `since` is inclusive and `until` exclusive (`SYN-R23`), and both are instants: which
        instants they are is the caller's rule, so nothing behind this port decides a day
        boundary. The `pending` parameter is never sent, because version 1 has no pending state
        (`SYN-R25`).
        """
        ...
