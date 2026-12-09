"""Members, roles and the limits on both: `IDN-R06` to `IDN-R10`, `IDN-R22`, `IDN-R26`, `IDN-R50`.

Every rule that changes membership takes the acting member and the household as it stands, so
`IDN-R07` is checked against the household the change would leave behind rather than against a
guess. A refusal by role comes first, before the self rule and before anything is read (`IDN-R50`).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from spendle.identity.domain.credentials import check_display_name, check_login_name
from spendle.identity.domain.errors import (
    InvitationLimit,
    InvitationRole,
    LastOwner,
    MemberLimit,
    RecoveryRefused,
    SelfChange,
)
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.timezone import parse_zone
from spendle.shared.domain.viewer import Role

MAX_MEMBERS = 25
MAX_PENDING_INVITATIONS = 50


class Status(StrEnum):
    """`IDN-R06`: a member is either active or deactivated."""

    ACTIVE = "ACTIVE"
    DEACTIVATED = "DEACTIVATED"


@dataclass(frozen=True)
class Member:
    """A member of the household, with exactly the facts `IDN-R06` names."""

    id: str
    household_id: str
    login_name: str
    display_name: str
    password_hash: str
    role: Role
    status: Status
    created_at: datetime

    @property
    def is_active(self) -> bool:
        """Whether the member may sign in (`IDN-R42`, `IDN-R44`)."""
        return self.status is Status.ACTIVE


def require_an_active_owner(members: Sequence[Member]) -> None:
    """`IDN-R07`: a household holds at least one active Owner, at all times."""
    if not any(held.is_active and held.role is Role.OWNER for held in members):
        raise LastOwner("A household needs at least one active Owner.")


def new_founder(
    *,
    id: str,
    household_id: str,
    login_name: str,
    display_name: str,
    password_hash: str,
    now: datetime,
) -> Member:
    """`IDN-R02`: the member setup makes is the Founder, and the Founder is an active Owner.

    The role is not a parameter. Setup creates the household's first and only member, and `IDN-R07`
    says a household holds an active Owner at all times, so there is no version of this call that
    makes anything else. The two names are checked here rather than left to the schema, so a refusal
    arrives before a row is written (`IDN-R05`).
    """
    return Member(
        id=id,
        household_id=household_id,
        login_name=check_login_name(login_name),
        display_name=check_display_name(display_name),
        password_hash=password_hash,
        role=Role.OWNER,
        status=Status.ACTIVE,
        created_at=now,
    )


def new_invitation_member(
    *,
    id: str,
    household_id: str,
    login_name: str,
    display_name: str,
    password_hash: str,
    role: Role,
    now: datetime,
) -> Member:
    """`IDN-R23`, `IDN-R26`: the member an accepted invitation makes, active with its role.

    The role is a parameter here, unlike `new_founder`'s, and it is checked: an invitation is
    `MEMBER` or `VIEWER` and ownership is granted by a role change (`IDN-R26`), so a link can never
    make an Owner. The schema refuses such an invitation as well
    (`invites.an_invitation_is_not_ownership`), which is why this check can never fire through a
    route; it is here so that a caller that made one up still cannot make an Owner with it.
    """
    return Member(
        id=id,
        household_id=household_id,
        login_name=check_login_name(login_name),
        display_name=check_display_name(display_name),
        password_hash=password_hash,
        role=check_invitation_role(role),
        status=Status.ACTIVE,
        created_at=now,
    )


def require_an_owner_who_may_act(actor: Member) -> None:
    """`IDN-R09`, `IDN-R11`, `IDN-R50`: only an active Owner changes membership or roles.

    The refusal names the role that may act rather than printing the actor's own code (`IDN-R50`
    asks it to name a role; section 6 of the plain-words amendment keeps `MEMBER` off a screen).
    """
    if not (actor.is_active and actor.role is Role.OWNER):
        raise Forbidden("Only an Owner can change members or roles.", actor.role)


def require_a_recoverable_owner(member: Member) -> None:
    """`IDN-R32`: the recovery command takes a named `ACTIVE` Owner, and refuses every other member.

    The command has no session and no password (`IDN-R33`), so the member it is given has to be the
    one it is allowed to act for: an active Owner. A `MEMBER`, a `VIEWER`, a deactivated Owner and a
    login name that belongs to nobody are all the same refusal.
    """
    if not (member.is_active and member.role is Role.OWNER):
        raise RecoveryRefused()


def check_role_change(
    actor: Member,
    target: Member,
    new_role: Role,
    household: Sequence[Member],
) -> Member:
    """`IDN-R09`, `IDN-R10`: an active Owner changes another member's role, keeping an Owner."""
    require_an_owner_who_may_act(actor)
    if actor.id == target.id:
        raise SelfChange("Your own role is changed by another Owner.")
    changed = replace(target, role=new_role)
    require_an_active_owner([*_others(household, target), changed])
    return changed


