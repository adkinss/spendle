"""What a response tells a client about a household and a member: `IDN-R02`, `IDN-R34`.

Both the setup route and the sign-in route answer with a member, and both answer the same way about
one: the facts of `IDN-R06`, with no password hash among them anywhere, and every instant written in
UTC so a client never has to guess a zone (`SPD-R05`).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from spendle.identity.application.acceptance import InvitePage
from spendle.identity.application.own_sessions import OwnSession
from spendle.identity.application.profile import OwnProfile
from spendle.identity.domain.households import Household
from spendle.identity.domain.links import Invitation, InvitationState
from spendle.identity.domain.members import Member


class HouseholdFacts(BaseModel):
    """The household as the client is told about it."""

    id: str
    name: str
    currency: str
    time_zone: str
    created_at: str


class MemberFacts(BaseModel):
    """The member as the client is told about it. The password hash is not among these."""

    id: str
    login_name: str
    display_name: str
    role: str
    status: str
    created_at: str


def household_facts(household: Household) -> HouseholdFacts:
    """`IDN-R06`: the household's own facts, with its instant in UTC."""
    return HouseholdFacts(
        id=household.id,
        name=household.name,
        currency=household.currency,
        time_zone=household.time_zone,
        created_at=instant(household.created_at),
    )


def member_facts(member: Member) -> MemberFacts:
    """`IDN-R06`: the member's facts, and nothing about their password (`IDN-R17`)."""
    return MemberFacts(
        id=member.id,
        login_name=member.login_name,
        display_name=member.display_name,
        role=member.role.value,
        status=member.status.value,
        created_at=instant(member.created_at),
    )


class ViewerFacts(BaseModel):
    """`IDN-R48`: the identity a request carries — the household, the member and the zone."""

    household: HouseholdFacts
    member: MemberFacts
    time_zone: str


class SessionFacts(BaseModel):
    """`IDN-R43`: one session of the member's own, and whether it is the one asking."""

    id: str
    created_at: str
    last_seen_at: str
    expires_at: str
    current: bool


class MembersFacts(BaseModel):
    """`IDN-S08`: the member list, deactivated members included (`IDN-R47`)."""

    members: list[MemberFacts]


class InvitationFacts(BaseModel):
    """`IDN-R20`: an invitation as a client is told about it. No token is among these."""

    id: str
    role: str
    state: str
    created_by: str
    created_at: str
    expires_at: str


class InvitationsFacts(BaseModel):
    """`IDN-R20`, `IDN-R22`: the invitations of the household, each with its state as it stands."""

    invitations: list[InvitationFacts]


class MadeInvitationFacts(BaseModel):
    """`IDN-R19`: an invitation, and the token of its link, which is shown exactly once."""

    invitation: InvitationFacts
    token: str


class InvitePageFacts(BaseModel):
    """`IDN-R23`: what the accept page is told: whose household, which role, and until when."""

    household_name: str
    role: str
    expires_at: str


class SignedInFacts(BaseModel):
    """`IDN-R23`, `IDN-R34`: who is signed in, and the token a later write must carry."""

    member: MemberFacts
    csrf_token: str


class SessionsFacts(BaseModel):
    """`IDN-R43`: the sessions of the member asking, the one in use marked as such."""

    sessions: list[SessionFacts]


def session_facts(held: OwnSession) -> SessionFacts:
    """`IDN-R43`: when a session was made, last used and expires, and whether it is this one."""
    return SessionFacts(
        id=held.session.id,
        created_at=instant(held.session.created_at),
        last_seen_at=instant(held.session.last_seen_at),
        expires_at=instant(held.session.expires_at),
        current=held.current,
    )


def viewer_facts(profile: OwnProfile) -> ViewerFacts:
    """`IDN-R48`: everything a client needs to know who it is signed in as."""
    return ViewerFacts(
        household=household_facts(profile.household),
        member=member_facts(profile.member),
        time_zone=profile.time_zone,
    )


def invitation_facts(
    invitation: Invitation, *, state: InvitationState | None = None
) -> InvitationFacts:
    """`IDN-R20`: the invitation's facts and its state, with the clock's reading where it differs.

    The state a row keeps is what an act wrote; an invitation that has reached its expiry still
    reads `PENDING` there and is `EXPIRED` by the clock (`IDN-R21`), so a list passes the reading
    in.
    """
    return InvitationFacts(
        id=invitation.id,
        role=invitation.role.value,
        state=(invitation.state if state is None else state).value,
        created_by=invitation.created_by,
        created_at=instant(invitation.created_at),
        expires_at=instant(invitation.expires_at),
    )


def invite_page_facts(page: InvitePage) -> InvitePageFacts:
    """`IDN-R23`: what a stranger at a link is told before they fill the form in."""
    return InvitePageFacts(
        household_name=page.household_name,
        role=page.role.value,
        expires_at=instant(page.expires_at),
    )


def instant(value: datetime) -> str:
    """An instant as the client reads it: UTC, with the offset that says so (`SPD-R05`)."""
    return value.isoformat()
