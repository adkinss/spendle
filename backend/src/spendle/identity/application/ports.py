"""The ports the identity area needs, so its use cases name no repository and no driver."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, runtime_checkable

from spendle.identity.domain.audit import AuditRecord
from spendle.identity.domain.households import Household
from spendle.identity.domain.links import Invitation, ResetAsk, ResetLink, ResetRequest
from spendle.identity.domain.members import Member
from spendle.identity.domain.sessions import Session
from spendle.identity.domain.sign_in import SignInAttempt
from spendle.shared.domain.exporting import AFile
from spendle.shared.domain.viewer import Role, Viewer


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

    async def change_settings(
        self,
        household_id: str,
        *,
        name: str,
        time_zone: str,
        sync_hour: int,
        backup_hour: int,
        detailed_logging: bool,
    ) -> None:
        """Change the five settings of `OPS-R32`; the currency is fixed (`IDN-R03`).

        All five go in one write because they are one form: the name and the display zone
        (`IDN-R11`), the two hours the day's jobs run at (`SYN-R21`, `OPS-R18`) and the logging
        switch (`OPS-R38`). What each was before is the use case's to remember, because only a
        record (`OPS-R34`) needs the old value and the row does not.
        """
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

    async def find_by_id(self, member_id: str) -> Member | None:
        """The member this id belongs to, or nothing (`IDN-R09`, `IDN-R48`)."""
        ...

    async def all_in(self, household_id: str) -> list[Member]:
        """Every member of the household, oldest first (`IDN-S08`)."""
        ...

    async def own_time_zone(self, member_id: str) -> str | None:
        """A member's own display zone, or nothing when they follow the household (`IDN-R13`)."""
        ...

    async def set_role(self, member_id: str, role: Role) -> None:
        """Change one member's role (`IDN-R09`)."""
        ...

    async def set_profile(
        self, member_id: str, *, display_name: str, time_zone: str | None
    ) -> None:
        """Change what a member may change about themselves (`IDN-R13`)."""
        ...

    async def set_password_hash(self, member_id: str, *, password_hash: str) -> None:
        """Replace a password hash; the plaintext is never stored (`IDN-R17`, `IDN-R18`)."""
        ...

    async def deactivate(self, member_id: str, *, at: datetime) -> None:
        """Deactivate a member, and record when it happened (`IDN-R44`)."""
        ...

    async def reactivate(self, member_id: str) -> None:
        """`IDN-R46`: restore access, leaving the role they hold and their sessions gone."""
        ...


@runtime_checkable
class Invitations(Protocol):
    """The household's invitations (`IDN-R19` to `IDN-R22`)."""

    async def add(self, invitation: Invitation) -> None:
        """Store an invitation. Only a hash of its token is written (`IDN-R20`)."""
        ...

    async def find_by_token_hash(self, token_hash: str) -> Invitation | None:
        """The invitation a link's token belongs to, or nothing (`IDN-R24`).

        The lookup is on the hash, because a hash is all there is: the token itself is written down
        nowhere, so an unknown one and a wrong one are the same answer here.
        """
        ...

    async def find_by_id(self, invitation_id: str) -> Invitation | None:
        """The invitation this id belongs to, or nothing (`IDN-R21`)."""
        ...

    async def all_in(self, household_id: str) -> list[Invitation]:
        """Every invitation of the household, oldest first (`IDN-R20`, `IDN-R22`)."""
        ...

    async def mark_accepted(self, invitation_id: str, *, at: datetime) -> None:
        """`IDN-R23`: the state and the instant of acceptance, together, as the schema requires."""
        ...

    async def revoke(self, invitation_id: str) -> None:
        """`IDN-R21`: an Owner's revocation of a pending invitation, which stops its link."""
        ...


