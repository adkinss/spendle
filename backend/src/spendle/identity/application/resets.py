"""An Owner's reset links, the ask, the request, and using a link: `IDN-R27` to `IDN-R31`.

Three things live here and one rule binds them. A member who cannot sign in *asks* (`IDN-R31`);
the ask is counted against their client address and recorded as a pending request an Owner sees; an
Owner turns that request — or any member at all — into a *link* (`IDN-R27`); and the member who
follows the link sets a password and is signed in (`IDN-R29`).

Two refusals are deliberate. The ask answers nothing: whether the login name exists, whether a
request was written, and whether the ask was refused by the limit all produce one answer, because
the limit counts asks from the address and never the names they were about. And a dead link is one
`LinkRefused` for an unknown token, an expired one and one already used (`IDN-R30` asks for
`IDN-R24`'s generic refusal), with a deactivated member refused the same way, because a link that
signed one in would undo the deactivation (`IDN-R42`, `IDN-R46`).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime

from spendle.identity.application.ports import Database, PasswordHasher, Repositories
from spendle.identity.application.signed_in import SignedIn, start_session
from spendle.identity.application.who_is_asking import Asking
from spendle.identity.domain.credentials import check_password, compared_name
from spendle.identity.domain.errors import (
    LinkRefused,
    MemberNotFound,
    ResetRequestNotFound,
    SetupRequired,
)
from spendle.identity.domain.households import Household
from spendle.identity.domain.links import (
    ASK_WINDOW,
    ResetLink,
    ResetRequest,
    fulfil_reset_request,
    new_ask,
    new_reset_link,
    new_reset_request,
    over_the_ask_limit,
    require_a_live_link,
    use_reset_link,
)
from spendle.identity.domain.members import Member, require_an_owner_who_may_act
from spendle.identity.domain.tokens import new_token, token_hash
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id

#: `IDN-R51`: the three acts these use cases write to the audit trail.
RESET_REQUESTED_KIND = "reset_requested"
RESET_CREATED_KIND = "reset_created"
RESET_USED_KIND = "reset_used"


@dataclass(frozen=True)
class ResetLinkShown:
    """`IDN-R27`: a reset link, and the token of the link that carries it, shown once."""

    reset: ResetLink
    token: str


@dataclass(frozen=True)
class ResetRequestAsSeen:
    """`IDN-R31`: a pending request, and the member whose it is, as an Owner reads it."""

    request: ResetRequest
    member: Member


@dataclass(frozen=True)
class ResetPage:
    """`IDN-R29`: what the new-password page is shown before the form is filled in."""

    household_name: str
    display_name: str
    expires_at: datetime


class CreateResetLink:
    """`IDN-R27`, `IDN-R28`: an active Owner makes a one-time link for a member of the household."""

    def __init__(self, *, database: Database, clock: Clock, secret: bytes) -> None:
        self._database = database
        self._clock = clock
        self._secret = secret

    async def __call__(self, *, asking: Asking, member_id: str) -> ResetLinkShown:
        """The link and the one showing of its token, or the refusal that stopped it."""
        require_an_owner_who_may_act(asking.member)
        now = self._clock.now()
        token = new_token()

        async with self._database.repositories() as repositories:
            member = await repositories.members.find_by_id(member_id)
            if member is None or member.household_id != asking.household.id:
                raise MemberNotFound()
            reset = new_reset_link(
                id=new_id(self._clock),
                household_id=asking.household.id,
                member_id=member.id,
                created_by=asking.member.id,
                token_hash=token_hash(token, key=self._secret),
                now=now,
            )
            await repositories.resets.add(reset)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=asking.household.id,
                acting_member_id=asking.member.id,
                kind=RESET_CREATED_KIND,
                at=now,
                details={"member_id": member.id},
            )
        return ResetLinkShown(reset=reset, token=token)


class FulfilResetRequest:
    """`IDN-R31`: an active Owner turns one pending request into a link for the member who asked."""

    def __init__(self, *, database: Database, clock: Clock, secret: bytes) -> None:
        self._database = database
        self._clock = clock
        self._secret = secret

    async def __call__(self, *, asking: Asking, request_id: str) -> ResetLinkShown:
        """The link and the one showing of its token, or the refusal that says why not."""
        require_an_owner_who_may_act(asking.member)
        now = self._clock.now()
        token = new_token()

        async with self._database.repositories() as repositories:
            held = await repositories.resets.find_request(request_id)
            if held is None or held.household_id != asking.household.id:
                raise ResetRequestNotFound()
            # `IDN-R31`: only a pending request is answered, and answering it is what takes it off
            # the Owner's screen.
            answered = fulfil_reset_request(held, now=now)
            reset = new_reset_link(
                id=new_id(self._clock),
                household_id=asking.household.id,
                member_id=answered.member_id,
                created_by=asking.member.id,
                token_hash=token_hash(token, key=self._secret),
                now=now,
            )
            await repositories.resets.add(reset)
            await repositories.resets.fulfil_request(answered.id, at=now)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=asking.household.id,
                acting_member_id=asking.member.id,
                kind=RESET_CREATED_KIND,
                at=now,
                details={"member_id": answered.member_id, "request_id": answered.id},
            )
        return ResetLinkShown(reset=reset, token=token)


class ReadResetRequests:
    """`IDN-R31`: the requests no Owner has answered yet, with the member each belongs to."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, asking: Asking) -> list[ResetRequestAsSeen]:
        """The pending requests, oldest first, as the members screen draws them."""
        require_an_owner_who_may_act(asking.member)
        async with self._database.repositories() as repositories:
            held = await repositories.resets.pending_requests(asking.household.id)
            members = {
                member.id: member
                for member in await repositories.members.all_in(asking.household.id)
            }
        return [
            ResetRequestAsSeen(request=request, member=members[request.member_id])
            for request in held
            if request.member_id in members
        ]


