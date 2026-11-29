"""The token a request that changes data must carry (`IDN-R41`), for setup's own write.

`IDN-R41` is written for a session's per-session token, and setup is the one request that changes
data before any session exists. It is served its own token by the page, and the submission must
bring it back, which is what a page on another origin cannot do.

The check is a double submit, and it is enough here for the reason the mechanism exists: the cookie
is `SameSite=Lax`, so a browser does not send it on a cross-site submission at all, and a script on
another origin cannot read the value to put it in the header. Nothing is stored and nothing is
compared against a row: the value that came back must simply be the value that left. The session
tokens of slice 1.5 are compared against their hashes in the database instead, because a session has
a row to compare with.
"""

from __future__ import annotations

import hmac

from spendle.identity.domain.errors import CrossSiteRefused

#: The header `IDN-R41` names: a request that changes data carries the session's own token here.
CSRF_HEADER = "X-CSRF-Token"


def require_matching_token(*, cookie: str | None, header: str | None) -> None:
    """Refuse the request unless the header repeats the cookie exactly (`IDN-R41`)."""
    if not cookie or not header or not hmac.compare_digest(cookie, header):
        raise CrossSiteRefused()
