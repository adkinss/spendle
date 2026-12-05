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

from spendle.identity.application.ports import Database, PasswordHasher
from spendle.identity.application.signed_in import SignedIn, start_session
from spendle.identity.domain.credentials import check_display_name, check_login_name, check_password
from spendle.identity.domain.households import (
    DEFAULT_BACKUP_HOUR,
    DEFAULT_SYNC_HOUR,
    check_household_name,
    check_household_time_zone,
    new_household,
)
from spendle.identity.domain.members import new_founder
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


class SetUpHousehold:
    """`IDN-R02`: make the household, the Founder and one signed-in session, in one transaction."""

    def __init__(
        self,
        *,
        database: Database,
        hasher: PasswordHasher,
        clock: Clock,
        secret: bytes,
        default_sync_hour: int = DEFAULT_SYNC_HOUR,
        default_backup_hour: int = DEFAULT_BACKUP_HOUR,
    ) -> None:
        self._database = database
        self._hasher = hasher
        self._clock = clock
        self._secret = secret
        # `SYN-R21`: the hour the household starts with, which is the instance's own default. It is
        # a setting rather than a form field, because the setup page of `IDN-R02` has five facts and
        # an Owner changes this one afterwards (`IDN-R11`).
        self._default_sync_hour = default_sync_hour
        # `OPS-R18`: the same for the hour the daily backup runs at, which no job reads until slice
        # 9.4's worker does — and which is a household setting from the moment the row exists.
        self._default_backup_hour = default_backup_hour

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
            id=new_id(self._clock),
            name=household_name,
            time_zone=time_zone,
            now=now,
            sync_hour=self._default_sync_hour,
            backup_hour=self._default_backup_hour,
        )
        member = new_founder(
            id=new_id(self._clock),
            household_id=household.id,
            login_name=login_name,
            display_name=display_name,
            password_hash=self._hasher.hash(password),
            now=now,
        )

        async with self._database.repositories() as repositories:
            await repositories.households.add(household)
            await repositories.members.add(member)
            # `CAT-R03`: the household's first categories, written in this very transaction — so a
            # household cannot exist without a set, and a set cannot exist without a household.
            await repositories.starting.add_the_default_set(household_id=household.id, at=now)
            signed_in = await start_session(
                repositories,
                clock=self._clock,
                secret=self._secret,
                household=household,
                member=member,
                now=now,
                kind=SETUP_KIND,
                details={"household_name": household.name, "time_zone": household.time_zone},
            )
        return signed_in
