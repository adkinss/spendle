"""Members, roles and the limits on both: `IDN-R06` to `IDN-R10` and `IDN-R22` to `IDN-R26`.

These rules are pure: they take the member records they read, so a refusal is tested without a
database. The last-Owner rule of `IDN-R07` guards every change that could empty a household of its
owners, and the property test at the end of this file walks every actor, target and role to prove
that no allowed change can slip past it. `IDN-R50`'s "refused by role, before anything else" is here
too, because it is the order of two checks rather than a route.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import fields, replace
from datetime import UTC, datetime

import pytest

from spendle.identity.domain.errors import (
    InvitationLimit,
    InvitationRole,
    LastOwner,
    MemberLimit,
    RecoveryRefused,
    SelfChange,
)
from spendle.identity.domain.members import (
    MAX_MEMBERS,
    MAX_PENDING_INVITATIONS,
    Member,
    Status,
    check_deactivation,
    check_invitation_capacity,
    check_invitation_role,
    check_member_capacity,
    check_reactivation,
    check_role_change,
    new_founder,
    new_invitation_member,
    require_a_recoverable_owner,
    require_an_active_owner,
)
from spendle.shared.domain.errors import Forbidden, SpendleError
from spendle.shared.domain.viewer import Role

HOUSEHOLD_ID = "household-1"
CREATED_AT = datetime(2026, 11, 15, 12, tzinfo=UTC)


def member(
    login_name: str,
    *,
    role: Role = Role.MEMBER,
    status: Status = Status.ACTIVE,
) -> Member:
    """A member record with the `IDN-R06` fields, for a rule that only reads them."""
    return Member(
        id=f"member-{login_name}",
        household_id=HOUSEHOLD_ID,
        login_name=login_name,
        display_name=login_name.capitalize(),
        password_hash=f"argon2id-hash-of-{login_name}",
        role=role,
        status=status,
        created_at=CREATED_AT,
    )


def attempt(rule: Callable[..., Member], *arguments: object) -> Member | None:
    """What the rule returned, or `None` when it refused the change."""
    try:
        return rule(*arguments)
    except SpendleError:
        return None


def test_IDN_R06_a_member_holds_the_facts_the_spec_names() -> None:
    """`IDN-R06`: the fields of a member, exactly as the requirement lists them."""
    assert {field.name for field in fields(Member)} == {
        "id",
        "household_id",
        "login_name",
        "display_name",
        "password_hash",
        "role",
        "status",
        "created_at",
    }
    sam = member("sam", role=Role.OWNER)
    assert sam.role is Role.OWNER
    assert sam.status is Status.ACTIVE
    assert sam.created_at == CREATED_AT


def test_IDN_R07_a_household_keeps_an_active_owner() -> None:
    """`IDN-R07`: a household is never left without an active Owner."""
    sam = member("sam", role=Role.OWNER)
    alex = member("alex")
    kim = member("kim", role=Role.OWNER, status=Status.DEACTIVATED)
    require_an_active_owner([sam])
    require_an_active_owner([sam, alex, kim])
    with pytest.raises(LastOwner):
        require_an_active_owner([])
    with pytest.raises(LastOwner):
        require_an_active_owner([kim, alex])


def test_IDN_R09_only_an_active_owner_changes_a_role() -> None:
    """`IDN-R09`: an Owner may promote a member, and nobody else may change a role at all."""
    sam = member("sam", role=Role.OWNER)
    alex = member("alex")
    household = [sam, alex]
    promoted = check_role_change(sam, alex, Role.OWNER, household)
    assert promoted.role is Role.OWNER
    assert promoted.id == alex.id

    for actor in (member("alex"), member("vic", role=Role.VIEWER)):
        with pytest.raises(Forbidden) as refusal:
            check_role_change(actor, member("sam", role=Role.OWNER), Role.MEMBER, household)
        # `IDN-R50` with section 6 of the plain-words amendment: the refusal names the role that may
        # act rather than the actor's own code.
        assert "Only an Owner can change members or roles." in str(refusal.value)
        assert actor.role.value not in str(refusal.value)

    gone_owner = member("kim", role=Role.OWNER, status=Status.DEACTIVATED)
    with pytest.raises(Forbidden):
        check_role_change(gone_owner, alex, Role.OWNER, household)


def test_IDN_R10_a_member_may_not_change_their_own_role_or_deactivate_themselves() -> None:
    """`IDN-R10`: the two changes a member may not make to themselves, each refused."""
    sam = member("sam", role=Role.OWNER)
    household = [sam, member("alex")]
    with pytest.raises(SelfChange):
        check_role_change(sam, sam, Role.MEMBER, household)
    with pytest.raises(SelfChange):
        check_deactivation(sam, sam, household)


def test_IDN_R50_a_refusal_by_role_comes_before_the_self_rule() -> None:
    """`IDN-R50`: a role that may not act is refused by role, before anything else is checked."""
    alex = member("alex")
    household = [member("sam", role=Role.OWNER), alex]
    with pytest.raises(Forbidden):
        check_role_change(alex, alex, Role.VIEWER, household)


def test_IDN_R07_no_allowed_change_leaves_the_household_without_an_active_owner() -> None:
    """`IDN-R07`: every combination of actor, target and role either refuses or keeps an Owner."""
    sam = member("sam", role=Role.OWNER)
    alex = member("alex")
    kim = member("kim", role=Role.OWNER, status=Status.DEACTIVATED)
    household = [sam, alex, kim]
    allowed = 0
    for actor in household:
        for target in household:
            for new_role in Role:
                changed = attempt(check_role_change, actor, target, new_role, household)
                if changed is not None:
                    allowed += 1
                    rest = [held for held in household if held.id != target.id]
                    require_an_active_owner([*rest, changed])
            deactivated = attempt(check_deactivation, actor, target, household)
            if deactivated is not None:
                allowed += 1
                rest = [held for held in household if held.id != target.id]
                require_an_active_owner([*rest, deactivated])
    assert allowed > 0


def test_IDN_R08_a_household_holds_at_most_twenty_five_members() -> None:
    """`IDN-R08`: the 25th member fits and the 26th does not."""
    check_member_capacity(MAX_MEMBERS - 1)
    with pytest.raises(MemberLimit):
        check_member_capacity(MAX_MEMBERS)


def test_IDN_R22_fifty_pending_invitations_and_none_when_the_household_is_full() -> None:
    """`IDN-R22`: both limits refuse, and neither creates anything."""
    check_invitation_capacity(MAX_PENDING_INVITATIONS - 1, member_count=5)
    with pytest.raises(InvitationLimit):
        check_invitation_capacity(MAX_PENDING_INVITATIONS, member_count=5)
    with pytest.raises(InvitationLimit):
        check_invitation_capacity(3, member_count=MAX_MEMBERS)


def test_IDN_R26_an_invitation_may_not_carry_the_owner_role() -> None:
    """`IDN-R26`: an invitation is `MEMBER` or `VIEWER`; ownership is granted by changing a role."""
    assert check_invitation_role(Role.MEMBER) is Role.MEMBER
    assert check_invitation_role(Role.VIEWER) is Role.VIEWER
    with pytest.raises(InvitationRole):
        check_invitation_role(Role.OWNER)


def test_IDN_R02_the_founder_is_an_active_owner() -> None:
    """`IDN-R02`: setup's member is an Owner, active, and the name it was given was checked."""
    login_name = "Sam"
    founder = new_founder(
        id="member-1",
        household_id=HOUSEHOLD_ID,
        login_name=login_name,
        display_name="  Sam  ",
        password_hash=f"argon2id-hash-of-{login_name}",
        now=CREATED_AT,
    )
    assert founder.role is Role.OWNER
    assert founder.status is Status.ACTIVE
    assert founder.login_name == login_name
    assert founder.display_name == "Sam"
    assert founder.created_at == CREATED_AT
    # `IDN-R07`: a household of one, holding exactly this member, is a household with an Owner.
    require_an_active_owner([founder])


