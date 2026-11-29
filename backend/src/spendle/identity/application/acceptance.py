"""Following a link: `IDN-R23` to `IDN-R26`, and the session the acceptance makes.

The receiver's side, and the only pair of routes in the identity area that answers to somebody with
no session at all. `IDN-R24` is the whole shape of the first route: an unknown token, an expired
one, a revoked one and an already used one produce one refusal, in one sentence, with nothing in the
answer saying which it was, and the second route refuses through the same `LinkRefused`.

`IDN-R23` asks for the member, the acceptance and the sign-in in one transaction, so this is one
`repositories()` block: the member is written, the invitation is marked `ACCEPTED` with the instant,
and the session of `IDN-R38` is handed back; a failure anywhere in the three leaves none of them
behind. The member's role is the invitation's (`IDN-R26`), and the form is checked with the same
name and password rules setup uses (`IDN-R14` to `IDN-R16`), so a link cannot make a member that
setup itself would have refused.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from spendle.identity.application.ports import Database, PasswordHasher
from spendle.identity.application.signed_in import SignedIn, start_session
from spendle.identity.domain.credentials import (
    LOGIN_NAME_TAKEN_PROBLEM,
    check_display_name,
    check_login_name,
    check_password,
    login_key,
)
from spendle.identity.domain.errors import InvalidLoginName, LinkRefused
from spendle.identity.domain.links import InvitationState, accept_invitation, invitation_state
from spendle.identity.domain.members import new_invitation_member
from spendle.identity.domain.tokens import token_hash
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Role

#: `IDN-R51`: the act an accepted invitation writes to the audit trail.
INVITATION_ACCEPTED_KIND = "invitation_accepted"


@dataclass(frozen=True)
class InvitePage:
    """`IDN-R23`: what the accept page is shown before the form is filled in."""

    household_name: str
    role: Role
    expires_at: datetime


@dataclass(frozen=True)
class JoinRequest:
    """What the accept form submits: `IDN-R23`'s three facts and nothing else."""

    login_name: str
    display_name: str
    password: str


class ReadInvitationLink:
    """`IDN-R21`, `IDN-R24`: the page at a link's address, or the one refusal for any dead link."""

    def __init__(self, *, database: Database, clock: Clock, secret: bytes) -> None:
        self._database = database
        self._clock = clock
        self._secret = secret

    async def __call__(self, invite_token: str) -> InvitePage:
        """Whose household, which role and until when, or `LinkRefused`."""
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            household = await repositories.households.the_one()
            invitation = await repositories.invitations.find_by_token_hash(
                token_hash(invite_token, key=self._secret)
            )
            if (
                household is None
                or invitation is None
                or invitation.household_id != household.id
                or invitation_state(invitation, now) is not InvitationState.PENDING
            ):
                raise LinkRefused()
        return InvitePage(
            household_name=household.name,
            role=invitation.role,
            expires_at=invitation.expires_at,
        )


class AcceptInvitation:
    """`IDN-R23` to `IDN-R26`: the member, the acceptance and the session, in one transaction."""

    def __init__(
        self, *, database: Database, hasher: PasswordHasher, clock: Clock, secret: bytes
    ) -> None:
        self._database = database
        self._hasher = hasher
        self._clock = clock
        self._secret = secret

    async def __call__(self, invite_token: str, request: JoinRequest) -> SignedIn:
        """The new member, signed in, or the refusal that says why the link made nobody."""
        login_name = check_login_name(request.login_name)
        display_name = check_display_name(request.display_name)
        password = check_password(
            request.password, login_name=login_name, display_name=display_name
        )
        name = login_key(login_name)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            household = await repositories.households.the_one()
            invitation = await repositories.invitations.find_by_token_hash(
                token_hash(invite_token, key=self._secret)
            )
            if household is None or invitation is None or invitation.household_id != household.id:
                raise LinkRefused()
            members = await repositories.members.all_in(household.id)
            # `IDN-R21`, `IDN-R25`: a link past its seven days, one already used, one revoked, and
            # one whose household has filled up are the one refusal the rule asks to be exact.
            accepted = accept_invitation(invitation, now=now, member_count=len(members))
            # `IDN-R14`: the house compares login names without regard to case, so the check is made
            # against the key rather than the name, and it is a form refusal rather than a link one.
            taken = await repositories.members.find_by_login_key(
                household_id=household.id, login_key=name
            )
            if taken is not None:
                raise InvalidLoginName(LOGIN_NAME_TAKEN_PROBLEM)
            member = new_invitation_member(
                id=new_id(self._clock),
                household_id=household.id,
                login_name=login_name,
                display_name=display_name,
                password_hash=self._hasher.hash(password),
                role=accepted.role,
                now=now,
            )
            await repositories.members.add(member)
            await repositories.invitations.mark_accepted(accepted.id, at=now)
            return await start_session(
                repositories,
                clock=self._clock,
                secret=self._secret,
                household=household,
                member=member,
                now=now,
                kind=INVITATION_ACCEPTED_KIND,
                details={"login_name": member.login_name},
            )
