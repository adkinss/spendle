"""Invitations and reset links: `IDN-R19` to `IDN-R21`, `IDN-R25`, `IDN-R27` to `IDN-R31`.

An invitation lives seven days and a reset link one hour. Both are judged against a half-open
window: a link works to the instant before it expires and is refused from that instant on, so the
edge is the same wherever it is tested.

Every refusal here is the same `LinkRefused`, which takes no argument at all. That is what makes
`IDN-R24` true by construction: an unknown token, an expired one, a revoked one, an already used one
and a full household all produce one sentence, and no caller can tell them apart.

`IDN-R31` adds two records that are not links. An *ask* is one request for a reset, counted per
client address inside an hour — a counter, holding no member, so the count cannot answer whether a
login name exists. A *request* is what an Owner acts on: one per member, pending until an Owner
turns it into a link. The window *is* the limit for the asks, exactly as it is for `IDN-R35`'s
failures, so nothing is deleted and a fourth ask is refused by arithmetic alone.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum

from spendle.identity.domain.errors import LinkRefused
from spendle.identity.domain.members import MAX_MEMBERS, check_invitation_role
from spendle.shared.domain.errors import Conflict
from spendle.shared.domain.viewer import Role

INVITATION_LIFETIME = timedelta(days=7)
RESET_LIFETIME = timedelta(hours=1)
#: `IDN-R31`: how many asks one client address may make, and the span they are counted inside.
MAX_ASKS = 3
ASK_WINDOW = timedelta(hours=1)


class InvitationState(StrEnum):
    """`IDN-R20`: the four states an invitation is in."""

    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


#: `IDN-R20`, `IDN-R21`: what revoking an invitation that is not pending is refused with, in the
#: words section 5.4 of the plain-words amendment names each state by — *waiting*, *accepted*,
#: *revoked*, *expired* — rather than the state's own code. `PENDING` is here because a mapping with
#: a hole in it is a lookup that can raise where nobody tested it; `revoke_invitation` refuses the
#: four other states, and a pending invitation is the one it can revoke.
INVITATION_STATE_REFUSALS: Mapping[InvitationState, str] = {
    InvitationState.PENDING: "This invitation is still waiting, so there is nothing to revoke.",
    InvitationState.ACCEPTED: "This invitation has already been accepted.",
    InvitationState.REVOKED: "This invitation has already been revoked.",
    InvitationState.EXPIRED: "This invitation has expired.",
}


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
    created_by: str | None
    created_at: datetime
    expires_at: datetime
    token_hash: str
    used_at: datetime | None


@dataclass(frozen=True)
class ResetAsk:
    """`IDN-R31`: one ask for a reset, from one client address at one instant.

    Nothing else. It names no member on purpose: this is the count the limit is taken from, and a
    count that named the member would answer the question the identical answer is written not to
    answer.
    """

    id: str
    client_address: str
    at: datetime


@dataclass(frozen=True)
class ResetRequest:
    """`IDN-R31`: the pending ask an Owner acts on, which belongs to one member.

    A request is made by an ask that named a member of the household, and it is pending until an
    Owner turns it into a link: `fulfilled_at` is that instant, and it is what takes the request off
    the Owner's screen.
    """

    id: str
    household_id: str
    member_id: str
    requested_at: datetime
    fulfilled_at: datetime | None

    @property
    def is_pending(self) -> bool:
        """Whether an Owner still has to answer it (`IDN-R31`)."""
        return self.fulfilled_at is None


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
    """`IDN-R21`: an Owner revokes a pending invitation, and its link stops working at once.

    An invitation that is not pending is refused with the state it is in, in words rather than as a
    code (`INVITATION_STATE_REFUSALS`): an Owner reading *This invitation has expired.* can act on
    it, and one reading `EXPIRED` cannot.
    """
    state = invitation_state(invitation, now)
    if state is not InvitationState.PENDING:
        raise Conflict(INVITATION_STATE_REFUSALS[state])
    return replace(invitation, state=InvitationState.REVOKED)


def new_reset_link(
    *,
    id: str,
    household_id: str,
    member_id: str,
    created_by: str | None,
    token_hash: str,
    now: datetime,
) -> ResetLink:
    """`IDN-R27`, `IDN-R28`: a reset link for a member, good for one hour and one use.

    `created_by` is `None` for the link `IDN-R32`'s recovery command prints, because that command
    has no session and no member behind it; an Owner's link names the Owner who made it.
    """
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
    require_a_live_link(link, now=now)
    return replace(link, used_at=now)


def require_a_live_link(link: ResetLink, *, now: datetime) -> None:
    """`IDN-R28`, `IDN-R30`: whether this link is still live, or `LinkRefused`.

    Reading a link and using one ask the same question, so they ask it in the same place: a link is
    live until the instant it expires and until the one use it is allowed, and the page at its
    address refuses exactly what the form refuses.
    """
    if link.used_at is not None or now >= link.expires_at:
        raise LinkRefused()


def new_ask(*, id: str, client_address: str, now: datetime) -> ResetAsk:
    """`IDN-R31`: one ask, as the route that answers it writes it, whatever the login name was."""
    return ResetAsk(id=id, client_address=client_address, at=now)


def over_the_ask_limit(asks: Sequence[ResetAsk], *, client_address: str, now: datetime) -> bool:
    """`IDN-R31`: whether this address has asked three times inside the hour, refusing a fourth.

    The asks handed in are the ones the repository read back for this address; the window is applied
    here, so an ask exactly an hour old has left it and stops counting, to the second.
    """
    inside = [
        ask for ask in asks if ask.client_address == client_address and now - ask.at < ASK_WINDOW
    ]
    return len(inside) >= MAX_ASKS


def new_reset_request(*, id: str, household_id: str, member_id: str, now: datetime) -> ResetRequest:
    """`IDN-R31`: the pending request an ask makes when it names a member of the household."""
    return ResetRequest(
        id=id,
        household_id=household_id,
        member_id=member_id,
        requested_at=now,
        fulfilled_at=None,
    )


def fulfil_reset_request(request: ResetRequest, *, now: datetime) -> ResetRequest:
    """`IDN-R31`: an Owner answers a pending request with a link, and answers it once."""
    if not request.is_pending:
        raise Conflict("That request has already been answered.")
    return replace(request, fulfilled_at=now)
