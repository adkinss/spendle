"""Signing in, and the lockout that can refuse it: `IDN-R34`, `IDN-R35`, `IDN-R37`.

One refusal covers four causes — a login name that belongs to nobody, a password that is wrong, a
member who is deactivated, and an attempt inside a lockout — and this use case is written so that
they are one answer rather than four that look alike. The name is looked up, and the password is
verified whether or not there was anybody to verify it against (`verify_nobody`), so the refusal is
the same sentence with the same status whoever it was about.

A failed attempt is the one thing this leaves behind on purpose: `IDN-R35` counts it, and `IDN-R51`
records it. The refusal is therefore raised *after* the transaction has committed rather than from
inside it — raising through the block would roll the attempt back, and no fifth failure would ever
arrive. A locked attempt writes nothing at all, which is what lets the lock clear on its own.

The clock and the secret are passed in rather than read (`PLAN.md` section 3), so a test pins the
instant the lockout clears and the key the session tokens are hashed with.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from spendle.identity.application.ports import Database, PasswordHasher, Repositories
from spendle.identity.application.signed_in import SignedIn
from spendle.identity.domain.credentials import login_key
from spendle.identity.domain.errors import SetupRequired, SignInRefused
from spendle.identity.domain.households import Household
from spendle.identity.domain.members import Member
from spendle.identity.domain.sessions import new_session
from spendle.identity.domain.sign_in import (
    FAILURE_WINDOW,
    SignInAttempt,
    is_locked,
    locks_the_address,
    locks_the_login_name,
    new_attempt,
)
from spendle.identity.domain.tokens import new_token, token_hash
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id

#: `IDN-R51`: the three acts this use case writes to the audit trail.
SIGN_IN_KIND = "sign_in"
FAILED_SIGN_IN_KIND = "sign_in_failed"
LOCKOUT_KIND = "sign_in_lockout"


@dataclass(frozen=True)
class SignInRequest:
    """What the sign-in form submits (`IDN-R34`)."""

    login_name: str
    password: str


class SignIn:
    """`IDN-R34`: grant a session to the member whose login name and password these are."""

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

    async def __call__(self, request: SignInRequest, *, client_address: str) -> SignedIn:
        """A session, or the one refusal of `IDN-R34` and `IDN-R35`."""
        name = login_key(request.login_name)
        now = self._clock.now()
        signed_in: SignedIn | None = None

        async with self._database.repositories() as repositories:
            household = await repositories.households.the_one()
            if household is None:
                # Unreachable behind the gate of `IDN-R01`, and honest if it is ever reached.
                raise SetupRequired()
            failures = await repositories.sign_in_attempts.since(
                login_key=name, client_address=client_address, since=now - FAILURE_WINDOW
            )
            if not is_locked(failures, login_key=name, client_address=client_address, now=now):
                member = await repositories.members.find_by_login_key(
                    household_id=household.id, login_key=name
                )
                signed_in = await self._decide(
                    repositories,
                    household=household,
                    member=member,
                    name=name,
                    password=request.password,
                    client_address=client_address,
                    failures=failures,
                    now=now,
                )

        if signed_in is None:
            raise SignInRefused()
        return signed_in

    async def _decide(
        self,
        repositories: Repositories,
        *,
        household: Household,
        member: Member | None,
        name: str,
        password: str,
        client_address: str,
        failures: list[SignInAttempt],
        now: datetime,
    ) -> SignedIn | None:
        """Grant the session, or write the failure down and grant nothing."""
        if member is None or not member.is_active:
            self._hasher.verify_nobody(password)
        elif self._hasher.verify(member.password_hash, password):
            return await self._sign_in(
                repositories,
                household=household,
                member=member,
                name=name,
                client_address=client_address,
                now=now,
            )
        await self._record_failure(
            repositories,
            household=household,
            member=member,
            name=name,
            client_address=client_address,
            failures=failures,
            now=now,
        )
        return None

    async def _sign_in(
        self,
        repositories: Repositories,
        *,
        household: Household,
        member: Member,
        name: str,
        client_address: str,
        now: datetime,
    ) -> SignedIn:
        """`IDN-R37`: one session, and one record naming the member, the time and the address."""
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
        await repositories.sessions.add(session)
        await repositories.audit.record(
            id=new_id(self._clock),
            household_id=household.id,
            acting_member_id=member.id,
            kind=SIGN_IN_KIND,
            at=now,
            details={"login_key": name, "client_address": client_address},
        )
        return SignedIn(
            household=household,
            member=member,
            session=session,
            session_token=session_token,
            csrf_token=csrf_token,
        )

    async def _record_failure(
        self,
        repositories: Repositories,
        *,
        household: Household,
        member: Member | None,
        name: str,
        client_address: str,
        failures: list[SignInAttempt],
        now: datetime,
    ) -> None:
        """`IDN-R35`: count the failure, record it, and record the lockout it has just reached."""
        attempt = new_attempt(
            id=new_id(self._clock), login_key=name, client_address=client_address, now=now
        )
        await repositories.sign_in_attempts.add(attempt)
        await repositories.audit.record(
            id=new_id(self._clock),
            household_id=household.id,
            acting_member_id=None if member is None else member.id,
            kind=FAILED_SIGN_IN_KIND,
            at=now,
            details={"login_key": name, "client_address": client_address},
        )
        counted = [*failures, attempt]
        if locks_the_login_name(counted, login_key=name, now=now) or locks_the_address(
            counted, client_address=client_address, now=now
        ):
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=household.id,
                acting_member_id=None if member is None else member.id,
                kind=LOCKOUT_KIND,
                at=now,
                details={"login_key": name, "client_address": client_address},
            )
