"""The setup token, and the claim address it names (`SYN-R02`).

A member copies a Base64 value from the SimpleFIN Bridge and pastes it into Spendle. It is the only
thing that names a claim address, so the decoding happens here, before anything is sent anywhere: a
paste that cannot be read, and a paste that decodes to an address Spendle will not claim, are both
refused with a sentence the form can show.

`SYN-R05` is the other half of this module's subject: the token is read here, sent to the address it
names and nowhere else, and never written down (`SYN-R11`).
"""

from __future__ import annotations

import base64
import binascii
from urllib.parse import urlsplit

from spendle.sync.domain.errors import InvalidClaimAddress, SetupTokenUnreadable

HTTPS = "https"


def claim_address_of(token: str) -> str:
    """`SYN-R02`: the one claim address a pasted setup token names.

    A paste arrives with the whitespace a copy leaves around it, so the token is stripped before it
    is read; what is inside it is read exactly, with `validate` on, so a value that is not Base64 is
    a refusal rather than something quietly skipped over. Anything that is not Base64 of an `https`
    address with a host and a usable port is refused here, and refused before the client is called:
    a token that names nothing is not a call that failed, it is a call that was never made.
    """
    text = _decoded(token.strip())
    parsed = urlsplit(text)
    if parsed.scheme != HTTPS:
        raise InvalidClaimAddress(text, "is not an https address")
    if not parsed.hostname:
        raise InvalidClaimAddress(text, "has no host")
    try:
        port = parsed.port
    except ValueError as refusal:
        raise InvalidClaimAddress(text, "has a port that is not a number") from refusal
    if port is not None and not 1 <= port <= 65535:
        raise InvalidClaimAddress(text, "has a port outside 1 to 65535")
    return text


def _decoded(token: str) -> str:
    """The text a Base64 token carries, or the refusal that it carries none (`SYN-R02`)."""
    try:
        written = base64.b64decode(token, validate=True)
    except (binascii.Error, ValueError) as refusal:
        raise SetupTokenUnreadable("it is not Base64") from refusal
    try:
        text = written.decode("utf-8")
    except UnicodeDecodeError as refusal:
        raise SetupTokenUnreadable("it does not decode to text") from refusal
    if not text.strip():
        raise SetupTokenUnreadable("it decodes to nothing")
    return text.strip()
