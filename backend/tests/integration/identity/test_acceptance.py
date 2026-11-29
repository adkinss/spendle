"""Following a link: `IDN-S16` to `S20`, and the joining half of `S22` — `IDN-R23` to `IDN-R26`.

The receiver's side of an invitation, lived as a stranger lives it: the page at the link's address,
then the one form that makes the member. Nothing here is guarded by a session, because none exists
yet — `IDN-R23`'s acceptance is the act that makes one.

Two things in this file are decisions rather than quotations, and each is in the slice's note:

- **The four refused links are refused as a `404`.** `IDN-R24` wants one refusal for an unknown,
  expired, revoked or used link, and the taxonomy the API layer translates by says a thing the
  household cannot be asked for is `404`; the body, the status and the headers are identical for all
  four, which `IDN-S20` asserts rather than assumes.
- **Acceptance carries no per-session token.** `IDN-R41` is about a write made with an identity
  already signed in, and this request is the one that makes the identity: it is the reading slice
  1.4 recorded for sign-in, and it applies for the same reason.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.identity.adapters import tables
from spendle.identity.domain.links import INVITATION_LIFETIME
from spendle.identity.domain.members import MAX_MEMBERS
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: A token no invitation carries, which is what an unknown link is (`IDN-R24`, `IDN-S20`).
UNKNOWN_TOKEN = "no-invitation-has-this-token"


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


async def an_invitation(
    owner: httpx.AsyncClient, owner_token: str, *, role: str = "MEMBER"
) -> tuple[str, str]:
    """An invitation made the way an Owner makes one: its id, and the token its link carries."""
    created = await api.create_invitation(owner, role=role, token=owner_token)
    assert created.status_code == 201, created.text
    return created.json()["invitation"]["id"], created.json()["token"]


async def join(
    browser: httpx.AsyncClient, link_token: str, *, login_name: str = "alex"
) -> httpx.Response:
    """The form a member fills in at the link, with the display name their login name suggests."""
    return await api.accept_invitation(
        browser,
        link_token,
        login_name=login_name,
        display_name=login_name.title(),
        password=api.JOIN_PASSWORD,
    )


@pytest.mark.anyio
async def test_IDN_S16_a_pending_link_makes_the_member_the_session_and_the_accepted_state(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S16`, `IDN-R23`: one transaction writes the member, the acceptance and the session."""
    async with api.signed_in(app) as (owner, owner_token):
        _invite_id, link_token = await an_invitation(owner, owner_token)

        async with api.client(app) as browser:
            page = await api.read_invite_link(browser, link_token)

            assert page.status_code == 200
            assert page.json()["household_name"] == "The Smiths"
            assert page.json()["role"] == "MEMBER"
            assert page.json()["expires_at"] == (NOW + INVITATION_LIFETIME).isoformat()
            assert link_token not in page.text, "the page is not the place the token is shown"

            accepted = await join(browser, link_token)

            assert accepted.status_code == 201
            assert accepted.json()["member"]["login_name"] == "alex"
            assert accepted.json()["member"]["display_name"] == "Alex"
            assert accepted.json()["member"]["role"] == "MEMBER"
            assert accepted.json()["member"]["status"] == "ACTIVE"
            assert accepted.json()["csrf_token"]

            # `IDN-R39`, `IDN-R38`: the browser is handed a session cookie, and the row behind it
            # holds only a hash of the token the cookie carries.
            cookie = identity.session_cookie_header(accepted)
            assert "HttpOnly" in cookie
            assert "SameSite=lax" in cookie
            alex = await identity.member_row(database, "alex")
            held_sessions = await identity.session_rows(database)
            theirs = [row for row in held_sessions if row["member_id"] == alex["id"]]
            assert len(theirs) == 1
            assert theirs[0]["token_hash"] == identity.digest_of(
                database, identity.browser_token(browser)
            )

            # `IDN-R23`: the member and the invitation agree, and no plaintext password is stored.
            assert alex["password_hash"].startswith("$argon2id$")
            assert api.JOIN_PASSWORD not in alex["password_hash"]
            invitation = await identity.invitation_row(database, link_token)
            assert invitation["state"] == "ACCEPTED"
            assert invitation["accepted_at"] == NOW
            # `IDN-R51`: the act names the member it made and is recorded as the acceptance it is
            # rather than as a sign-in, so the only sign-in in the trail is the Owner's own.
            recorded = await identity.audit_rows(database, "invitation_accepted")
            assert len(recorded) == 1
            assert recorded[0]["acting_member_id"] == alex["id"]
            assert recorded[0]["at"] == NOW
            sam = (await identity.member_row(database, "sam"))["id"]
            sign_ins = await identity.audit_rows(database, "sign_in")
            assert [row["acting_member_id"] for row in sign_ins] == [sam]

            # The session works at once, as the member the invitation said (`IDN-R23`, `IDN-R48`).
            mine = await api.read_me(browser)
            assert mine.status_code == 200
            assert mine.json()["member"]["login_name"] == "alex"
            assert mine.json()["member"]["role"] == "MEMBER"
            assert mine.json()["household"]["name"] == "The Smiths"


