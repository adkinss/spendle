"""Which addresses Spendle will call (`SYN-R03`).

A claim address or an Access URL that resolves to a loopback, link-local, private, reserved,
multicast or unspecified address is refused, so a crafted setup token cannot make the server reach a
machine inside the household's network.

The rule is about the addresses a name *resolves to*, not about the text of the name: a name is
checked after resolution, and a name that resolves to a public address and a private one is refused
for the private one. Nothing here resolves anything — that is the adapter's, and it is the only I/O
in the path — so this module is a pure function of the addresses it is handed.
"""

from __future__ import annotations

import ipaddress
from collections.abc import Sequence
from urllib.parse import urlsplit

from spendle.sync.domain.errors import AddressNotPublic

LOOPBACK = "a loopback address"
LINK_LOCAL = "a link-local address"
PRIVATE = "a private address"
RESERVED = "a reserved address"
MULTICAST = "a multicast address"
UNSPECIFIED = "the unspecified address"


def problem_with(address: str) -> str | None:
    """What is wrong with this address, or `None` when it is one Spendle may call.

    The kinds are named in the order a member would recognise them, and `is_private` is read last
    because it is the widest of them: in the standard library it also covers a loopback, a
    link-local and a reserved address, and each of those has its own word here.
    """
    parsed = ipaddress.ip_address(address)
    if parsed.is_unspecified:
        return UNSPECIFIED
    if parsed.is_loopback:
        return LOOPBACK
    if parsed.is_link_local:
        return LINK_LOCAL
    if parsed.is_multicast:
        return MULTICAST
    if parsed.is_reserved:
        return RESERVED
    if parsed.is_private:
        return PRIVATE
    return None


def check_public(host: str, addresses: Sequence[str]) -> None:
    """Refuse the first address in `addresses` that Spendle may not call (`SYN-R03`).

    Every address a name resolved to is checked rather than the first of them, because a name that
    answers with a public address and a private one is a name that can be made to reach the private
    one.
    """
    for address in addresses:
        problem = problem_with(address)
        if problem is not None:
            raise AddressNotPublic(host=host, address=address, problem=problem)


def redacted(address: str) -> str:
    """`SYN-R11`, `SPD-R30`: an address as it may be written down — its host and port, and no more.

    Everything that could be used to call the bank is dropped: the Basic-Auth credentials an Access
    URL carries, the path, which often holds a one-time token, and the query. A URL written to a
    response, a log line, an error message or an audit record goes through here, so the credential
    cannot reach one by being quoted.

    It answers whatever it is handed, a value that is not a URL at all and a port `urlsplit` cannot
    read included. The rule is about what may be written rather than about what can be parsed, so an
    address that cannot be read in full is still written as its host and nothing else, instead of
    raising in the middle of writing a refusal.
    """
    parsed = urlsplit(address)
    host = parsed.hostname
    if not host:
        return ""
    try:
        port = parsed.port
    except ValueError:
        return host
    return f"{host}:{port}" if port else host
