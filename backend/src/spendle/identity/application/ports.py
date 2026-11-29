"""The ports the identity area needs, so its use cases name no repository and no driver."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, runtime_checkable

from spendle.identity.domain.households import Household
from spendle.identity.domain.members import Member
from spendle.identity.domain.sessions import Session
from spendle.identity.domain.sign_in import SignInAttempt


@runtime_checkable
class Households(Protocol):
    """The one household, as the use cases need it."""

    async def any_exists(self) -> bool:
        """Whether this instance has been set up (`IDN-R01`, `IDN-R04`)."""
        ...

    async def the_one(self) -> Household | None:
        """The household, or nothing while the instance is still to be set up (`IDN-R01`)."""
        ...

    async def add(self, household: Household) -> None:
        """Store the household, or raise `AlreadySetUp` when one already exists (`IDN-R01`)."""
        ...


@runtime_checkable
class Members(Protocol):
    """The household's members."""

    async def add(self, member: Member) -> None:
        """Store a member."""
        ...

    async def find_by_login_key(self, *, household_id: str, login_key: str) -> Member | None:
        """The member this login name belongs to, or nothing (`IDN-R14`, `IDN-R34`)."""
        ...


@runtime_checkable
class Sessions(Protocol):
    """Signed-in browsers (`IDN-R38`)."""

    async def add(self, session: Session) -> None:
        """Store a session. Only the hash of its token is ever written (`IDN-R38`)."""
        ...

    async def find_by_token_hash(self, token_hash: str) -> Session | None:
        """The session a browser's token belongs to, or nothing (`IDN-R38`, `IDN-R40`)."""
        ...

    async def remove(self, session_id: str) -> None:
        """End a session, which is what signing out does (`IDN-R36`)."""
        ...


@runtime_checkable
class SignInAttempts(Protocol):
    """The failures `IDN-R35` counts, and nothing else."""

    async def add(self, attempt: SignInAttempt) -> None:
        """Write one failed sign-in."""
        ...

    async def since(
        self, *, login_key: str, client_address: str, since: datetime
    ) -> list[SignInAttempt]:
        """The failures this login name or this client address is part of, at or after `since`.

        Both dimensions at once, because one request is the same name and the same address, and a
        superset is what the rule wants: `is_locked` decides exactly which of them count.
        """
        ...


@runtime_checkable
class AuditTrail(Protocol):
    """The trail every act of `IDN-R51` is written to."""

    async def record(
        self,
        *,
        id: str,
        household_id: str,
        acting_member_id: str | None,
        kind: str,
        at: datetime,
        details: Mapping[str, object],
    ) -> None:
        """Append one act. Nothing here changes or removes one (`IDN-R52`)."""
        ...


@runtime_checkable
class PasswordHasher(Protocol):
    """`IDN-R17`, `IDN-R34`: a password goes in, and a verification comes out."""

    def hash(self, password: str) -> str:
        """The hash to store. The plaintext is not kept anywhere."""
        ...

    def verify(self, password_hash: str, password: str) -> bool:
        """Whether this password is the one that hash was made from (`IDN-R34`)."""
        ...

    def verify_nobody(self, password: str) -> bool:
        """Verify a password that belongs to nobody, and refuse it (`IDN-R34`).

        The refusal for an unknown login name has to cost what the refusal for a wrong password
        costs, or the time it takes answers the question the message is written not to answer. The
        answer here is always no; the work is the point.
        """
        ...


@runtime_checkable
class Repositories(Protocol):
    """Every repository one transaction hands over."""

    households: Households
    members: Members
    sessions: Sessions
    sign_in_attempts: SignInAttempts
    audit: AuditTrail


@runtime_checkable
class Database(Protocol):
    """The database, as a series of transactions (`SPD-R26`)."""

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...