@runtime_checkable
class Resets(Protocol):
    """Reset links, the asks for them and the requests they make (`IDN-R27` to `IDN-R31`)."""

    async def add(self, reset: ResetLink) -> None:
        """Store a reset link. Only a hash of its token is written (`IDN-R27`)."""
        ...

    async def find_by_token_hash(self, token_hash: str) -> ResetLink | None:
        """The reset link a link's token belongs to, or nothing (`IDN-R30`).

        The lookup is on the hash, because a hash is all there is: an unknown token and a wrong one
        are the same answer here, which is what `IDN-R30` hands to `IDN-R24`.
        """
        ...

    async def mark_used(self, reset_id: str, *, at: datetime) -> None:
        """`IDN-R29`: the instant a reset link was used, which is what makes it single use."""
        ...

    async def add_ask(self, ask: ResetAsk) -> None:
        """Write one ask, so that the limit of `IDN-R31` can be counted from them."""
        ...

    async def asks_since(self, *, client_address: str, since: datetime) -> list[ResetAsk]:
        """The asks this client address made at or after `since`, for the limit (`IDN-R31`)."""
        ...

    async def pending_requests(self, household_id: str) -> list[ResetRequest]:
        """Every request of the household no Owner has answered yet (`IDN-R31`), oldest first."""
        ...

    async def find_request(self, request_id: str) -> ResetRequest | None:
        """The request this id belongs to, or nothing (`IDN-R31`)."""
        ...

    async def add_request(self, request: ResetRequest) -> bool:
        """Write a pending request, or leave the one the member already holds (`IDN-R31`).

        The answer is whether it was written. An ask for a member whose request is still pending
        leaves the household as it was, so one ask per member is what an Owner sees, and one record
        of a request coming to be is what the trail holds.
        """
        ...

    async def fulfil_request(self, request_id: str, *, at: datetime) -> None:
        """`IDN-R31`: mark a pending request answered, which takes it off the Owner's screen."""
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

    async def all_for_member(self, member_id: str) -> list[Session]:
        """Every session this member is signed in on, oldest first (`IDN-R43`)."""
        ...

    async def touch(self, session_id: str, *, at: datetime) -> None:
        """Record that a session was used, without moving its total lifetime (`IDN-R40`)."""
        ...

    async def remove(self, session_id: str) -> None:
        """End a session, which is what signing out does (`IDN-R36`)."""
        ...

    async def remove_sessions(self, member_id: str, *, except_id: str | None = None) -> None:
        """End this member's sessions, all of them or all but one (`IDN-R18`, `IDN-R43`, `IDN-R44`).

        `IDN-R18` and `IDN-R43` keep the session making the change; `IDN-R44` keeps none, because a
        deactivated member has no session that may go on being used.
        """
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

    async def read(
        self,
        household_id: str,
        *,
        kind: str | None = None,
        member_id: str | None = None,
        not_before: datetime | None = None,
        before: datetime | None = None,
    ) -> list[AuditRecord]:
        """`IDN-R51`, `IDN-R53`, `OPS-R36`: the household's records, newest first, narrowed.

        The four narrowings are the kind of act, the member behind it and the two instants of the
        date range, which are the controls the approved `audit.html` draws. A household's trail is
        scoped to that household and no other (`IDN-R49`), and the two instants are worked out in
        the household's own zone by the caller (`SPD-R06`).
        """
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
class StartingCategories(Protocol):
    """`CAT-R03`: the categories a household starts with, written with the household itself.

    Setup creates the set, and the set is the categories area's (`004`), so this is a port for the
    reason `Households` is: what crosses it is a household id and an instant, `spendle.categories`'
    own adapter is what the composition root hands in over setup's connection, and nothing in this
    area names a category. It is written inside the transaction that makes the household, so the two
    cannot become one without the other (`SPD-R26`).
    """

    async def add_the_default_set(self, *, household_id: str, at: datetime) -> None:
        """Write the household's first categories, as ordinary rows (`CAT-R03`)."""
        ...


@runtime_checkable
class Repositories(Protocol):
    """Every repository one transaction hands over."""

    households: Households
    members: Members
    sessions: Sessions
    invitations: Invitations
    resets: Resets
    sign_in_attempts: SignInAttempts
    starting: StartingCategories
    audit: AuditTrail
    #: `OPS-R29`: the three files this area contributes to an Owner's export — the members without
    #: anything to sign in with, the settings, and the trail. Read inside this transaction so one
    #: export sees one database.
    exporting: Exporting


@runtime_checkable
class Exporting(Protocol):
    """`OPS-R29`, `OPS-R30`: this area's three files, which are an `OWNER`'s and nobody else's.

    The adapter behind this answers no files at all to a member who is not an Owner rather than
    refusing: a Member's export is twelve files and complete, and `OPS-R29` is a rule about who may
    *read* the member list (`IDN-R52`) that this area owns and the operations area asks about.
    """

    async def the_files(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`OPS-R29`: the member list without a hash or a token, the settings, and the trail."""
        ...


@runtime_checkable
class Database(Protocol):
    """The database, as a series of transactions (`SPD-R26`)."""

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...
