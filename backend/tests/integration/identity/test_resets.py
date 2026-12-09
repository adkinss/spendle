"""Reset links, the ask that needs no session, and the new password: `IDN-S23` to `S26`.

The real HTTP layer the entrypoint builds, over a database the migrations made, with the clock
handed in (`FCT-R03`). Each scenario is lived as a client lives it — the Owner who makes a link, the
member who follows it, and the stranger who asks because they cannot sign in — and what a request
wrote is read out of the tables rather than trusted from a status code.

Four things in this file are decisions rather than quotations, and each is in the slice's note:

- **An ask and a request are two different things.** `IDN-R31` limits asks per client address and
  shows an Owner the requests. The ask is a counter that names no member, so the count cannot answer
  whether a login name exists; the request is the pending state an Owner acts on, one per member.
- **A refused ask writes nothing at all**, the way a locked sign-in attempt writes nothing
  (`IDN-R35`): were the fourth ask recorded, the window would move forward with every attempt and
  never clear.
- **The link is read before the form is checked.** The password's own rule (`IDN-R16`) needs the
  member behind the link, so a dead link is refused before a password is judged — which is what
  `IDN-S25` asks for, and it is the one place this slice differs from the acceptance of an
  invitation, where the form is checked first.
- **Using a link ends every session and then makes one, and the act is recorded once** as
  `reset_used`: `IDN-R51` lists "each reset ... used", and the session is part of that act, the way
  1.6 settled the acceptance of an invitation.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.identity.domain.links import RESET_LIFETIME
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: A token no reset link carries, which is what an unknown link is (`IDN-R30`).
UNKNOWN_TOKEN = "no-reset-link-has-this-token"
#: `IDN-R24`'s sentence, which a dead reset link answers with (`IDN-R30`).
LINK_REFUSED = "This link cannot be used."
#: `IDN-R31`'s answer, word for word from the approved `sign-in.html` (`docs/mocks/phase-01`): the
#: one answer an ask gets, whether the login name exists, and whether the ask was recorded at all.
ASK_ANSWER = (
    "If that login name belongs to a member of this household, an Owner can create a reset link for"
    " them. Spendle sends no email, so ask an Owner directly if nothing arrives."
)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database, clock=clock)


async def a_reset_link(
    owner: httpx.AsyncClient, owner_token: str, *, member_id: str
) -> tuple[dict[str, object], str]:
    """A reset link made the way an Owner makes one: its facts, and the token its link carries."""
    created = await api.create_reset_link(owner, member_id, token=owner_token)
    assert created.status_code == 201, created.text
    return created.json()["reset"], created.json()["token"]


@pytest.mark.anyio
async def test_IDN_S23_an_owner_makes_a_reset_link_and_the_token_is_shown_once(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S23`, `IDN-R27`, `IDN-R28`: one reset, one hour, one showing of its token."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await identity.add_member(database, login_name="alex", created_at=NOW)
        sam = (await identity.member_row(database, "sam"))["id"]

        made, reset_token = await a_reset_link(owner, owner_token, member_id=alex)

        assert made["member_id"] == alex
        assert made["created_by"] == sam
        assert made["created_at"] == NOW.isoformat()
        assert made["expires_at"] == (NOW + RESET_LIFETIME).isoformat()
        assert made["used_at"] is None
        assert reset_token

        held = await identity.reset_rows(database)
        assert len(held) == 1
        assert held[0]["id"] == made["id"]
        assert held[0]["member_id"] == alex
        assert held[0]["created_by_member_id"] == sam
        assert held[0]["expires_at"] == NOW + RESET_LIFETIME
        # `IDN-R27`: a hash of the token is stored, and the token itself is in no column at all.
        assert held[0]["token_hash"] == identity.digest_of(database, reset_token)
        assert reset_token not in " | ".join(str(value) for value in held[0].values())

        # `IDN-R51`: the act is in the trail, with the Owner behind it and the time it happened.
        recorded = await identity.audit_rows(database, "reset_created")
        assert len(recorded) == 1
        assert recorded[0]["acting_member_id"] == sam
        assert recorded[0]["at"] == NOW
        assert recorded[0]["details"] == {"member_id": alex}

        # `IDN-R27`: the token is shown once, so no later read of the household carries it.
        listed = await api.read_members(owner)
        assert reset_token not in listed.text


@pytest.mark.anyio
async def test_IDN_R27_only_an_owner_makes_a_reset_link_and_only_for_a_member_of_the_household(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R11`, `IDN-R27`, `IDN-R50`: an Owner's act, about a member this household holds."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await identity.add_member(database, login_name="alex", created_at=NOW)

        async with api.joined(app, login_name="alex") as (member_browser, member_token):
            refused = await api.create_reset_link(member_browser, alex, token=member_token)
            assert refused.status_code == 403
            assert refused.json()["error"]["code"] == "forbidden"
            # `IDN-R50`, section 6: the refusal names the role that may act, and carries no data
            # about the member.
            assert "Only an Owner" in refused.json()["error"]["message"]
            assert "MEMBER" not in refused.json()["error"]["message"]
            assert "alex" not in refused.text

        missing = await api.create_reset_link(owner, str(uuid.uuid4()), token=owner_token)
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "member_not_found"

        # `IDN-R41`: it is a write, so it carries the session's own token.
        without_token = await api.create_reset_link(owner, alex, token=None)
        assert without_token.status_code == 403
        assert without_token.json()["error"]["code"] == "cross_site_refused"

        assert await identity.count(database, "resets") == 0


@pytest.mark.anyio
async def test_IDN_S24_using_a_link_sets_the_password_ends_the_sessions_and_signs_the_member_in(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S24`, `IDN-R29`: the new password works, and the open browsers are ended."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await identity.add_member(database, login_name="alex", created_at=NOW)
        made, reset_token = await a_reset_link(owner, owner_token, member_id=alex)

        async with (
            api.joined(app, login_name="alex") as (first, _first_token),
            api.joined(app, login_name="alex") as (second, _second_token),
        ):
            before = [
                str(row["id"])
                for row in await identity.session_rows(database)
                if row["member_id"] == alex
            ]
            assert len(before) == 2

            async with api.client(app) as browser:
                # `IDN-R29`: the page names the household and the member, and until when.
                page = await api.read_reset_link(browser, reset_token)
                assert page.status_code == 200
                assert page.json() == {
                    "household_name": "The Smiths",
                    "display_name": "Alex",
                    "expires_at": (NOW + RESET_LIFETIME).isoformat(),
                }

                used = await api.set_password_from_reset(
                    browser, reset_token, new_password=api.RESET_PASSWORD
                )
                assert used.status_code == 200
                assert api.csrf_token_of(used)
                assert used.json()["member"]["id"] == alex
                me = await api.read_me(browser)
                assert me.status_code == 200
                assert me.json()["member"]["login_name"] == "alex"

            # `IDN-R29`, `IDN-R42`: the two sessions are ended, and refused the way an ended one is.
            for ended in (first, second):
                refused = await api.read_me(ended)
                assert refused.status_code == 401
                assert refused.json()["error"]["code"] == "session_expired"

            remaining = {str(row["id"]) for row in await identity.session_rows(database)}
            assert remaining.isdisjoint(before)
            assert len(remaining) == 2

        held = await identity.reset_row(database, reset_token)
        assert held["used_at"] == NOW
        assert held["id"] == made["id"]
        recorded = await identity.audit_rows(database, "reset_used")
        assert len(recorded) == 1
        assert recorded[0]["acting_member_id"] == alex
        assert recorded[0]["at"] == NOW

    # The new password signs in, and the old one does not.
    async with api.client(app) as fresh:
        assert (
            await api.sign_in(fresh, login_name="alex", password=api.RESET_PASSWORD)
        ).status_code == 200
    async with api.client(app) as stale:
        refused = await api.sign_in(stale, login_name="alex", password=api.PASSWORD)
        assert refused.status_code == 401
        assert refused.json()["error"]["code"] == "sign_in_refused"


@pytest.mark.anyio
async def test_IDN_S25_a_link_used_after_an_hour_is_refused_and_the_old_password_still_works(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S25`, `IDN-R28`: an expired link is the generic refusal and nothing changes."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await identity.add_member(database, login_name="alex", created_at=NOW)
        _, reset_token = await a_reset_link(owner, owner_token, member_id=alex)

        # The link was made an hour ago, so it has reached its expiry (`IDN-R28`).
        await identity.age_reset(database, token=reset_token, created_at=NOW - RESET_LIFETIME)

        async with api.client(app) as browser:
            trail = await identity.audit_rows(database)
            expired = await api.read_reset_link(browser, reset_token)
            unknown = await api.read_reset_link(browser, UNKNOWN_TOKEN)
            assert expired.status_code == 404
            assert expired.json() == {"error": {"code": "link_refused", "message": LINK_REFUSED}}
            # `IDN-R30`: an expired link and one nobody holds are one answer, not two.
            assert expired.json() == unknown.json()
            assert expired.headers["content-type"] == unknown.headers["content-type"]

            late = await api.set_password_from_reset(
                browser, reset_token, new_password=api.RESET_PASSWORD
            )
            assert (late.status_code, late.json()) == (expired.status_code, expired.json())

            # Nothing was signed in by either refusal, and no session was made (`IDN-R29`).
            assert (await api.read_me(browser)).status_code == 401

        assert await identity.count(database, "sessions") == 1
        held = await identity.reset_row(database, reset_token)
        assert held["used_at"] is None
        # Reading the page and sending the form wrote nothing at all: the trail is what it was, and
        # no `reset_used` is in it.
        assert await identity.audit_rows(database) == trail
        assert await identity.audit_rows(database, "reset_used") == []

    # The old password still works, and the one the refused attempt carried was not set.
    async with api.client(app) as fresh:
        assert (
            await api.sign_in(fresh, login_name="alex", password=api.PASSWORD)
        ).status_code == 200
    async with api.client(app) as attempted:
        refused = await api.sign_in(attempted, login_name="alex", password=api.RESET_PASSWORD)
        assert refused.status_code == 401


@pytest.mark.anyio
async def test_IDN_S26_an_ask_answers_the_same_whether_the_name_exists_and_is_three_an_hour(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S26`, `IDN-R31`: one answer for every ask, three an hour from one address."""
    async with api.signed_in(app) as (_owner, _owner_token):
        alex = await identity.add_member(database, login_name="alex", created_at=NOW)

        async with api.client(app) as stranger:
            held = await api.ask_for_reset(stranger, login_name="alex")
            ghost = await api.ask_for_reset(stranger, login_name="nobody")
            again = await api.ask_for_reset(stranger, login_name="nobody")
            third = await api.ask_for_reset(stranger, login_name="alex")
            refused = await api.ask_for_reset(stranger, login_name="alex")

            assert held.status_code == 200
            assert held.json() == {"status": "asked", "message": ASK_ANSWER}
            # `IDN-R31`: the answer for a name that exists and the answer for one that does not are
            # the same answer, and a refused fourth ask gives it too.
            for answer in (ghost, again, third, refused):
                assert (answer.status_code, answer.json()) == (held.status_code, held.json())
            assert "token" not in held.text

        # The asks are the counter: the three that were taken are written, the refused one is not,
        # so the window clears on its own (`IDN-R35`'s reading, applied to `IDN-R31`).
        asks = await identity.reset_ask_rows(database)
        assert [row["client_address"] for row in asks] == [api.CLIENT_ADDRESS] * 3
        assert [row["requested_at"] for row in asks] == [NOW] * 3

        # Only the asks that named a member became requests, and only one of them, though alex was
        # asked for twice: a pending request belongs to a member, not to an ask.
        requests = await identity.reset_request_rows(database)
        assert len(requests) == 1
        assert requests[0]["member_id"] == alex
        assert requests[0]["requested_at"] == NOW
        assert requests[0]["fulfilled_at"] is None

        recorded = await identity.audit_rows(database, "reset_requested")
        assert len(recorded) == 1
        assert recorded[0]["acting_member_id"] is None
        assert recorded[0]["at"] == NOW


