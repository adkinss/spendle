"""A member's own sessions: seeing them, ending one, and ending all others (`IDN-R43`).

A session belongs to the member who signed in with it, so every read and every removal here is
scoped by the member of the request (`IDN-R49`): a session id that belongs to somebody else is
simply not there, which is what a 404 means and all it says.

The one session this refuses to end by id is the one making the request. `IDN-R36` is how a session
ends on purpose, and the approved `sessions.html` names the session being used rather than offering
a control for it, so ending it from the list is a mistake to answer plainly instead of a deletion to
perform. `IDN-R43`'s "all others" is the act for the member who wants to leave only this browser
signed in.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.identity.application.ports import Database
from spendle.identity.application.who_is_asking import Asking
from spendle.identity.domain.errors import CurrentSession, SessionNotFound
from spendle.identity.domain.sessions import Session


@dataclass(frozen=True)
class OwnSession:
    """One of a member's sessions, and whether it is the one asking (`IDN-R43`)."""

    session: Session
    current: bool


class ReadOwnSessions:
    """`IDN-R43`: the sessions this member is signed in on."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, asking: Asking) -> list[OwnSession]:
        """Every session of the member asking, the one in use marked as such."""
        async with self._database.repositories() as repositories:
            held = await repositories.sessions.all_for_member(asking.member.id)
        return [OwnSession(session=one, current=one.id == asking.session.id) for one in held]


class EndOwnSession:
    """`IDN-R43`: end one of this member's sessions, by id."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, asking: Asking, session_id: str) -> None:
        """Delete the row, or refuse because it is this session or is not one of theirs."""
        if session_id == asking.session.id:
            raise CurrentSession()

        async with self._database.repositories() as repositories:
            held = await repositories.sessions.all_for_member(asking.member.id)
            if not any(one.id == session_id for one in held):
                raise SessionNotFound()
            await repositories.sessions.remove(session_id)


class EndOtherSessions:
    """`IDN-R43`: end every session of this member except the one asking."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, asking: Asking) -> None:
        """Only this browser stays signed in."""
        async with self._database.repositories() as repositories:
            await repositories.sessions.remove_sessions(
                asking.member.id, except_id=asking.session.id
            )
