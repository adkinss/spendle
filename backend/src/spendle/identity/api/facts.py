"""What a response tells a client about a household and a member: `IDN-R02`, `IDN-R34`.

Both the setup route and the sign-in route answer with a member, and both answer the same way about
one: the facts of `IDN-R06`, with no password hash among them anywhere, and every instant written in
UTC so a client never has to guess a zone (`SPD-R05`).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from spendle.identity.application.acceptance import InvitePage
from spendle.identity.application.audit import AuditEntry
from spendle.identity.application.household_settings import TimeZonePreview
from spendle.identity.application.own_sessions import OwnSession
from spendle.identity.application.profile import OwnProfile
from spendle.identity.application.resets import ResetPage, ResetRequestAsSeen
from spendle.identity.domain.households import Household
from spendle.identity.domain.links import Invitation, InvitationState, ResetLink
from spendle.identity.domain.members import Member
from spendle.shared.domain.pagination import Page


class HouseholdFacts(BaseModel):
    """The household as the client is told about it.

    `sync_hour` is `SYN-R21`'s: the hour of the household's own day its daily sync runs at. It is
    here so the screen that draws it — the Connections screen, whose approved mock shows "Syncs
    every day at 06:00" — reads it rather than computing it, and so `SYN-R46`'s "the server's, not
    the screen's" is a fact about where the number comes from.
    """

    id: str
    name: str
    currency: str
    time_zone: str
    created_at: str
    sync_hour: int
    #: `OPS-R18`, `OPS-R32`: the hour of the household's own day its daily backup runs at.
    backup_hour: int
    #: `OPS-R38`, `OPS-R32`, `OPS-R35`: whether the household's logs carry the extra detail. It is
    #: answered to every member, so a Member can see that it is on even though only an Owner may
    #: change it.
    detailed_logging: bool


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
        sync_hour=household.sync_hour,
        backup_hour=household.backup_hour,
        detailed_logging=household.detailed_logging,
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


class AuditRecordFacts(BaseModel):
    """`IDN-R51`: one act of the trail, with the member behind it where there was one.

    The kind and the details are what the act wrote; the words a page shows — "Deactivated Casey
    Doyle" — are the screen's, which keeps an act's wording with the screen that renders it.
    """

    id: str
    kind: str
    at: str
    details: dict[str, object]
    member: MemberFacts | None


class AuditTrailFacts(BaseModel):
    """`IDN-R51`, `IDN-R53`, `OPS-R36`: one page of a household's acts, and the window it came from.

    The window and the total travel beside the rows, so a client draws its pager — "4 of 200
    records, page 1 of 10", as the approved `audit.html` does — without counting what it holds and
    without asking for a second page to find out whether there is one.
    """

    events: list[AuditRecordFacts]
    limit: int
    offset: int
    total: int
    has_more: bool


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
    """`IDN-R23`, `IDN-R29`, `IDN-R34`: who is signed in, and the token a later write must carry."""

    member: MemberFacts
    csrf_token: str


class ResetFacts(BaseModel):
    """`IDN-R27`: a reset link as a client is told about it. No token is among these."""

    id: str
    member_id: str
    created_by: str | None
    created_at: str
    expires_at: str
    used_at: str | None


class MadeResetFacts(BaseModel):
    """`IDN-R27`: a reset link, and the token of its link, which is shown exactly once."""

    reset: ResetFacts
    token: str


class ResetRequestFacts(BaseModel):
    """`IDN-R31`: a pending request, as the members screen shows it to an Owner."""

    id: str
    member_id: str
    login_name: str
    display_name: str
    requested_at: str


class ResetRequestsFacts(BaseModel):
    """`IDN-R31`: the requests no Owner has answered yet, oldest first."""

    requests: list[ResetRequestFacts]


class ResetPageFacts(BaseModel):
    """`IDN-R29`: what the new-password page is told: whose household, whose member, until when."""

    household_name: str
    display_name: str
    expires_at: str


class ResetAskFacts(BaseModel):
    """`IDN-R31`: the one answer an ask gets, whatever came of it.

    The sentence is the approved `sign-in.html`'s. It is the *same* sentence for a login name that
    exists, one that does not, one whose request was already pending, and one refused by the limit,
    which is the whole of what this route promises.
    """

    status: str
    message: str


class SessionsFacts(BaseModel):
    """`IDN-R43`: the sessions of the member asking, the one in use marked as such."""

    sessions: list[SessionFacts]


class WhatMovesFacts(BaseModel):
    """`OPS-R33`: one thing a display time zone change moves, as it is and as it would be."""

    label: str
    now: str
    then: str


class TimeZoneChangeFacts(BaseModel):
    """`OPS-R33`: the rows an Owner reads before confirming, and nothing that has been saved."""

    from_zone: str
    to_zone: str
    moves: list[WhatMovesFacts]


def time_zone_change_facts(preview: TimeZonePreview) -> TimeZoneChangeFacts:
    """`OPS-R33`: what a change would move, old value beside new, for the dialog to render."""
    return TimeZoneChangeFacts(
        from_zone=preview.from_zone,
        to_zone=preview.to_zone,
        moves=[
            WhatMovesFacts(label=move.label, now=move.now, then=move.then) for move in preview.moves
        ],
    )


def session_facts(held: OwnSession) -> SessionFacts:
    """`IDN-R43`: when a session was made, last used and expires, and whether it is this one."""
    return SessionFacts(
        id=held.session.id,
        created_at=instant(held.session.created_at),
        last_seen_at=instant(held.session.last_seen_at),
        expires_at=instant(held.session.expires_at),
        current=held.current,
    )


def audit_facts(entry: AuditEntry) -> AuditRecordFacts:
    """`IDN-R51`: the act, its details, its instant, and the member behind it as they stand now."""
    return AuditRecordFacts(
        id=entry.record.id,
        kind=entry.record.kind,
        at=instant(entry.record.at),
        details=dict(entry.record.details),
        member=None if entry.acting_member is None else member_facts(entry.acting_member),
    )


def the_trails_page_facts(page: Page[AuditEntry]) -> AuditTrailFacts:
    """`IDN-R51`, `OPS-R36`: one page of the trail, with the window and the total beside it."""
    return AuditTrailFacts(
        events=[audit_facts(one) for one in page.items],
        limit=page.limit,
        offset=page.offset,
        total=page.total,
        has_more=page.has_more,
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


def reset_facts(reset: ResetLink) -> ResetFacts:
    """`IDN-R27`: a reset link's facts, with the token it was shown with left behind."""
    return ResetFacts(
        id=reset.id,
        member_id=reset.member_id,
        created_by=reset.created_by,
        created_at=instant(reset.created_at),
        expires_at=instant(reset.expires_at),
        used_at=None if reset.used_at is None else instant(reset.used_at),
    )


def reset_request_facts(held: ResetRequestAsSeen) -> ResetRequestFacts:
    """`IDN-R31`: one pending request, naming the member an Owner would make a link for."""
    return ResetRequestFacts(
        id=held.request.id,
        member_id=held.member.id,
        login_name=held.member.login_name,
        display_name=held.member.display_name,
        requested_at=instant(held.request.requested_at),
    )


def reset_page_facts(page: ResetPage) -> ResetPageFacts:
    """`IDN-R29`: what a member at a reset link is told before they choose a password."""
    return ResetPageFacts(
        household_name=page.household_name,
        display_name=page.display_name,
        expires_at=instant(page.expires_at),
    )


def instant(value: datetime) -> str:
    """An instant as the client reads it: UTC, with the offset that says so (`SPD-R05`)."""
    return value.isoformat()
