"""The recovery command's use case: `IDN-R32` and `IDN-R33`.

A household whose Owner cannot sign in has no way back in through the application, and by design
there is no route that would give it one: `IDN-R33` asks the command to work with neither a session
nor a password. So this is a use case the command line calls, not a route — it reads the one
household directly and asks nothing of the request that is not there.

`IDN-R32` names the member it may act for: an `ACTIVE` Owner, by login name. Everything else — a
`MEMBER`, a `VIEWER`, a deactivated Owner, a login name nobody holds — is one refusal, and it is
raised before a row is written, so a refused recovery stores nothing at all. The link it makes names
no creator, because the command has no member behind it; the act is recorded once, as the command,
with the recovered Owner as the member it was about (`IDN-S27` counts one record).
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.identity.application.ports import Database
from spendle.identity.domain.credentials import login_key
from spendle.identity.domain.errors import RecoveryRefused, SetupRequired
from spendle.identity.domain.links import ResetLink, new_reset_link
from spendle.identity.domain.members import Member, require_a_recoverable_owner
from spendle.identity.domain.tokens import new_token, token_hash
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id

#: `IDN-R51`: the act the command writes to the audit trail, which `IDN-S27` counts once.
RECOVERY_KIND = "recovery_run"


@dataclass(frozen=True)
class RecoveredOwner:
    """`IDN-R32`: the Owner the command recovered, the link it printed, and the token it showed."""

    member: Member
    reset: ResetLink
    token: str


class RecoverOwner:
    """`IDN-R32`: a fresh reset link for the named `ACTIVE` Owner, or the refusal that stops it."""

    def __init__(self, *, database: Database, clock: Clock, secret: bytes) -> None:
        self._database = database
        self._clock = clock
        self._secret = secret

    async def __call__(self, login_name: str) -> RecoveredOwner:
        """The Owner, the link and its one showing of the token, or the refusal that made none."""
        name = login_key(login_name)
        now = self._clock.now()
        token = new_token()

        async with self._database.repositories() as repositories:
            household = await repositories.households.the_one()
            if household is None:
                raise SetupRequired()
            member = await repositories.members.find_by_login_key(
                household_id=household.id, login_key=name
            )
            if member is None:
                raise RecoveryRefused()
            require_a_recoverable_owner(member)
            reset = new_reset_link(
                id=new_id(self._clock),
                household_id=household.id,
                member_id=member.id,
                created_by=None,
                token_hash=token_hash(token, key=self._secret),
                now=now,
            )
            await repositories.resets.add(reset)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=household.id,
                acting_member_id=member.id,
                kind=RECOVERY_KIND,
                at=now,
                details={"login_name": member.login_name},
            )
        return RecoveredOwner(member=member, reset=reset, token=token)
