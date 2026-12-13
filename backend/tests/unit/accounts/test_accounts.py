"""The account record and the rules that make one: `ACC-R01` to `ACC-R05` (PLAN.md slice 2.1).

These rules are pure: they take the records they read and the household as it stands, so a refusal
is tested without a database. `ACC-S01` to `S04` are named here as well as their requirements,
because what each of the four decides — the record, the duplicate name, the unknown type, the role —
is decided in this module. What they add on top, that a refused create stored no row and that a real
one is read back by its id, belongs to the slices that have the table and the route (2.2 and 2.3);
this slice is what the record *is*.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import fields
from datetime import UTC, datetime

import pytest

from spendle.accounts.domain.accounts import (
    Account,
    AccountStatus,
    AccountType,
    Actor,
    LinkedSource,
    Visibility,
    check_account_name,
    check_visibility_change,
    new_account,
    parse_account_type,
    require_a_creator,
    require_a_writer,
)
from spendle.accounts.domain.errors import (
    DuplicateAccountName,
    InvalidAccountName,
    NotAccountOwner,
    UnknownAccountType,
)
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Role

HOUSEHOLD_ID = "household-1"
CREATED_AT = datetime(2026, 11, 29, 9, 4, tzinfo=UTC)
ZERO = Money.from_minor(0)


def actor(
    member_id: str = "member-sam", *, role: Role = Role.OWNER, is_active: bool = True
) -> Actor:
    """The acting member as this area needs them: an id, a role and whether they are active."""
    return Actor(member_id=member_id, role=role, is_active=is_active)


def create_account(
    *,
    name: str = "Everyday Checking",
    type: AccountType | str = AccountType.CHECKING,
    owner_member_id: str = "member-sam",
    by: Actor | None = None,
    active_names: Sequence[str] = (),
    visibility: Visibility = Visibility.SHARED,
    opening_balance: Money = ZERO,
    linked_to: LinkedSource | None = None,
    institution_name: str | None = None,
) -> Account:
    """A manual account made the way `ACC-S01` makes one, for a rule that only reads it."""
    return new_account(
        id="account-1",
        household_id=HOUSEHOLD_ID,
        name=name,
        type=type,
        owner_member_id=owner_member_id,
        actor=actor() if by is None else by,
        active_names=active_names,
        visibility=visibility,
        opening_balance=opening_balance,
        linked_to=linked_to,
        institution_name=institution_name,
        now=CREATED_AT,
    )


def test_ACC_S01_a_manual_account_is_made_active_shared_and_owned() -> None:
    """`ACC-S01`, `ACC-R01` to `ACC-R03`: the record a manual create makes, and its opening amount.

    The amount of `ACC-S01` is the opening balance of an account with no transactions, which is what
    this slice can hold: the row, read back by its id, comes with the table in slice 2.2.
    """
    account = create_account(name="Everyday Checking", owner_member_id="member-sam")

    assert account.status is AccountStatus.ACTIVE
    assert account.visibility is Visibility.SHARED
    assert account.owner_member_id == "member-sam"
    assert account.type is AccountType.CHECKING
    assert account.name == "Everyday Checking"
    assert account.household_id == HOUSEHOLD_ID
    assert account.opening_balance == ZERO
    assert account.linked_to is None
    assert account.created_at == CREATED_AT


def test_ACC_S02_a_name_taken_without_regard_to_case_and_an_unknown_type_are_refused() -> None:
    """`ACC-S02`, `ACC-R02`, `ACC-R03`: "holiday" is taken by "Holiday", and `BROKERAGE` is no type.

    The refused word was `WALLET` until 2026-12-12, when `ACC-R02` gained it as the seventh type
    (`docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, D67). Any word that is
    not one of the seven serves; this one is the review's to move.
    """
    with pytest.raises(DuplicateAccountName):
        create_account(name="holiday", active_names=["Holiday"])
    with pytest.raises(DuplicateAccountName):
        create_account(name="  HOLIDAY  ", active_names=["holiday"])
    with pytest.raises(UnknownAccountType):
        create_account(type="BROKERAGE")


def test_ACC_S03_a_viewer_creating_an_account_is_refused_by_role_before_anything_is_read() -> None:
    """`ACC-S03`, `ACC-R05`, `ACC-R13`: the Viewer is refused, and it is the role that refuses them.

    The role refusal coming first is what makes "without storing anything" true rather than
    lucky: the name in this call is taken and its type is unknown, and neither is consulted, so a
    Viewer is told nothing about either (`IDN-R50`). The Member's own call is made.
    """
    viewer = actor("member-vic", role=Role.VIEWER)

    with pytest.raises(Forbidden) as refused:
        create_account(name="holiday", type="BROKERAGE", active_names=["Holiday"], by=viewer)

    assert Role.VIEWER.value in str(refused.value)
    made = create_account(owner_member_id="member-alex", by=actor("member-alex", role=Role.MEMBER))
    assert made.owner_member_id == "member-alex"


def test_ACC_S04_a_member_who_is_not_an_owner_may_not_make_a_linked_account() -> None:
    """`ACC-S04`, `ACC-R05`: only an Owner makes a linked account, because it means a connection."""
    source = LinkedSource(connection_id="connection-1", source_account_id="src-42")

    for role in (Role.MEMBER, Role.VIEWER):
        with pytest.raises(Forbidden) as refused:
            create_account(by=actor("member-alex", role=role), linked_to=source)
        assert role.value in str(refused.value)

    linked = create_account(by=actor(), linked_to=source)
    assert linked.linked_to == source
    # A manual account needs no connection, and the same Member may make one (`ACC-R05`).
    manual = create_account(by=actor("member-alex", role=Role.MEMBER))
    assert manual.linked_to is None


def test_ACC_R01_an_account_holds_the_facts_the_spec_names() -> None:
    """`ACC-R01`: the fields of an account, exactly as the requirement lists them.

    The connection and the source account id are one field rather than two optional strings, because
    `ACC-R01` says a linked account carries both: a record holding one and not the other is a state
    that cannot be written down, so the two cannot drift apart.
    """
    assert {field.name for field in fields(Account)} == {
        "id",
        "household_id",
        "name",
        "type",
        "institution_name",
        "owner_member_id",
        "visibility",
        "status",
        "opening_balance",
        "created_at",
        "linked_to",
    }

    manual = create_account(institution_name="Northfield Bank")
    assert manual.institution_name == "Northfield Bank"
    assert manual.linked_to is None
    assert create_account().institution_name is None

    linked = create_account(
        linked_to=LinkedSource(connection_id="connection-1", source_account_id="src-42")
    )
    assert linked.linked_to is not None
    assert (linked.linked_to.connection_id, linked.linked_to.source_account_id) == (
        "connection-1",
        "src-42",
    )


def test_ACC_R02_the_seven_types_and_the_two_whose_negative_balance_is_owed() -> None:
    """`ACC-R02`: the seven types, and the two whose negative balance is money owed (`SPD-R03`).

    The seventh is `WALLET`, added on 2026-12-12 by
    `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` (D67); the word this test
    refuses beside the empty one moved from `WALLET` to `BROKERAGE` with it (`ACC-S02`).
    """
    for value in ("CHECKING", "SAVINGS", "CREDIT_CARD", "CASH", "LOAN", "WALLET", "OTHER"):
        assert parse_account_type(value) is AccountType(value)
    assert parse_account_type(AccountType.SAVINGS) is AccountType.SAVINGS
    with pytest.raises(UnknownAccountType):
        parse_account_type("BROKERAGE")
    with pytest.raises(UnknownAccountType):
        parse_account_type("")

    owing = {kind for kind in AccountType if kind.negative_is_owed}
    assert owing == {AccountType.CREDIT_CARD, AccountType.LOAN}


def test_ACC_S75_a_wallet_is_an_account_whose_negative_balance_is_not_money_owed() -> None:
    """`ACC-S75`, `ACC-R02`: a wallet is made with its own type, and -1500 in it is not owed.

    A wallet holds a balance and pays for purchases, so a negative one is money spent rather than
    money owed: `negative_is_owed` is false for it, exactly as it is for a checking account
    (`SPD-R03`). The account is made here the way a member's create makes one, and the route that
    stores it is `tests/integration/accounts/test_creation.py`'s.
    """
    paypal = create_account(name="PayPal", type="WALLET", opening_balance=Money.from_minor(-1500))

    assert paypal.type is AccountType.WALLET
    assert paypal.type.negative_is_owed is False
    assert paypal.opening_balance == Money.from_minor(-1500)


def test_ACC_R03_an_account_name_is_one_to_sixty_four_characters_and_unique() -> None:
    """`ACC-R03`: the length rule, the trimming, and the comparison that ignores case."""
    assert check_account_name("  Everyday Checking  ", active_names=[]) == "Everyday Checking"
    assert check_account_name("a" * 64, active_names=[]) == "a" * 64
    assert check_account_name("holiday", active_names=["Everyday Checking"]) == "holiday"

    for name in ("", "   ", "a" * 65):
        with pytest.raises(InvalidAccountName):
            check_account_name(name, active_names=[])
    for taken in ("Holiday", "  holiday ", "HOLIDAY"):
        with pytest.raises(DuplicateAccountName):
            check_account_name("holiday", active_names=["Everyday Checking", taken])


def test_ACC_R04_the_visibility_is_set_when_it_is_made_and_only_its_owner_changes_it() -> None:
    """`ACC-R04`: the owning member set it, and only that member changes it.

    An Owner of the household has no exception, which is `ACC-R11` in a smaller place: an account
    belongs to its owning member, not to the owners of the household.
    """
    private = create_account(owner_member_id="member-sam", visibility=Visibility.PRIVATE)
    assert private.visibility is Visibility.PRIVATE
    assert create_account(owner_member_id="member-sam").visibility is Visibility.SHARED

    changed = check_visibility_change("member-sam", private, Visibility.SHARED)
    assert changed.visibility is Visibility.SHARED
    assert changed.id == private.id
    assert changed.owner_member_id == private.owner_member_id

    for other in ("member-alex", "member-pat-it-is-not-theirs"):
        with pytest.raises(NotAccountOwner):
            check_visibility_change(other, private, Visibility.SHARED)


def test_ACC_R05_a_viewer_changes_no_account_and_a_deactivated_member_creates_none() -> None:
    """`ACC-R13`, `ACC-R05`, `IDN-R12`: the role refusal, and the active member `ACC-R05` names."""
    for allowed in (Role.OWNER, Role.MEMBER):
        require_a_writer(actor("member-sam", role=allowed))

    with pytest.raises(Forbidden) as refused:
        require_a_writer(actor("member-vic", role=Role.VIEWER))
    assert Role.VIEWER.value in str(refused.value)

    with pytest.raises(Forbidden):
        require_a_creator(actor("member-kim", is_active=False), linked=False)
    # A Viewer who is not active is refused by role first, which is `IDN-R50`'s order.
    with pytest.raises(Forbidden) as refused:
        require_a_creator(actor("member-kim", role=Role.VIEWER, is_active=False), linked=True)
    assert Role.VIEWER.value in str(refused.value)
    # An Owner may make a linked account, which is the one thing an Owner has that a Member has not.
    require_a_creator(actor(), linked=True)
    require_a_creator(actor("member-alex", role=Role.MEMBER), linked=False)
