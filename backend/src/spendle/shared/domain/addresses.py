"""Which addresses Spendle may call, and what kind of address one is (`SYN-R03`, `LLM-R07`).

Two areas ask about an address, and they ask it the other way round. A bank connection refuses an
address that is **not** public (`SYN-R03`): a crafted setup token must not make the server reach a
machine inside the household's network. The narration provider accepts a plain `http` address only
when it **is** one of those (`LLM-R07`): a local model runs on the household's own network, and a
public service may not be reached in the clear.

Both rules are about the same kinds of address, so the kinds are named once, here, and each area's
rule is its own: `spendle.sync.domain.addresses.check_public` refuses any address this file names a
problem with, and `spendle.narration.domain.settings.check_base_url_is_local` refuses a plain-`http`
address whose host resolves to one this file does not call local. What the kind *means* is the
standard library's answer, not ours, and `is_private` is read last because it is the widest of them:
it also covers a loopback, a link-local and a reserved address, and each of those has its own word.

Nothing here resolves anything — that is the adapter's, and it is the only I/O in either path — so
every function is a pure function of the addresses it is handed.
"""

from __future__ import annotations

import ipaddress

LOOPBACK = "a loopback address"
LINK_LOCAL = "a link-local address"
PRIVATE = "a private address"
RESERVED = "a reserved address"
MULTICAST = "a multicast address"
UNSPECIFIED = "the unspecified address"


def problem_with(address: str) -> str | None:
    """What is wrong with this address, or `None` when it is a public one.

    The kinds are named in the order a member would recognise them, and `is_private` is read last
    because it is the widest of them (see this module's docstring).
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


def is_local(address: str) -> bool:
    """`LLM-R07`: whether this is an address on the household's own network.

    A loopback address, a link-local one and a private-network one are the three a local model is
    reached at, and they are exactly the three the requirement names as the ones a plain-`http`
    address may be. A name is judged after resolution, like every other address here.
    """
    parsed = ipaddress.ip_address(address)
    return parsed.is_loopback or parsed.is_link_local or parsed.is_private