@pytest.mark.anyio
async def test_IDN_R31_an_owner_turns_a_pending_request_into_a_link_and_the_request_is_fulfilled(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R31`, `IDN-R27`: the Owner sees the ask, answers it once, and the link works."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await identity.add_member(database, login_name="alex", created_at=NOW)
        sam = (await identity.member_row(database, "sam"))["id"]

        async with api.client(app) as stranger:
            assert (await api.ask_for_reset(stranger, login_name="alex")).status_code == 200

        async with api.joined(app, login_name="alex") as (member_browser, _member_token):
            refused = await api.read_reset_requests(member_browser)
            assert refused.status_code == 403
            assert refused.json()["error"]["code"] == "forbidden"

        listed = await api.read_reset_requests(owner)
        assert listed.status_code == 200
        held = listed.json()["requests"]
        assert len(held) == 1
        assert held[0]["member_id"] == alex
        assert held[0]["login_name"] == "alex"
        assert held[0]["display_name"] == "Alex"
        assert held[0]["requested_at"] == NOW.isoformat()

        made = await api.fulfil_reset_request(owner, held[0]["id"], token=owner_token)
        assert made.status_code == 201
        assert made.json()["reset"]["created_by"] == sam
        resets = await identity.reset_rows(database)
        assert len(resets) == 1
        assert resets[0]["token_hash"] == identity.digest_of(database, made.json()["token"])
        assert (await identity.reset_request_rows(database))[0]["fulfilled_at"] == NOW

        # The request is no longer pending, and it cannot be answered twice.
        assert (await api.read_reset_requests(owner)).json()["requests"] == []
        twice = await api.fulfil_reset_request(owner, held[0]["id"], token=owner_token)
        assert twice.status_code == 409
        assert twice.json()["error"]["code"] == "conflict"
        assert await identity.count(database, "resets") == 1

        # A request id that names nothing is a `404`, the way an invitation's is (`IDN-R21`).
        missing = await api.fulfil_reset_request(owner, str(uuid.uuid4()), token=owner_token)
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "reset_request_not_found"

        # `IDN-R27`: the link the Owner made from the ask is the one the member follows.
        async with api.client(app) as browser:
            assert (await api.read_reset_link(browser, made.json()["token"])).status_code == 200
            used = await api.set_password_from_reset(
                browser, made.json()["token"], new_password=api.RESET_PASSWORD
            )
            assert used.status_code == 200
            assert used.json()["member"]["login_name"] == "alex"


@pytest.mark.anyio
async def test_IDN_R41_setting_a_password_hands_back_a_readable_copy_of_the_session_token(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R41`: the session a reset link makes is usable from a reloaded tab, too."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await identity.add_member(database, login_name="alex", created_at=NOW)
        _made, reset_token = await a_reset_link(owner, owner_token, member_id=alex)

    async with api.client(app) as browser:
        used = await api.set_password_from_reset(
            browser, reset_token, new_password=api.RESET_PASSWORD
        )

        assert used.status_code == 200, used.text
        cookie = identity.csrf_cookie_header(used)
        assert "httponly" not in cookie.lower(), "the token is the one a script has to read"
        assert "samesite=lax" in cookie.lower()
        assert browser.cookies.get(api.CSRF_COOKIE) == api.csrf_token_of(used)