@pytest.mark.parametrize("login_name", ["ab", "sam@example.com", "sam smith", "s" * 65])
def test_IDN_R02_a_founder_whose_login_name_fails_the_rule_is_refused(login_name: str) -> None:
    """`IDN-R14` and `IDN-R15` are checked where the member is made, not left to the schema."""
    with pytest.raises(SpendleError):
        new_founder(
            id="member-1",
            household_id=HOUSEHOLD_ID,
            login_name=login_name,
            display_name="Sam",
            password_hash=f"argon2id-hash-of-{login_name}",
            now=CREATED_AT,
        )


def test_IDN_R02_a_founder_with_a_blank_display_name_is_refused() -> None:
    """`IDN-R06`: a member has a display name, and one of nothing but space is not one."""
    login_name = "sam"
    with pytest.raises(SpendleError):
        new_founder(
            id="member-1",
            household_id=HOUSEHOLD_ID,
            login_name=login_name,
            display_name="   ",
            password_hash=f"argon2id-hash-of-{login_name}",
            now=CREATED_AT,
        )


def test_IDN_R23_an_invited_member_is_active_and_carries_the_invitations_role() -> None:
    """`IDN-R23`, `IDN-R26`: the member a link makes holds the invitation's role and is active."""
    login_name = "alex"
    invited = new_invitation_member(
        id="member-2",
        household_id=HOUSEHOLD_ID,
        login_name="Alex",
        display_name="  Alex  ",
        password_hash=f"argon2id-hash-of-{login_name}",
        role=Role.VIEWER,
        now=CREATED_AT,
    )
    assert invited.role is Role.VIEWER
    assert invited.status is Status.ACTIVE
    assert invited.login_name == "Alex"
    assert invited.display_name == "Alex"
    assert invited.created_at == CREATED_AT
    # `IDN-R07`: the member a link adds leaves the household with the Owner it had.
    require_an_active_owner([member("sam", role=Role.OWNER), invited])