@pytest.mark.anyio
async def test_IDN_S17_a_link_used_after_its_expiry_is_refused_and_creates_nothing(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S17`, `IDN-R21`: seven days on, the link is refused and no member is made."""
    async with api.signed_in(app) as (owner, owner_token):
        _invite_id, link_token = await an_invitation(owner, owner_token)
        await identity.age_invitation(
            database, token=link_token, created_at=NOW - INVITATION_LIFETIME
        )
        members_before = await identity.rows(database, tables.members)

        async with api.client(app) as browser:
            refused = await join(browser, link_token)

        assert refused.status_code == 404
        assert refused.json()["error"]["code"] == "link_refused"
        assert await identity.rows(database, tables.members) == members_before
        # Nothing about the use is written, so the invitation is exactly as it was (`IDN-R24`).
        assert (await identity.invitation_row(database, link_token))["state"] == "PENDING"


@pytest.mark.anyio
async def test_IDN_S18_a_revoked_link_is_refused_and_creates_nothing(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S18`, `IDN-R21`: revoking stops the link at once, and the refusal says nothing."""
    async with api.signed_in(app) as (owner, owner_token):
        invite_id, link_token = await an_invitation(owner, owner_token)
        revoked = await api.revoke_invitation(owner, invite_id, token=owner_token)
        assert revoked.status_code == 200
        members_before = await identity.rows(database, tables.members)

        async with api.client(app) as browser:
            refused = await join(browser, link_token)

        assert refused.status_code == 404
        assert refused.json()["error"]["code"] == "link_refused"
        assert await identity.rows(database, tables.members) == members_before
        assert (await identity.invitation_row(database, link_token))["state"] == "REVOKED"


@pytest.mark.anyio
async def test_IDN_S19_a_link_that_has_been_accepted_works_only_once(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S19`, `IDN-R23`, `IDN-R24`: the second submission is refused and makes nobody."""
    async with api.signed_in(app) as (owner, owner_token):
        _invite_id, link_token = await an_invitation(owner, owner_token)

        async with api.client(app) as first:
            assert (await join(first, link_token)).status_code == 201
        async with api.client(app) as second:
            refused = await join(second, link_token, login_name="sam2")

        assert refused.status_code == 404
        assert refused.json()["error"]["code"] == "link_refused"
        assert await identity.count(database, "members") == 2
        assert await identity.member_row(database, "alex")
        assert not [
            row
            for row in await identity.rows(database, tables.members)
            if row["login_name"] == "sam2"
        ]


@pytest.mark.anyio
async def test_IDN_S20_the_four_refused_links_are_one_answer(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S20`, `IDN-R24`: unknown, expired, revoked and used answer alike, and reveal nothing."""
    async with api.signed_in(app) as (owner, owner_token):
        _used_id, used_token = await an_invitation(owner, owner_token)
        _expired_id, expired_token = await an_invitation(owner, owner_token)
        revoked_id, revoked_token = await an_invitation(owner, owner_token)
        await identity.age_invitation(
            database, token=expired_token, created_at=NOW - INVITATION_LIFETIME
        )
        revoked = await api.revoke_invitation(owner, revoked_id, token=owner_token)
        assert revoked.status_code == 200
        async with api.client(app) as used:
            assert (await join(used, used_token)).status_code == 201

        links = {
            "unknown": UNKNOWN_TOKEN,
            "expired": expired_token,
            "revoked": revoked_token,
            "used": used_token,
        }
        pages: list[tuple[int, dict[str, object], list[str]]] = []
        submissions: list[tuple[int, dict[str, object], list[str]]] = []
        async with api.client(app) as stranger:
            for what, link in links.items():
                page = await api.read_invite_link(stranger, link)
                pages.append((page.status_code, page.json(), page.headers.get_list("set-cookie")))
                submitted = await join(stranger, link, login_name=f"late{what}")
                submissions.append(
                    (
                        submitted.status_code,
                        submitted.json(),
                        submitted.headers.get_list("set-cookie"),
                    )
                )

        # One answer for the page and one for the submission, identical in body, status and headers.
        assert all(page == pages[0] for page in pages), pages
        assert all(submission == submissions[0] for submission in submissions), submissions
        assert pages[0][0] == submissions[0][0] == 404
        assert (
            pages[0][1]
            == submissions[0][1]
            == {"error": {"code": "link_refused", "message": "This link cannot be used."}}
        )
        # `IDN-R24`: no state and no token is revealed, and no fourth member was made.
        assert await identity.count(database, "members") == 2


@pytest.mark.anyio
async def test_IDN_S22_a_latecomer_joins_with_the_invitations_role_and_never_as_an_owner(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S22`, `IDN-R25`, `IDN-R26`: the 25th member fits, and no link hands out ownership."""
    async with api.signed_in(app) as (owner, owner_token):
        for index in range(MAX_MEMBERS - 2):
            await identity.add_member(database, login_name=f"member{index}", created_at=NOW)
        assert await identity.count(database, "members") == MAX_MEMBERS - 1
        _first_id, first_token = await an_invitation(owner, owner_token, role="VIEWER")
        _second_id, second_token = await an_invitation(owner, owner_token, role="MEMBER")

        async with api.client(app) as browser:
            accepted = await join(browser, first_token)

            assert accepted.status_code == 201
            assert accepted.json()["member"]["role"] == "VIEWER"
            assert (await identity.member_row(database, "alex"))["role"] == "VIEWER"
            assert await identity.count(database, "members") == MAX_MEMBERS

            # `IDN-R25`: the household filled up between the two invitations, so the second link is
            # refused in the one sentence of `IDN-R24` and the 26th member is not made.
            refused = await join(browser, second_token, login_name="late")
            assert refused.status_code == 404
            assert refused.json()["error"]["code"] == "link_refused"
            assert await identity.count(database, "members") == MAX_MEMBERS

        # `IDN-R26`: a link may not carry ownership, and `IDN-R22` refuses one in a full household.
        as_owner = await api.create_invitation(owner, role="OWNER", token=owner_token)
        assert as_owner.status_code == 422
        assert as_owner.json()["error"]["code"] == "invitation_role"
        full = await api.create_invitation(owner, role="MEMBER", token=owner_token)
        assert full.status_code == 409
        assert full.json()["error"]["code"] == "invitation_limit"
        assert await identity.count(database, "invites") == 2


@pytest.mark.anyio
async def test_IDN_R23_a_form_that_cannot_mean_anything_leaves_the_link_pending(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R14` to `IDN-R16`, `IDN-R23`: every refused form writes neither a member nor a state."""
    async with api.signed_in(app) as (owner, owner_token):
        _invite_id, link_token = await an_invitation(owner, owner_token)
        members_before = await identity.rows(database, tables.members)
        forms = [
            # `IDN-R14`: a login name that is too short.
            ("invalid_login_name", "ab", "Ab", api.JOIN_PASSWORD),
            # `IDN-R15`: a login name that is an email address.
            ("invalid_login_name", "alex@example.com", "Alex", api.JOIN_PASSWORD),
            # `IDN-R14`: a login name already in use here, whichever case it is typed in.
            ("invalid_login_name", "Sam", "Sam Two", api.JOIN_PASSWORD),
            # `IDN-R16`: a password of eleven characters.
            ("invalid_password", "alex", "Alex", "eleven-char"),
            # `IDN-R16`: a password that is the display name.
            ("invalid_password", "alex", "Passphrase!", "passphrase!"),
            # `IDN-R06`: a display name of nothing but space.
            ("invalid_display_name", "alex", "   ", api.JOIN_PASSWORD),
        ]

        async with api.client(app) as browser:
            for refusal, login_name, display_name, password in forms:
                refused = await api.accept_invitation(
                    browser,
                    link_token,
                    login_name=login_name,
                    display_name=display_name,
                    password=password,
                )
                assert refused.status_code == 422, refused.text
                assert refused.json()["error"]["code"] == refusal
                assert refused.json()["error"]["field"]

        assert await identity.rows(database, tables.members) == members_before
        assert await identity.count(database, "sessions") == 1
        assert (await identity.invitation_row(database, link_token))["state"] == "PENDING"


@pytest.mark.anyio
async def test_IDN_R41_joining_hands_back_a_readable_copy_of_the_session_token(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R41`: the session a member joins with is usable from a reloaded tab."""
    async with api.signed_in(app) as (owner, owner_token):
        _invite_id, link_token = await an_invitation(owner, owner_token)

    async with api.client(app) as browser:
        accepted = await join(browser, link_token)

        assert accepted.status_code == 201, accepted.text
        cookie = identity.csrf_cookie_header(accepted)
        assert "httponly" not in cookie.lower(), "the token is the one a script has to read"
        assert "samesite=lax" in cookie.lower()
        assert browser.cookies.get(api.CSRF_COOKIE) == api.csrf_token_of(accepted)