def check_deactivation(actor: Member, target: Member, household: Sequence[Member]) -> Member:
    """`IDN-R10`, `IDN-R44`, `IDN-R45`: an active Owner deactivates another member."""
    require_an_owner_who_may_act(actor)
    if actor.id == target.id:
        raise SelfChange("You cannot deactivate yourself.")
    deactivated = replace(target, status=Status.DEACTIVATED)
    require_an_active_owner([*_others(household, target), deactivated])
    return deactivated


def check_reactivation(actor: Member, target: Member) -> Member:
    """`IDN-R46`: an active Owner gives a deactivated member their access back.

    The role is the one the member already holds, because a deactivation never changed it, and no
    session is restored here or anywhere: the sessions `IDN-R44` ended are gone, and `IDN-R46` says
    they stay gone. The household is not read, because reactivation adds an `ACTIVE` member and so
    cannot leave the household without one (`IDN-R07`).
    """
    require_an_owner_who_may_act(actor)
    return replace(target, status=Status.ACTIVE)


def check_member_capacity(member_count: int) -> None:
    """`IDN-R08`: a household holds at most 25 members."""
    if member_count >= MAX_MEMBERS:
        raise MemberLimit(f"A household holds at most {MAX_MEMBERS} members.")


def check_invitation_capacity(pending_invitations: int, *, member_count: int) -> None:
    """`IDN-R22`: at most 50 pending invitations, and none at all once the household is full.

    Section 5.4 of the plain-words amendment names a `PENDING` invitation *waiting* on a screen, so
    the two refusals say that rather than *pending*.
    """
    if member_count >= MAX_MEMBERS:
        raise InvitationLimit("This household is full, so it can't invite anyone.")
    if pending_invitations >= MAX_PENDING_INVITATIONS:
        raise InvitationLimit(
            f"A household can have at most {MAX_PENDING_INVITATIONS} invitations waiting."
        )


def check_invitation_role(role: Role) -> Role:
    """`IDN-R26`: an invitation is `MEMBER` or `VIEWER`; ownership is granted by a role change."""
    if role is Role.OWNER:
        raise InvitationRole("Invitations are for a Member or a Viewer, never an Owner.")
    return role


def _others(household: Sequence[Member], target: Member) -> list[Member]:
    """The household without the member a change is about, which the change replaces."""
    return [held for held in household if held.id != target.id]


def check_time_zone(zone: str | None) -> str | None:
    """`IDN-R13`: the display zone a member may set for themselves, where `None` is the household's.

    A member's own zone is the one thing about a member that is not one of the facts `IDN-R06`
    lists, so it is not a field of `Member`: it is written and read on its own, and `None` — which
    the schema stores as a null — means "wherever the household is". A name no zone answers to is
    refused here, before anything is written, as every other name in a form is (`SPD-R07`).
    """
    if zone is None:
        return None
    parse_zone(zone)
    return zone


def display_time_zone(member_zone: str | None, *, household_zone: str) -> str:
    """`IDN-R48`: the zone a request is resolved to — the member's own, or the household's."""
    return household_zone if member_zone is None else member_zone