class AskForReset:
    """`IDN-R31`: a member who cannot sign in asks, and nothing in the answer says what happened.

    Three outcomes are one answer, and the route is what writes that answer: the login name was held
    and a request was written; the login name was held and a request was already pending; the login
    name was held by nobody, or this address had already asked three times inside the hour. Nothing
    is returned here at all, which is what makes that impossible to get wrong at the edge.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, login_name: str, client_address: str) -> None:
        """Record the ask, and the request it makes when it named an active member."""
        now = self._clock.now()
        name = compared_name(login_name)

        async with self._database.repositories() as repositories:
            household = await repositories.households.the_one()
            if household is None:
                # Unreachable behind the gate of `IDN-R01`, and honest if it is ever reached.
                raise SetupRequired()
            asks = await repositories.resets.asks_since(
                client_address=client_address, since=now - ASK_WINDOW
            )
            if over_the_ask_limit(asks, client_address=client_address, now=now):
                # A refused ask writes nothing, exactly as a locked sign-in attempt writes nothing:
                # a row here would move the window forward with every attempt and never clear
                # (`IDN-R35`'s reading, applied to `IDN-R31`).
                return
            await repositories.resets.add_ask(
                new_ask(id=new_id(self._clock), client_address=client_address, now=now)
            )
            member = await repositories.members.find_by_login_key(
                household_id=household.id, login_key=name
            )
            # `IDN-R31`: the request belongs to a member who cannot sign in but may sign in again. A
            # deactivated member is restored by reactivating them (`IDN-R46`), not by a link.
            if member is None or not member.is_active:
                return
            request = new_reset_request(
                id=new_id(self._clock),
                household_id=household.id,
                member_id=member.id,
                now=now,
            )
            if not await repositories.resets.add_request(request):
                # The member already holds a pending request, so there is nothing new to record.
                return
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=household.id,
                acting_member_id=None,
                kind=RESET_REQUESTED_KIND,
                at=now,
                details={"member_id": member.id},
            )


class ReadResetLink:
    """`IDN-R29`, `IDN-R30`: the page at a link's address, or the one refusal for any dead link."""

    def __init__(self, *, database: Database, clock: Clock, secret: bytes) -> None:
        self._database = database
        self._clock = clock
        self._secret = secret

    async def __call__(self, reset_token: str) -> ResetPage:
        """Whose household, whose member and until when, or `LinkRefused`."""
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            household, link, member = await _live_reset(
                repositories, reset_token, now=now, secret=self._secret
            )
        return ResetPage(
            household_name=household.name,
            display_name=member.display_name,
            expires_at=link.expires_at,
        )


class SetPasswordFromReset:
    """`IDN-R29`: set the new password, end every session of the member, and sign them in once.

    One `repositories()` block, because the three are one act: the link is used, the password is
    written, and the sessions the member is signed in on end — `SPD-R15`'s ending, which is what
    `IDN-R29` means by "every session of that member". The session this act makes is made after
    them, so the browser that set the password is the one that is signed in.
    """

    def __init__(
        self, *, database: Database, hasher: PasswordHasher, clock: Clock, secret: bytes
    ) -> None:
        self._database = database
        self._hasher = hasher
        self._clock = clock
        self._secret = secret

    async def __call__(self, reset_token: str, *, new_password: str) -> SignedIn:
        """The member, signed in, or the refusal that says why the link made nobody."""
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            household, link, member = await _live_reset(
                repositories, reset_token, now=now, secret=self._secret
            )
            # `IDN-R16`, and after the link rather than before it: the rule needs the member's own
            # names, and a dead link must refuse the same way whatever the form held.
            wanted = check_password(
                new_password, login_name=member.login_name, display_name=member.display_name
            )
            used = use_reset_link(link, now=now)
            await repositories.resets.mark_used(used.id, at=now)
            changed = replace(member, password_hash=self._hasher.hash(wanted))
            await repositories.members.set_password_hash(
                changed.id, password_hash=changed.password_hash
            )
            await repositories.sessions.remove_sessions(changed.id)
            return await start_session(
                repositories,
                clock=self._clock,
                secret=self._secret,
                household=household,
                member=changed,
                now=now,
                kind=RESET_USED_KIND,
                details={"login_name": changed.login_name},
            )


async def _live_reset(
    repositories: Repositories, reset_token: str, *, now: datetime, secret: bytes
) -> tuple[Household, ResetLink, Member]:
    """The household, link and member a token names, or the one refusal of `IDN-R30`.

    A token nobody holds, one past its hour and one already used are one refusal, which is what
    `IDN-R30` hands to `IDN-R24`; a deactivated member's link is refused with them, because a link
    that signed a deactivated member in would undo the deactivation (`IDN-R42`, `IDN-R46`).
    """
    household = await repositories.households.the_one()
    link = await repositories.resets.find_by_token_hash(token_hash(reset_token, key=secret))
    if household is None or link is None or link.household_id != household.id:
        raise LinkRefused()
    require_a_live_link(link, now=now)
    member = await repositories.members.find_by_id(link.member_id)
    if member is None or not member.is_active:
        raise LinkRefused()
    return household, link, member
