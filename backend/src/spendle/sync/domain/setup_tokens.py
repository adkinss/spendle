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

from spendle.sync.domain.addresses import redacted
from spendle.sync.domain.errors import InvalidClaimAddress, SetupTokenUnreadable

HTTPS = "https"

#: `SYN-R02`: the four ways a pasted address can be one Spendle will not call, each the clause
#: `InvalidClaimAddress` joins into its sentence. They are constants rather than arguments written
#: at each refusal because a literal handed to an error class *is* read as a message by
#: `backend/tests/unit/test_plain_messages.py`, and a clause is not a sentence.
ISNT_HTTPS = "isn't https"
NAMES_NO_HOST = "names no host"
PORT_IS_NOT_A_NUMBER = "has a port that isn't a number"
PORT_IS_OUTSIDE_THE_RANGE = "has a port outside 1 to 65535"


def claim_address_of(token: str) -> str:
    """`SYN-R02`: the one claim address a pasted setup token names.

    A paste arrives with the whitespace a copy leaves around it, so the token is stripped before it
    is read; what is inside it is read exactly, with `validate` on, so a value that is not Base64 is
    a refusal rather than something quietly skipped over. Anything that is not Base64 of an `https`
    address with a host and a usable port is refused here, and refused before the client is called:
    a token that names nothing is not a call that failed, it is a call that was never made.

    The address a refusal carries is the redacted one (`SYN-R11`): a token that decodes to an
    address Spendle will not claim is still a token, and what it decoded to may hold credentials
    and the Bridge's one-time token in its path, so the refusal says which host it was about.
    """
    text = _decoded(token.strip())
    shown = redacted(text)
    parsed = urlsplit(text)
    if parsed.scheme != HTTPS:
        raise InvalidClaimAddress(shown, ISNT_HTTPS)
    if not parsed.hostname:
        raise InvalidClaimAddress(shown, NAMES_NO_HOST)
    try:
        port = parsed.port
    except ValueError as refusal:
        raise InvalidClaimAddress(shown, PORT_IS_NOT_A_NUMBER) from refusal
    if port is not None and not 1 <= port <= 65535:
        raise InvalidClaimAddress(shown, PORT_IS_OUTSIDE_THE_RANGE)
    return text


def _decoded(token: str) -> str:
    """The text a Base64 token carries, or the refusal that it carries none (`SYN-R02`)."""
    try:
        written = base64.b64decode(token, validate=True)
    except (binascii.Error, ValueError) as refusal:
        raise SetupTokenUnreadable("This is not a setup token.") from refusal
    try:
        text = written.decode("utf-8")
    except UnicodeDecodeError as refusal:
        raise SetupTokenUnreadable("This setup token isn't text.") from refusal
    if not text.strip():
        raise SetupTokenUnreadable("This setup token is empty.")
    return text.strip()
