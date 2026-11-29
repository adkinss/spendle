"""Invitations and reset links: `IDN-R19` to `IDN-R21`, `IDN-R25`, `IDN-R27`, `IDN-R28`, `IDN-R30`.

An invitation lives seven days and a reset link one hour. Both are judged against a half-open
window: a link works to the instant before it expires and is refused from that instant on, so the
edge is the same wherever it is tested.

Every refusal here is the same `LinkRefused`, which takes no argument at all. That is what makes
`IDN-R24` true by construction: an unknown token, an expired one, a revoked one, an already used one
and a full household all produce one sentence, and no caller can tell them apart.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum

from spendle.identity.domain.errors import LinkRefused
from spendle.identity.domain.members import MAX_MEMBERS, check_invitation_role
from spendle.shared.domain.errors import Conflict
from spendle.shared.domain.viewer import Role

INVITATION_LIFETIME = timedelta(days=7)
RESET_LIFETIME = timedelta(hours=1)


class InvitationState(StrEnum):
    """`IDN-R20`: the four states an invitation is in."""

    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


@dataclass(frozen=True)
class Invitation:
    """`IDN-R20`: the facts of an invitation and a hash of its token, never the token itself."""

    id: str
    household_id: str
    role: Role
    created_by: str
    created_at: datetime
    expires_at: datetime
    token_hash: str
    state: InvitationState
    accepted_at: datetime | None


@dataclass(frozen=True)
class ResetLink:
    """`IDN-R27`: the facts of a reset link and a hash of its token, never the token itself."""

    id: str
    household_id: str
    member_id: str
    created_by: str
    created_at: datetime
    expires_at: datetime
    token_hash: str
    used_at: datetime | None


def new_invitation(
    *,
    id: str,
    household_id: str,
    role: Role,
    created_by: str,
    token_hash: str,
    now: datetime,
) -> Invitation:
    """`IDN-R19`, `IDN-R21`, `IDN-R26`: an Owner's invitation, pending for seven days."""
    return Invitation(
        id=id,
        household_id=household_id,
        role=check_invitation_role(role),
        created_by=created_by,
        created_at=now,
        expires_at=now + INVITATION_LIFETIME,
        token_hash=token_hash,
        state=InvitationState.PENDING,
        accepted_at=None,
    )


def invitation_state(invitation: Invitation, now: datetime) -> InvitationState:
    """`IDN-R21`: a pending invitation that has reached its expiry reads as expired."""
    if invitation.state is InvitationState.PENDING and now >= invitation.expires_at:
        return InvitationState.EXPIRED
    return invitation.state


def accept_invitation(invitation: Invitation, *, now: datetime, member_count: int) -> Invitation:
    """`IDN-R23`, `IDN-R25`: accept a live invitation, if the household still has room."""
    if invitation_state(invitation, now) is not InvitationState.PENDING:
        raise LinkRefused()
    if member_count >= MAX_MEMBERS:
        raise LinkRefused()
    return replace(invitation, state=InvitationState.ACCEPTED, accepted_at=now)


def revoke_invitation(invitation: Invitation, *, now: datetime) -> Invitation:
    """`IDN-R21`: an Owner revokes a pending invitation, and its link stops working at once."""
    state = invitation_state(invitation, now)
    if state is not InvitationState.PENDING:
        raise Conflict(f"an invitation that is {state.value} cannot be revoked")
    return replace(invitation, state=InvitationState.REVOKED)


def new_reset_link(
    *,
    id: str,
    household_id: str,
    member_id: str,
    created_by: str,
    token_hash: str,
    now: datetime,
) -> ResetLink:
    """`IDN-R27`, `IDN-R28`: an Owner's reset link for a member, good for one hour and one use."""
    return ResetLink(
        id=id,
        household_id=household_id,
        member_id=member_id,
        created_by=created_by,
        created_at=now,
        expires_at=now + RESET_LIFETIME,
        token_hash=token_hash,
        used_at=None,
    )


def use_reset_link(link: ResetLink, *, now: datetime) -> ResetLink:
    """`IDN-R29`, `IDN-R30`: use a live link once; a second use, or a late one, is refused."""
    if link.used_at is not None or now >= link.expires_at:
        raise LinkRefused()
    return replace(link, used_at=now)
