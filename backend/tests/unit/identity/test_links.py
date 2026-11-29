"""Invitations and reset links: `IDN-R19` to `IDN-R21`, `IDN-R25`, `IDN-R27`, `IDN-R28`, `IDN-R30`.

The clock is pinned with `FixedClock`, so "seven days" and "one hour" are measured at their edges: a
link works at the instant before it expires and is refused from that instant on.

`LinkRefused` takes no argument, so every cause of a refused link gives one identical sentence and
no caller can reveal whether a token was unknown, expired, revoked or already used (`IDN-R24`).
"""

from __future__ import annotations

from dataclasses import fields
from datetime import timedelta

import pytest

from spendle.identity.domain.errors import InvitationRole, LinkRefused
from spendle.identity.domain.links import (
    INVITATION_LIFETIME,
    RESET_LIFETIME,
    Invitation,
    InvitationState,
    ResetLink,
    accept_invitation,
    invitation_state,
    new_invitation,
    new_reset_link,
    revoke_invitation,
    use_reset_link,
)
from spendle.shared.domain.errors import Conflict
from spendle.shared.domain.viewer import Role
from tests.support.fixed_clock import FixedClock

HOUSEHOLD_ID = "household-1"
OWNER_ID = "member-sam"
ALEX_ID = "member-alex"
INVITE_HASH = "b6f1c0e5a9d4f7b2c8e1a0d3f6b9c2e5a8d1f4b7c0e3a6d9f2b5c8e1a4d7f0b3"
RESET_HASH = "0d9c2f5a8b1e4d7c0f3a6b9e2d5c8f1a4b7e0d3c6f9a2b5e8d1c4f7a0b3e6d9"


CLOCK = FixedClock.at(2026, 11, 15, 15)
MICROSECOND = timedelta(microseconds=1)


def an_invitation(*, role: Role = Role.MEMBER) -> Invitation:
    """An invitation as an Owner's act creates it, at a pinned instant."""
    return new_invitation(
        id="invite-1",
        household_id=HOUSEHOLD_ID,
        role=role,
        created_by=OWNER_ID,
        token_hash=INVITE_HASH,
        now=CLOCK.now(),
    )


def a_reset_link() -> ResetLink:
    """A reset link as an Owner's act creates it, at a pinned instant."""
    return new_reset_link(
        id="reset-1",
        household_id=HOUSEHOLD_ID,
        member_id=ALEX_ID,
        created_by=OWNER_ID,
        token_hash=RESET_HASH,
        now=CLOCK.now(),
    )


def test_IDN_R19_an_invitation_carries_its_role_and_expires_in_seven_days() -> None:
    """`IDN-R19`: an Owner invites someone as a Member or a Viewer, and the link lives a week."""
    invitation = an_invitation(role=Role.VIEWER)
    assert invitation.role is Role.VIEWER
    assert invitation.created_by == OWNER_ID
    assert invitation.state is InvitationState.PENDING
    assert invitation.accepted_at is None
    assert invitation.expires_at == CLOCK.now() + INVITATION_LIFETIME


def test_IDN_R20_an_invitation_stores_only_a_hash_of_its_token() -> None:
    """`IDN-R20`: the record holds the invitation's facts and a hash, never the token itself."""
    invitation = an_invitation()
    assert {field.name for field in fields(Invitation)} == {
        "id",
        "household_id",
        "role",
        "created_by",
        "created_at",
        "expires_at",
        "token_hash",
        "state",
        "accepted_at",
    }
    assert invitation.token_hash == INVITE_HASH


def test_IDN_R21_an_invitation_lives_seven_days() -> None:
    """`IDN-R21`: the link works to the instant before it expires and not from that instant on."""
    invitation = an_invitation()
    almost = CLOCK.now() + INVITATION_LIFETIME - MICROSECOND
    accepted = accept_invitation(invitation, now=almost, member_count=1)
    assert accepted.state is InvitationState.ACCEPTED
    assert accepted.accepted_at == almost
    assert (
        invitation_state(invitation, CLOCK.now() + INVITATION_LIFETIME) is InvitationState.EXPIRED
    )
    with pytest.raises(LinkRefused):
        accept_invitation(invitation, now=CLOCK.now() + INVITATION_LIFETIME, member_count=1)


