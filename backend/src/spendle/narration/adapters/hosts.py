"""The addresses a host resolves to, which is the only I/O the scheme rule needs (`LLM-R07`).

`LLM-R07` accepts a plain `http` base URL only when its host is a loopback or a private-network
address, and whether a name is one of those is a question about what it *resolves to*: the rule
itself is a pure function of the addresses it is handed (`narration.domain.settings`), and this is
what finds them. A literal address resolves to itself, so the rule is asked the same way for
`http://192.168.1.50:11434/v1` and for `http://ollama:11434/v1` — which is what makes a model
running beside Spendle in Compose work without a setting to allow it.

The resolver is the running loop's own, so nothing here blocks the event loop while a name is looked
up, and a name that resolves to nothing is the refusal `SYN-R03`'s path also raises: a sentence a
form can show rather than a failure of the request.
"""

from __future__ import annotations

import asyncio
import socket
from collections.abc import Sequence

from spendle.narration.domain.errors import BaseUrlNotResolvable


class SocketHostAddresses:
    """`LLM-R07`: every address a host resolves to, as the loop's own resolver answers."""

    async def addresses_of(self, host: str) -> Sequence[str]:
        """Every address `host` resolves to, sorted, or the refusal that there are none."""
        if not host:
            raise BaseUrlNotResolvable(host)
        try:
            resolved = await asyncio.get_running_loop().getaddrinfo(
                host, None, type=socket.SOCK_STREAM
            )
        except socket.gaierror as failure:
            raise BaseUrlNotResolvable(host) from failure
        # An entry of the answer is a `(host, port)` pair whose host is the text the rule judges;
        # the socket module types it loosely, so it is narrowed here rather than trusted.
        addresses = {entry[4][0] for entry in resolved}
        return sorted(address for address in addresses if isinstance(address, str))
