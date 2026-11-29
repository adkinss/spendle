"""Who is asking: the viewer identity every request is resolved to (`IDN-R48`, `IDN-R40` to `R42`).

`IDN-R48` says every request is resolved to a viewer identity before it reaches any code that reads
money data — the household, the member, the role and the member's time zone — and this is that
resolution, in one place, so no route finds it for itself and no two routes can disagree about what
a usable session is.

The checks happen in the order the requirements put them:

1. a request that carries no session, or a token that belongs to no stored session, has no identity
   at all, so it is refused as an ended session (`IDN-R40`): the client's answer to both is the
   same, which is to send the member back to sign in;
2. a session that has run out of time is refused the same way (`IDN-R40`);
3. a session whose member has been deactivated is refused at once (`IDN-R42`);
4. a request that changes data must carry the session's own token, or it is refused before anything
   is written (`IDN-R41`);
5. only a use that got this far is recorded: it moves the last-seen instant, and never the total
   lifetime the row was made with (`IDN-R40`).

Every refusal is raised inside the transaction, so a refused request does not record a use; the use
that succeeds is committed along with it.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.identity.application.ports import Database
from spendle.identity.domain.errors import SessionExpired
from spendle.identity.domain.households import Household
from spendle.identity.domain.members import Member, display_time_zone
from spendle.identity.domain.sessions import (
    Session,
    require_live,
    require_the_session_token,
)
from spendle.identity.domain.tokens import token_hash
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.viewer import Viewer


@dataclass(frozen=True)
class Asking:
    """What a request turned out to be: the household, the member, the session, and the viewer.

    The viewer is the four facts `IDN-R48` names, with the member's own display zone already
    resolved against the household's, so a route that reads money data never has to look one up.
    """

    household: Household
    member: Member
    session: Session
    viewer: Viewer


class WhoIsAsking:
    """`IDN-R48`: resolve a request's session, or refuse it before any use case sees it."""

    def __init__(self, *, database: Database, clock: Clock, secret: bytes) -> None:
        self._database = database
        self._clock = clock
        self._secret = secret

    async def __call__(
        self,
        *,
        session_token: str | None,
        csrf_token: str | None = None,
        writes: bool = False,
    ) -> Asking:
        """The identity behind this request, or `SessionExpired` (`IDN-R40`, `IDN-R41`, `IDN-R42`).

        `writes` says whether this request changes data, which is what decides whether the
        per-session token of `IDN-R41` is required.
        """
        now = self._clock.now()
        if session_token is None:
            raise SessionExpired()

        async with self._database.repositories() as repositories:
            session = await repositories.sessions.find_by_token_hash(
                token_hash(session_token, key=self._secret)
            )
            if session is None:
                raise SessionExpired()
            require_live(session, now)
            member = await repositories.members.find_by_id(session.member_id)
            if member is None or not member.is_active:
                raise SessionExpired()
            household = await repositories.households.the_one()
            if household is None or household.id != session.household_id:
                # Unreachable behind the gate of `IDN-R01`, and honest if it is ever reached.
                raise SessionExpired()
            if writes:
                require_the_session_token(session, csrf_token=csrf_token, key=self._secret)
            zone = await repositories.members.own_time_zone(member.id)
            await repositories.sessions.touch(session.id, at=now)

        return Asking(
            household=household,
            member=member,
            session=session,
            viewer=Viewer(
                household_id=household.id,
                member_id=member.id,
                role=member.role,
                time_zone=display_time_zone(zone, household_zone=household.time_zone),
            ),
        )