def test_IDN_R21_revoking_stops_the_link_at_once() -> None:
    """`IDN-R21`: an Owner can revoke a pending invitation, and its link stops working."""
    revoked = revoke_invitation(an_invitation(), now=CLOCK.now())
    assert revoked.state is InvitationState.REVOKED
    with pytest.raises(LinkRefused):
        accept_invitation(revoked, now=CLOCK.now(), member_count=1)


def test_IDN_R21_revoking_an_invitation_that_is_not_pending_is_refused() -> None:
    """`IDN-R21`: only a pending invitation can be revoked, and an Owner is told so."""
    invitation = an_invitation()
    revoked = revoke_invitation(invitation, now=CLOCK.now())
    with pytest.raises(Conflict):
        revoke_invitation(revoked, now=CLOCK.now())
    accepted = accept_invitation(invitation, now=CLOCK.now(), member_count=1)
    with pytest.raises(Conflict):
        revoke_invitation(accepted, now=CLOCK.now())


def test_IDN_R24_every_refused_link_gives_the_identical_refusal() -> None:
    """`IDN-R24`: expired, revoked, used and over-full links refuse in one voice, word for word."""
    invitation = an_invitation()
    refusals: list[LinkRefused] = []
    with pytest.raises(LinkRefused) as too_late:
        accept_invitation(invitation, now=CLOCK.now() + INVITATION_LIFETIME, member_count=1)
    refusals.append(too_late.value)
    revoked = revoke_invitation(invitation, now=CLOCK.now())
    with pytest.raises(LinkRefused) as was_revoked:
        accept_invitation(revoked, now=CLOCK.now(), member_count=1)
    refusals.append(was_revoked.value)
    used = accept_invitation(invitation, now=CLOCK.now(), member_count=1)
    with pytest.raises(LinkRefused) as already_used:
        accept_invitation(used, now=CLOCK.now(), member_count=1)
    refusals.append(already_used.value)
    with pytest.raises(LinkRefused) as full_household:
        accept_invitation(invitation, now=CLOCK.now(), member_count=25)
    refusals.append(full_household.value)

    assert {str(refusal) for refusal in refusals} == {"This link cannot be used."}
    assert {refusal.code for refusal in refusals} == {"link_refused"}
    with pytest.raises(TypeError):
        LinkRefused("it expired yesterday")  # type: ignore[call-arg]


def test_IDN_R25_an_invitation_cannot_be_accepted_once_the_household_is_full() -> None:
    """`IDN-R25`: the 25th member fits through a link, the 26th does not."""
    invitation = an_invitation()
    assert accept_invitation(invitation, now=CLOCK.now(), member_count=24).state is (
        InvitationState.ACCEPTED
    )
    with pytest.raises(LinkRefused):
        accept_invitation(invitation, now=CLOCK.now(), member_count=25)


def test_IDN_R26_a_new_invitation_may_not_carry_the_owner_role() -> None:
    """`IDN-R26`: ownership is never handed out by a link."""
    with pytest.raises(InvitationRole):
        an_invitation(role=Role.OWNER)


def test_IDN_R27_a_reset_link_carries_only_a_hash_and_expires_in_an_hour() -> None:
    """`IDN-R27`: a hash is stored and never the token, and the link is shown just once."""
    link = a_reset_link()
    assert {field.name for field in fields(ResetLink)} == {
        "id",
        "household_id",
        "member_id",
        "created_by",
        "created_at",
        "expires_at",
        "token_hash",
        "used_at",
    }
    assert link.member_id == ALEX_ID
    assert link.token_hash == RESET_HASH
    assert link.used_at is None
    assert link.expires_at == CLOCK.now() + RESET_LIFETIME


def test_IDN_R28_a_reset_link_lives_one_hour() -> None:
    """`IDN-R28`: the link works to the instant before the hour is up, and not from it."""
    link = a_reset_link()
    almost = CLOCK.now() + RESET_LIFETIME - MICROSECOND
    assert use_reset_link(link, now=almost).used_at == almost
    with pytest.raises(LinkRefused):
        use_reset_link(link, now=CLOCK.now() + RESET_LIFETIME)


def test_IDN_R30_a_reset_link_works_once() -> None:
    """`IDN-R30`: a second use is refused, and the refusal says nothing about the first."""
    link = a_reset_link()
    used = use_reset_link(link, now=CLOCK.now())
    with pytest.raises(LinkRefused) as refusal:
        use_reset_link(used, now=CLOCK.now())
    assert str(refusal.value) == "This link cannot be used."
