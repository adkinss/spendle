"""Who may read an account: `ACC-R09`, `ACC-R11` and `ACC-R12` (`PLAN.md` slice 2.3).

These rules are pure: they take the account, the acting member's id and the members holding a grant,
so what a private account is invisible to is tested without a database. The three requirements are
one rule seen from three sides — `ACC-R09` says who may read a private account, `ACC-R11` says no
role is an exception to it, and `ACC-R12` says a read is scoped to what the viewer may see and a
request for anything else is refused as if it did not exist — and the refusal is the same one an
absent account gets, which is the whole of "as if it did not exist".
"""

from __future__ import annotations

import pytest

from spendle.accounts.domain.accounts import Account, Visibility
from spendle.accounts.domain.errors import AccountNotFound
from spendle.accounts.domain.visibility import (
    is_visible,
    require_may_grant,
    require_may_read,
    visible_accounts,
)
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role
from tests.support.accounts import OWNER_MEMBER_ID, account, actor


def private_account(name: str = "Rainy Day") -> Account:
    """An account only its owner sees, which is what `ACC-S09` starts from."""
    return account(name=name, owner_member_id=OWNER_MEMBER_ID, visibility=Visibility.PRIVATE)


@pytest.mark.parametrize("member_id", ["member-alex", "member-pat", "member-vic"])
def test_ACC_R09_a_shared_account_is_visible_and_a_private_one_only_to_its_owner(
    member_id: str,
) -> None:
    """`ACC-R09`: a shared account is the household's; a private one is its owner's alone."""
    shared = account(name="Everyday Checking")
    private = private_account()

    assert is_visible(shared, viewer_member_id=member_id)
    assert is_visible(private, viewer_member_id=OWNER_MEMBER_ID)
    assert not is_visible(private, viewer_member_id=member_id)


def test_ACC_R09_a_granted_member_reads_a_private_account_until_the_grant_is_gone() -> None:
    """`ACC-S11`, `ACC-R09`: the grant is the access, and its absence takes the access away."""
    private = private_account()
    granted = (OWNER_MEMBER_ID, "member-alex")

    assert is_visible(private, viewer_member_id="member-alex", granted_member_ids=granted)
    assert not is_visible(
        private, viewer_member_id="member-alex", granted_member_ids=(OWNER_MEMBER_ID,)
    )
    # A grant to one member says nothing about another, and it never widens who may write (`R10`).
    assert not is_visible(private, viewer_member_id="member-pat", granted_member_ids=granted)


def test_ACC_R11_no_role_is_an_exception_and_the_refusal_is_the_one_absence_gets() -> None:
    """`ACC-R11`, `ACC-R12`: an invisible account and an absent one are refused identically.

    The refusal takes no role, so there is no role that can be an exception to it: an Owner of the
    household asking for another member's private account is handed exactly what a request for an
    account that does not exist is handed (`SPD-R12`).
    """
    private = private_account()
    absent = None

    with pytest.raises(AccountNotFound) as invisible:
        require_may_read(private, viewer_member_id="member-pat")
    with pytest.raises(AccountNotFound) as nowhere:
        require_may_read(absent, viewer_member_id="member-pat")

    assert invisible.value.code == nowhere.value.code
    assert str(invisible.value) == str(nowhere.value)
    assert invisible.value.as_body() == nowhere.value.as_body()

    # The owner, and the member a grant names, are handed the account itself (`ACC-R09`).
    assert require_may_read(private, viewer_member_id=OWNER_MEMBER_ID) is private
    assert (
        require_may_read(
            private, viewer_member_id="member-alex", granted_member_ids=["member-alex"]
        )
        is private
    )


def test_ACC_R12_the_list_holds_the_accounts_the_viewer_may_see() -> None:
    """`ACC-S09`, `ACC-R12`: the list holds what the viewer may see, and nothing else."""
    mine = account(id="account-mine", name="Everyday Checking")
    shared = account(id="account-shared", name="Holiday", owner_member_id="member-alex")
    private = account(id="account-private", name="Rainy Day", visibility=Visibility.PRIVATE)

    held = visible_accounts(
        [mine, shared, private], viewer_member_id="member-alex", grants_by_account={}
    )

    assert [one.name for one in held] == ["Everyday Checking", "Holiday"]
    with_grant = visible_accounts(
        [mine, shared, private],
        viewer_member_id="member-alex",
        grants_by_account={"account-private": ["member-alex"]},
    )
    assert [one.name for one in with_grant] == ["Everyday Checking", "Holiday", "Rainy Day"]


def test_ACC_R10_only_the_owning_member_or_a_household_owner_changes_a_grant() -> None:
    """`ACC-R10` with `ACC-R13`: the owner and an Owner make and remove a grant, and no Viewer does.

    A Member who is not the owner of the account is refused too: the grant belongs to the account's
    owning member, and `ACC-R11` gives an Owner of the household no exception to *seeing* it — what
    `ACC-R10` gives them is the act, and this is that act's rule.
    """
    private = private_account()

    require_may_grant(actor(OWNER_MEMBER_ID), private)
    require_may_grant(actor("member-pat", role=Role.OWNER), private)

    with pytest.raises(Forbidden) as refused:
        require_may_grant(actor("member-alex", role=Role.MEMBER), private)
    assert Role.MEMBER.value in str(refused.value)

    with pytest.raises(Forbidden) as viewer:
        require_may_grant(actor("member-vic", role=Role.VIEWER), private)
    assert Role.VIEWER.value in str(viewer.value)
