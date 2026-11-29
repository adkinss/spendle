"""The ports the identity area needs, so its use cases name no repository and no driver."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, runtime_checkable

from spendle.identity.domain.households import Household
from spendle.identity.domain.members import Member
from spendle.identity.domain.sessions import Session


@runtime_checkable
class Households(Protocol):
    """The one household, as the use cases need it."""

    async def any_exists(self) -> bool:
        """Whether this instance has been set up (`IDN-R01`, `IDN-R04`)."""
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


@runtime_checkable
class Sessions(Protocol):
    """Signed-in browsers (`IDN-R38`)."""

    async def add(self, session: Session) -> None:
        """Store a session. Only the hash of its token is ever written (`IDN-R38`)."""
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
    """`IDN-R17`: a password goes in, an Argon2id hash with its own salt comes back."""

    def hash(self, password: str) -> str:
        """The hash to store. The plaintext is not kept anywhere."""
        ...


@runtime_checkable
class Repositories(Protocol):
    """Every repository one transaction hands over."""

    households: Households
    members: Members
    sessions: Sessions
    audit: AuditTrail


@runtime_checkable
class Database(Protocol):
    """The database, as a series of transactions (`SPD-R26`)."""

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...