@pytest.mark.parametrize("login_name", ["ab", "alex@example.com", "alex smith", "a" * 65])
def test_IDN_R23_an_invited_member_whose_login_name_fails_the_rule_is_refused(
    login_name: str,
) -> None:
    """`IDN-R14`, `IDN-R15`: the names are checked where the member is made, before any row."""
    with pytest.raises(SpendleError):
        new_invitation_member(
            id="member-2",
            household_id=HOUSEHOLD_ID,
            login_name=login_name,
            display_name="Alex",
            password_hash=f"argon2id-hash-of-{login_name}",
            role=Role.MEMBER,
            now=CREATED_AT,
        )


def test_IDN_R26_an_invited_member_is_never_made_an_owner_by_a_link() -> None:
    """`IDN-R26`: no invitation carries ownership, so no member a link makes is an Owner."""
    login_name = "alex"
    with pytest.raises(InvitationRole):
        new_invitation_member(
            id="member-2",
            household_id=HOUSEHOLD_ID,
            login_name=login_name,
            display_name="Alex",
            password_hash=f"argon2id-hash-of-{login_name}",
            role=Role.OWNER,
            now=CREATED_AT,
        )


def test_IDN_R32_the_recovery_command_takes_an_active_owner_and_nobody_else() -> None:
    """`IDN-R32`: the command is for a named `ACTIVE` Owner, and every other member is refused."""
    require_a_recoverable_owner(member("sam", role=Role.OWNER))

    refused = [
        member("alex"),
        member("rowan", role=Role.VIEWER),
        member("sam", role=Role.OWNER, status=Status.DEACTIVATED),
    ]
    for held in refused:
        with pytest.raises(RecoveryRefused):
            require_a_recoverable_owner(held)


def test_IDN_R46_reactivating_a_member_restores_their_access_and_their_role() -> None:
    """`IDN-R46`: the status returns to `ACTIVE`, and the role is the one they already held.

    A deactivation never changed the role, so restoring the access is the whole act: the returned
    record differs from the stored one in its status alone.
    """
    stopped = member("alex", role=Role.VIEWER, status=Status.DEACTIVATED)

    restored = check_reactivation(member("sam", role=Role.OWNER), stopped)

    assert (restored.status, restored.role) == (Status.ACTIVE, Role.VIEWER)
    assert replace(restored, status=Status.DEACTIVATED) == stopped


def test_IDN_R46_reactivation_is_refused_by_role_before_anything_else() -> None:
    """`IDN-R50`: a MEMBER and a VIEWER may not reactivate, and the refusal names an Owner."""
    stopped = member("alex", status=Status.DEACTIVATED)

    for actor in (member("kim"), member("rowan", role=Role.VIEWER)):
        with pytest.raises(Forbidden) as refused:
            check_reactivation(actor, stopped)
        # `IDN-R50` with section 6 of the plain-words amendment: an Owner is named, and the actor's
        # own code is not.
        assert "Only an Owner can change members or roles." in str(refused.value)
        assert actor.role.value not in str(refused.value)
