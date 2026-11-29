"""First-run setup: `IDN-R01` to `IDN-R05`, and `SPD-R26`'s one transaction.

Setup is offered exactly once and, while it runs, nothing else in the application answers. What it
does is small and complete: check every value it was given, then write the household, the
Founder and
the Founder's signed-in session, and record the act, inside one transaction. A refusal happens
before
the transaction opens, so `IDN-R05`'s "without creating anything" is not a promise about a rollback:
nothing was ever written.

The clock and the session secret are passed in rather than read: the domain reads no settings and no
system time (`PLAN.md` section 3), so a test pins the instant and the key.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from spendle.identity.application.ports import Database, PasswordHasher
from spendle.identity.domain.credentials import check_display_name, check_login_name, check_password
from spendle.identity.domain.households import (
    Household,
    check_household_name,
    check_household_time_zone,
    new_household,
)
from spendle.identity.domain.members import Member, new_founder
from spendle.identity.domain.sessions import Session, new_session
from spendle.identity.domain.tokens import new_token, token_hash
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id

#: `IDN-R51`: the act setup writes to the audit trail under this name.
SETUP_KIND = "setup"


@dataclass(frozen=True)
class SetupRequest:
    """What the setup page submits: `IDN-R02`'s five facts, and no currency (`IDN-R03`)."""

    household_name: str
    time_zone: str
    login_name: str
    display_name: str
    password: str


@dataclass(frozen=True)
class SignedIn:
    """What setup answers with: the household, the Founder, and the session it created.

    `session_token` and `csrf_token` are the two secrets the response hands the browser. They exist
    here and in no stored row: the session holds a hash of each (`IDN-R38`, `IDN-R41`).
    """

    household: Household
    member: Member
    session: Session
    session_token: str
    csrf_token: str


class SetUpHousehold:
    """`IDN-R02`: make the household, the Founder and one signed-in session, in one transaction."""

    def __init__(
        self,
        *,
        database: Database,
        hasher: PasswordHasher,
        clock: Clock,
        secret: bytes,
    ) -> None:
        self._database = database
        self._hasher = hasher
        self._clock = clock
        self._secret = secret

    async def __call__(self, request: SetupRequest) -> SignedIn:
        """Every value checked, then four rows written, or a refusal that wrote nothing."""
        household_name = check_household_name(request.household_name)
        time_zone = check_household_time_zone(request.time_zone)
        login_name = check_login_name(request.login_name)
        display_name = check_display_name(request.display_name)
        password = check_password(
            request.password, login_name=login_name, display_name=display_name
        )

        now = self._clock.now()
        household = new_household(
            id=new_id(self._clock), name=household_name, time_zone=time_zone, now=now
        )
        member = new_founder(
            id=new_id(self._clock),
            household_id=household.id,
            login_name=login_name,
            display_name=display_name,
            password_hash=self._hasher.hash(password),
            now=now,
        )
        session, session_token, csrf_token = self._new_session(
            household=household, member=member, now=now
        )

        async with self._database.repositories() as repositories:
            await repositories.households.add(household)
            await repositories.members.add(member)
            await repositories.sessions.add(session)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=household.id,
                acting_member_id=member.id,
                kind=SETUP_KIND,
                at=now,
                details={"household_name": household.name, "time_zone": household.time_zone},
            )
        return SignedIn(
            household=household,
            member=member,
            session=session,
            session_token=session_token,
            csrf_token=csrf_token,
        )

    def _new_session(
        self, *, household: Household, member: Member, now: datetime
    ) -> tuple[Session, str, str]:
        """One signed-in browser: `IDN-R02` creates it, `IDN-R38` keeps only the hashes."""
        session_token = new_token()
        csrf_token = new_token()
        session = new_session(
            id=new_id(self._clock),
            household_id=household.id,
            member_id=member.id,
            token_hash=token_hash(session_token, key=self._secret),
            csrf_hash=token_hash(csrf_token, key=self._secret),
            now=now,
        )
        return session, session_token, csrf_token
