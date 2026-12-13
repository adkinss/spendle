"""An account and the rules that make one: `ACC-R01` to `ACC-R05`.

An account belongs to a household and, inside it, to one member: the owning member of `ACC-R01`, who
is the only one `ACC-R04` lets change its visibility. Every rule here takes the household's active
account names or the acting member as they stand, so a refusal is decided without a database.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from spendle.accounts.domain.errors import (
    DuplicateAccountName,
    InvalidAccountName,
    NotAccountOwner,
    UnknownAccountType,
    UnknownVisibility,
)
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Role, Viewer

#: `ACC-R03`: an account name is 1 to 64 characters.
NAME_MIN_LENGTH = 1
NAME_MAX_LENGTH = 64


class AccountType(StrEnum):
    """`ACC-R02`: the seven types an account may have."""

    CHECKING = "CHECKING"
    SAVINGS = "SAVINGS"
    CREDIT_CARD = "CREDIT_CARD"
    CASH = "CASH"
    LOAN = "LOAN"
    #: `ACC-R02`: an account at a payment service, added on 2026-12-12 by
    #: `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` (D67). It holds a
    #: balance and pays for purchases, and it is the purchase side of a paid-through link
    #: (`ACC-R72`).
    WALLET = "WALLET"
    OTHER = "OTHER"

    @property
    def negative_is_owed(self) -> bool:
        """`ACC-R02` with `SPD-R03`: on a credit card or a loan, a negative balance is owed.

        A wallet is not one of them: what is in it was spent rather than owed, the same as a
        checking account (`ACC-S75`).
        """
        return self in (AccountType.CREDIT_CARD, AccountType.LOAN)


class Visibility(StrEnum):
    """`ACC-R04`: an account is shared with the household, or private to its owner."""

    SHARED = "SHARED"
    PRIVATE = "PRIVATE"


class AccountStatus(StrEnum):
    """`ACC-R01` with `ACC-R06`: an account is active, or archived and kept."""

    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"


@dataclass(frozen=True)
class LinkedSource:
    """`ACC-R01` with `003`: where a connected account's rows come from, as one value.

    The connection and the account id at the source are one field rather than two optional strings,
    because `ACC-R01` says a linked account carries both: a half-linked account is a state that
    cannot be written down, so the two can never drift apart.
    """

    connection_id: str
    source_account_id: str


@dataclass(frozen=True)
class Actor:
    """The acting member, as this area needs them: an id, a role, and whether they are active.

    The identity area's `Member` is not this: an area talks to its neighbours through its own values
    (`PLAN.md` section 3), and `ACC-R05` asks for two of a member's facts, not for the member.
    """

    member_id: str
    role: Role
    is_active: bool = True

    @classmethod
    def of(cls, viewer: Viewer) -> Actor:
        """The actor behind a request.

        A viewer is resolved from a session, and `IDN-R44` ends a deactivated member's
        sessions, so a viewer is an active member: no request carries one for a deactivated member.
        """
        return cls(member_id=viewer.member_id, role=viewer.role, is_active=True)


@dataclass(frozen=True)
class Account:
    """`ACC-R01`: an account, with exactly the facts the requirement lists."""

    id: str
    household_id: str
    name: str
    type: AccountType
    owner_member_id: str
    visibility: Visibility
    status: AccountStatus
    opening_balance: Money
    created_at: datetime
    institution_name: str | None = None
    linked_to: LinkedSource | None = None

    @property
    def is_linked(self) -> bool:
        """`ACC-R14` with `003`: whether a connection feeds this account rather than a person."""
        return self.linked_to is not None


def require_a_writer(actor: Actor) -> None:
    """`ACC-R13`, `IDN-R12`: a Viewer reads the accounts they may see and changes none of them."""
    if not actor.role.can_write:
        raise Forbidden(f"a {actor.role.value} may not change an account", actor.role)


def require_a_creator(actor: Actor, *, linked: bool) -> None:
    """`ACC-R05`: an active member makes a manual account; only an Owner makes a linked one.

    The role is refused before the status (`IDN-R50`), and both come before the name and the
    type are read. That order is what makes `ACC-S03`'s "without storing anything" true
    rather than lucky: what a caller without the role sent is never read at all.
    """
    require_a_writer(actor)
    if not actor.is_active:
        raise Forbidden(f"a deactivated {actor.role.value} may not create an account", actor.role)
    if linked and actor.role is not Role.OWNER:
        raise Forbidden(f"a {actor.role.value} may not create a linked account", actor.role)


def parse_account_type(value: AccountType | str) -> AccountType:
    """`ACC-R02`: one of the seven types, or a refusal naming the one that was not."""
    if isinstance(value, AccountType):
        return value
    try:
        return AccountType(value)
    except ValueError as exc:
        raise UnknownAccountType(value) from exc


def parse_visibility(value: Visibility | str) -> Visibility:
    """`ACC-R04`: one of the two visibilities, or a refusal naming the one that was not.

    Parsed here rather than by the request body's own type, so an unknown visibility is the same
    kind of refusal as an unknown type: a code a client branches on and a sentence a member reads,
    instead of a difference in how the framework reads the body (`SPD-R27`).
    """
    if isinstance(value, Visibility):
        return value
    try:
        return Visibility(value)
    except ValueError as exc:
        raise UnknownVisibility(value) from exc


def check_account_name(name: str, *, active_names: Sequence[str]) -> str:
    """`ACC-R03`: one to 64 characters, and unique among the household's active accounts.

    The comparison ignores case and surrounding space, so "Holiday" and " holiday " are one
    name, and the stored name is the characters it was given, trimmed. Only active accounts
    are passed in: an archived one keeps its history without standing in the way of a new one
    (`ACC-R06`).
    """
    trimmed = name.strip()
    if not NAME_MIN_LENGTH <= len(trimmed) <= NAME_MAX_LENGTH:
        raise InvalidAccountName()
    if trimmed.casefold() in {held.strip().casefold() for held in active_names}:
        raise DuplicateAccountName(trimmed)
    return trimmed


def check_visibility_change(
    actor_member_id: str, account: Account, visibility: Visibility
) -> Account:
    """`ACC-R04`: only the owning member changes an account's visibility, and nobody else.

    The role is not read here: whether the actor may write at all is `require_a_writer`'s
    refusal, and it comes first, so a Viewer is refused by role rather than by ownership. What
    is left is the rule this function is named for, which no Owner is exempt from (`ACC-R11`).
    """
    if actor_member_id != account.owner_member_id:
        raise NotAccountOwner()
    return replace(account, visibility=visibility)


def new_account(
    *,
    id: str,
    household_id: str,
    name: str,
    type: AccountType | str,
    owner_member_id: str,
    actor: Actor,
    opening_balance: Money,
    now: datetime,
    active_names: Sequence[str] = (),
    visibility: Visibility | str = Visibility.SHARED,
    linked_to: LinkedSource | None = None,
    institution_name: str | None = None,
) -> Account:
    """Make an account: `ACC-R01` to `ACC-R05`, checked in an order a refusal can be read from.

    The role is checked first (`ACC-R05`), then the name (`ACC-R03`), the type (`ACC-R02`) and the
    visibility (`ACC-R04`). The account is always `ACTIVE`, because `ACC-R06` archives one later and
    no path creates one already archived.

    The owner is named by the caller rather than read from the actor: the spec sets no rule
    that the member who creates an account is the member who owns it, so none is invented
    here. What `ACC-R01` says is that an account has an owning member, and `ACC-R04` gives
    that member the visibility.
    """
    require_a_creator(actor, linked=linked_to is not None)
    institution = None if institution_name is None else institution_name.strip() or None
    return Account(
        id=id,
        household_id=household_id,
        name=check_account_name(name, active_names=active_names),
        type=parse_account_type(type),
        owner_member_id=owner_member_id,
        visibility=parse_visibility(visibility),
        status=AccountStatus.ACTIVE,
        opening_balance=opening_balance,
        created_at=now,
        institution_name=institution,
        linked_to=linked_to,
    )
