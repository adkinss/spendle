"""Signing out: `IDN-R36`, `IDN-R40` and `IDN-R41`.

Signing out ends the session the request arrived with, and asking twice is safe: the first call
deletes the row, so the second finds nothing and is answered the same way — which is what
`IDN-R36` means by "safe to repeat", and why a browser holding a stale token is not told off.

A session that has ended of its own accord is a different thing. It is still stored, so using it is
refused (`IDN-R40`), and that refusal is what a later screen needs: the client's answer is to send
the member back to sign in. A request that does not carry the session's own token is refused before
anything is deleted (`IDN-R41`), and an ended session is refused before that, so no stale token can
be used to find out whether a session is still alive.
"""

from __future__ import annotations

from spendle.identity.application.ports import Database
from spendle.identity.domain.sessions import require_live, require_the_session_token
from spendle.identity.domain.tokens import token_hash
from spendle.shared.domain.clock import Clock


class SignOut:
    """`IDN-R36`: end the session this browser holds, once or twice, and be safe both times."""

    def __init__(self, *, database: Database, clock: Clock, secret: bytes) -> None:
        self._database = database
        self._clock = clock
        self._secret = secret

    async def __call__(self, *, session_token: str | None, csrf_token: str | None) -> None:
        """End the session, or do nothing at all when the browser holds no session."""
        if not session_token:
            return
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            session = await repositories.sessions.find_by_token_hash(
                token_hash(session_token, key=self._secret)
            )
            if session is None:
                return
            require_live(session, now)
            require_the_session_token(session, csrf_token=csrf_token, key=self._secret)
            await repositories.sessions.remove(session.id)
