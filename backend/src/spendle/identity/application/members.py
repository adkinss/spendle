"""The member list, a role, a deactivation and a reactivation: `IDN-R09` to `IDN-R11`, `IDN-R44` to
`IDN-R47`.

Four use cases, each of which an active Owner uses and each of which is refused by role before
anything is read (`IDN-R50`). Who may act is decided by `require_an_owner_who_may_act`, who may be
acted on and what the household must still hold afterwards by the rules in `domain/members.py`:
`IDN-R07` (an active Owner at all times) and `IDN-R10` (nobody changes their own role or deactivates
themselves) are both impossible to get around here, because the change is checked before it is made.

A deactivation is one act with three writes — the status with its instant, every session that member
held, and the audit record — and they happen in one transaction (`IDN-R44`, `SPD-R26`). A
reactivation is two: the status back, and the record (`IDN-R46`), because the sessions the
deactivation ended are gone for good. The audit records `IDN-R51` names: a role change, a
deactivation and a reactivation, each with the member behind it and the time.
"""

from __future__ import annotations

from spendle.identity.application.ports import Database
from spendle.identity.application.who_is_asking import Asking
from spendle.identity.domain.errors import (
    AlreadyActive,
    AlreadyDeactivated,
    MemberNotFound,
)
from spendle.identity.domain.members import (
    Member,
    Status,
    check_deactivation,
    check_reactivation,
    check_role_change,
    require_an_owner_who_may_act,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Role

#: `IDN-R51`: the acts these use cases write to the audit trail.
ROLE_CHANGE_KIND = "role_change"
DEACTIVATION_KIND = "member_deactivated"
REACTIVATION_KIND = "member_reactivated"


class ReadMembers:
    """`IDN-S08`, `IDN-R47`: the member list, for an active Owner."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, asking: Asking) -> list[Member]:
        """Every member of the household, deactivated ones included and marked as such."""
        require_an_owner_who_may_act(asking.member)
        async with self._database.repositories() as repositories:
            return await repositories.members.all_in(asking.household.id)


class ChangeMemberRole:
    """`IDN-R09`, `IDN-R10`: an active Owner changes another member's role."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, asking: Asking, member_id: str, role: Role) -> Member:
        """The member with the new role, or the refusal that says why the change was not made."""
        require_an_owner_who_may_act(asking.member)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            household = await repositories.members.all_in(asking.household.id)
            target = await repositories.members.find_by_id(member_id)
            if target is None:
                raise MemberNotFound()
            changed = check_role_change(asking.member, target, role, household)
            await repositories.members.set_role(target.id, role)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=asking.household.id,
                acting_member_id=asking.member.id,
                kind=ROLE_CHANGE_KIND,
                at=now,
                details={
                    "login_name": target.login_name,
                    "from": target.role.value,
                    "to": role.value,
                },
            )
        return changed


class DeactivateMember:
    """`IDN-R44`: an active Owner deactivates a member, and every session of theirs ends with it."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, asking: Asking, member_id: str) -> Member:
        """The member as deactivated, or the refusal that says why it did not happen."""
        require_an_owner_who_may_act(asking.member)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            household = await repositories.members.all_in(asking.household.id)
            target = await repositories.members.find_by_id(member_id)
            if target is None:
                raise MemberNotFound()
            if target.status is not Status.ACTIVE:
                raise AlreadyDeactivated()
            deactivated = check_deactivation(asking.member, target, household)
            await repositories.members.deactivate(target.id, at=now)
            await repositories.sessions.remove_sessions(target.id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=asking.household.id,
                acting_member_id=asking.member.id,
                kind=DEACTIVATION_KIND,
                at=now,
                details={"login_name": target.login_name},
            )
        return deactivated


class ReactivateMember:
    """`IDN-R46`: an active Owner gives a deactivated member their access back."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, asking: Asking, member_id: str) -> Member:
        """The member as reactivated, or the refusal that says why it did not happen.

        The household is not read: the change gives an `ACTIVE` member back, so it can never leave
        the household without an active Owner (`IDN-R07`), and `check_reactivation` says so.
        """
        require_an_owner_who_may_act(asking.member)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            target = await repositories.members.find_by_id(member_id)
            if target is None:
                raise MemberNotFound()
            if target.status is not Status.DEACTIVATED:
                raise AlreadyActive()
            reactivated = check_reactivation(asking.member, target)
            await repositories.members.reactivate(target.id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=asking.household.id,
                acting_member_id=asking.member.id,
                kind=REACTIVATION_KIND,
                at=now,
                details={"login_name": target.login_name},
            )
        return reactivated
