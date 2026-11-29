"""An Owner's invitations: creating one, reading them, revoking one: `IDN-R19` to `IDN-R22`.

An invitation is membership, so `IDN-R11` puts all three acts with an active Owner, and each of them
is refused by role before anything is read (`IDN-R50`). The limits are checked from the household as
it stands rather than from a guess: `IDN-R08`'s twenty-five members and `IDN-R22`'s fifty *pending*
invitations, which is why a list is counted rather than a column read — an invitation that has
reached its seven days, or one an Owner has revoked, is not pending and does not count.

`IDN-R19` says the token of a new link is shown exactly once, and this is what makes that true: the
token is made here, returned here, and what is stored is its hash (`IDN-R20`), so no later read can
produce it again.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.identity.application.ports import Database
from spendle.identity.application.who_is_asking import Asking
from spendle.identity.domain.errors import InviteNotFound
from spendle.identity.domain.links import (
    Invitation,
    InvitationState,
    invitation_state,
    new_invitation,
    revoke_invitation,
)
from spendle.identity.domain.members import (
    check_invitation_capacity,
    check_invitation_role,
    require_an_owner_who_may_act,
)
from spendle.identity.domain.tokens import new_token, token_hash
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Role

#: `IDN-R51`: the two acts these use cases write to the audit trail.
INVITATION_CREATED_KIND = "invitation_created"
INVITATION_REVOKED_KIND = "invitation_revoked"


@dataclass(frozen=True)
class InvitationLink:
    """`IDN-R19`: an invitation, and the token of the link that carries it, shown once."""

    invitation: Invitation
    token: str


@dataclass(frozen=True)
class InvitationAsSeen:
    """`IDN-R20`, `IDN-R21`: an invitation, with its state as the clock reads it now."""

    invitation: Invitation
    state: InvitationState


class CreateInvitation:
    """`IDN-R19`, `IDN-R22`, `IDN-R26`: an active Owner invites somebody, if there is room."""

    def __init__(self, *, database: Database, clock: Clock, secret: bytes) -> None:
        self._database = database
        self._clock = clock
        self._secret = secret

    async def __call__(self, *, asking: Asking, role: Role) -> InvitationLink:
        """The invitation and the one showing of its token, or the refusal that stopped it."""
        require_an_owner_who_may_act(asking.member)
        wanted = check_invitation_role(role)
        now = self._clock.now()
        token = new_token()

        async with self._database.repositories() as repositories:
            members = await repositories.members.all_in(asking.household.id)
            held = await repositories.invitations.all_in(asking.household.id)
            pending = [one for one in held if invitation_state(one, now) is InvitationState.PENDING]
            check_invitation_capacity(len(pending), member_count=len(members))
            invitation = new_invitation(
                id=new_id(self._clock),
                household_id=asking.household.id,
                role=wanted,
                created_by=asking.member.id,
                token_hash=token_hash(token, key=self._secret),
                now=now,
            )
            await repositories.invitations.add(invitation)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=asking.household.id,
                acting_member_id=asking.member.id,
                kind=INVITATION_CREATED_KIND,
                at=now,
                details={"role": wanted.value},
            )
        return InvitationLink(invitation=invitation, token=token)


class ReadInvitations:
    """`IDN-R20`: every invitation of the household, each as it stands now."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, asking: Asking) -> list[InvitationAsSeen]:
        """The invitations, oldest first, with the state the clock gives each of them."""
        require_an_owner_who_may_act(asking.member)
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            held = await repositories.invitations.all_in(asking.household.id)
        return [InvitationAsSeen(invitation=one, state=invitation_state(one, now)) for one in held]


class RevokeInvitation:
    """`IDN-R21`: an active Owner revokes a pending invitation, and its link stops at once."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, asking: Asking, invitation_id: str) -> Invitation:
        """The invitation as revoked, or the refusal that says why it was not."""
        require_an_owner_who_may_act(asking.member)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held = await repositories.invitations.find_by_id(invitation_id)
            if held is None or held.household_id != asking.household.id:
                raise InviteNotFound()
            revoked = revoke_invitation(held, now=now)
            await repositories.invitations.revoke(revoked.id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=asking.household.id,
                acting_member_id=asking.member.id,
                kind=INVITATION_REVOKED_KIND,
                at=now,
                details={"invitation_id": revoked.id},
            )
        return revoked
