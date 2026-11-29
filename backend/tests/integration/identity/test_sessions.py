"""Sessions, the token a write carries and the end of one: `IDN-S36`, `S38` to `S41` (slice 1.5).

The real HTTP layer, the real database and the clock handed in. A session's age is written on its
own row (`tests/support/identity.age_session`), because every use refreshes the idle clock, and a
test cannot wait fourteen days.

Two things in this file are decisions rather than quotations, and both are in the slice's note:

- **The current session is ended by signing out, not from the list.** `IDN-R43` lets a member end
  any one of their sessions or all others; the screen of the approved `sessions.html` names the
  session being used rather than offering a control for it (decision 7 of the mock sheet), so
  `DELETE /api/me/sessions/{id}` answers `409 current_session` for it, and signing out is the way.
- **A wrong current password is a field refusal.** Changing a password requires it (`IDN-R18`), and
  a member who mistypes it is a form mistake rather than a request without an identity, so it is a
  `422` naming the field, like the login name and password rules of setup.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.identity.adapters import tables
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
WRONG_PASSWORD = "not-the-right-passphrase"
NEW_PASSWORD = "a-different-long-passphrase"
# A token that is not the one the session was handed, for the refusal `IDN-R41` promises.
WRONG_TOKEN = "not-the-session-token"
DAY = timedelta(days=1)
THIRTY_ONE_DAYS = timedelta(days=31)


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


async def alex_member(database: TestDatabase) -> str:
    """A second member, written straight to the schema once the instance is set up.

    The route that makes one is an invitation accepted (`IDN-R23`), which slice 1.6 writes; a
    session of alex, and the refusal that ends it, are what these tests are about.
    """
    return await identity.add_member(database, login_name="alex", created_at=NOW)


def sessions_of(response: httpx.Response, *, current: bool) -> list[dict[str, Any]]:
    """The listed sessions that are, or are not, the one asking (`IDN-R43`)."""
    return [entry for entry in response.json()["sessions"] if entry["current"] is current]


def the_current_session(listed: httpx.Response) -> dict[str, Any]:
    """The one session in a list that belongs to the browser asking (`IDN-R43`)."""
    ours = sessions_of(listed, current=True)
    assert len(ours) == 1, f"{len(ours)} sessions call themselves current"
    return ours[0]


@pytest.mark.anyio
async def test_IDN_S36_the_session_cookie_is_httponly_lax_and_secure_only_over_https(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S36`, `IDN-R39`: the flags the cookie carries, and no body that carries the token."""
    async with api.client(app, base_url=api.HTTPS_BASE_URL) as secure_browser:
        created = await api.set_up(secure_browser)

        assert created.status_code == 201
        cookie = identity.session_cookie_header(created)
        assert "HttpOnly" in cookie
        assert "Secure" in cookie
        assert "samesite=lax" in cookie.lower()
        # `IDN-R39`: JavaScript cannot read it, which is the same thing as HttpOnly.
        assert identity.browser_token(secure_browser) not in created.text

    # The same instance, this time over a plain request: the cookie is not marked Secure, because a
    # browser would refuse to send it back and the session would be unusable (`IDN-R39`).
    async with api.client(app) as plain_browser:
        granted = await api.sign_in(plain_browser)

        assert granted.status_code == 200
        cookie = identity.session_cookie_header(granted)
        assert "HttpOnly" in cookie
        assert "samesite=lax" in cookie.lower()
        assert "Secure" not in cookie
        assert identity.browser_token(plain_browser) not in granted.text


@pytest.mark.anyio
async def test_IDN_S38_a_write_without_the_session_token_is_refused_and_changes_nothing(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S38`, `IDN-R41`: every write refuses a missing or wrong token; a read does not."""
    async with api.signed_in(app) as (client, token):
        alex = await alex_member(database)
        sessions_before = await identity.session_rows(database)
        members_before = await identity.rows(database, tables.members)
        household_before = await identity.the_household(database)
        current = the_current_session(await api.read_sessions(client))

        absent = [
            await api.change_role(client, alex, role="OWNER", token=None),
            await api.deactivate(client, alex, token=None),
            await api.change_household(
                client, name="The Joneses", time_zone="Europe/Paris", token=None
            ),
            await api.change_me(client, display_name="Sammy", time_zone=None, token=None),
            await api.change_password(
                client,
                current_password=api.PASSWORD,
                new_password=NEW_PASSWORD,
                token=None,
            ),
            await api.end_session(client, current["id"], token=None),
            await api.end_other_sessions(client, token=None),
        ]
        wrong = [
            await api.change_role(client, alex, role="OWNER", token=WRONG_TOKEN),
            await api.deactivate(client, alex, token=WRONG_TOKEN),
            await api.end_other_sessions(client, token=WRONG_TOKEN),
        ]

        for refused in [*absent, *wrong]:
            assert refused.status_code == 403
            assert refused.json()["error"]["code"] == "cross_site_refused"
        assert await identity.rows(database, tables.members) == members_before
        assert await identity.the_household(database) == household_before
        assert await identity.session_rows(database) == sessions_before
        # A request that reads is not a request that changes data (`IDN-R41`).
        assert (await api.read_members(client)).status_code == 200
        assert (await api.read_me(client)).status_code == 200
        # With the session's own token the same write is not refused for the token's sake, so the
        # refusals above were about the token rather than about the act.
        assert (await api.change_role(client, alex, role="OWNER", token=token)).status_code == 200


@pytest.mark.anyio
async def test_IDN_S39_deactivating_a_member_refuses_their_next_request_and_ends_their_sessions(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S39`, `IDN-R42`, `IDN-R44`: alex's sessions are gone and alex is refused at once."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await alex_member(database)

        async with api.joined(app, login_name="alex") as (browser, _alex_token):
            assert (await api.read_me(browser)).status_code == 200
            before = await identity.session_rows(database)
            assert len([row for row in before if row["member_id"] == alex]) == 1

            deactivated = await api.deactivate(owner, alex, token=owner_token)

            assert deactivated.status_code == 200
            assert deactivated.json()["login_name"] == "alex"
            assert deactivated.json()["status"] == "DEACTIVATED"
            stored = await identity.session_rows(database)
            gone = [row for row in stored if row["member_id"] == alex]
            assert gone == []
            held = await identity.member_row(database, "alex")
            assert (held["status"], held["deactivated_at"]) == ("DEACTIVATED", NOW)
            # `IDN-R42`: the session is refused the moment it is used again, and signing in is
            # refused with the one generic message of `IDN-R34` rather than with a second one.
            refused = await api.read_me(browser)
            assert refused.status_code == 401
            assert refused.json()["error"]["code"] == "session_expired"
            cannot = await api.sign_in(browser, login_name="alex")
            assert cannot.status_code == 401
            assert cannot.json()["error"]["code"] == "sign_in_refused"
            # `IDN-R51`: the act is in the trail, with the member behind it and the time.
            recorded = await identity.audit_rows(database, "member_deactivated")
            assert len(recorded) == 1
            assert recorded[0]["details"]["login_name"] == "alex"
            assert recorded[0]["at"] == NOW


@pytest.mark.anyio
async def test_IDN_R44_deactivating_a_member_who_is_already_deactivated_is_refused(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`IDN-R44`: the act is refused, so the instant a member stopped signing in stands."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await alex_member(database)
        first = await api.deactivate(owner, alex, token=owner_token)
        assert first.status_code == 200
        stopped_at = (await identity.member_row(database, "alex"))["deactivated_at"]

        clock.advance(timedelta(hours=1))
        again = await api.deactivate(owner, alex, token=owner_token)

        assert again.status_code == 409
        assert again.json()["error"]["code"] == "already_deactivated"
        assert (await identity.member_row(database, "alex"))["deactivated_at"] == stopped_at
        assert len(await identity.audit_rows(database, "member_deactivated")) == 1


@pytest.mark.anyio
async def test_IDN_S40_a_member_lists_two_sessions_and_ends_one(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S40`, `IDN-R43`: two sessions are listed, one is ended, and the other works."""
    async with (
        api.signed_in(app) as (first, first_token),
        api.joined(app) as (second, _second_token),
    ):
        listed = await api.read_sessions(first)

        assert listed.status_code == 200
        assert len(sessions_of(listed, current=True)) == 1
        others = sessions_of(listed, current=False)
        assert len(others) == 1
        assert others[0]["created_at"] == NOW.isoformat()
        assert others[0]["last_seen_at"] == NOW.isoformat()

        ended = await api.end_session(first, others[0]["id"], token=first_token)

        assert ended.status_code == 204
        assert (await api.read_me(second)).status_code == 401
        assert (await api.read_me(first)).status_code == 200
        assert len(await identity.session_rows(database)) == 1, "only this browser is still in"


@pytest.mark.anyio
async def test_IDN_R43_a_member_ends_every_other_session_and_not_the_one_in_use(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R43`: all others go at once, the current one is named rather than ended."""
    async with (
        api.signed_in(app) as (first, first_token),
        api.joined(app) as (second, _second_token),
        api.joined(app) as (third, _third_token),
    ):
        current = the_current_session(await api.read_sessions(first))

        ours = await api.end_session(first, current["id"], token=first_token)
        assert (ours.status_code, ours.json()["error"]["code"]) == (409, "current_session")
        unknown = await api.end_session(
            first, "00000000-0000-0000-0000-000000000000", token=first_token
        )
        assert (unknown.status_code, unknown.json()["error"]["code"]) == (404, "session_not_found")

        ended = await api.end_other_sessions(first, token=first_token)
        assert ended.status_code == 204
        remaining = await api.read_sessions(first)
        assert sessions_of(remaining, current=False) == []
        assert the_current_session(remaining)["id"] == current["id"]
        assert (await api.read_me(second)).status_code == 401
        assert (await api.read_me(third)).status_code == 401
        assert (await api.read_me(first)).status_code == 200


@pytest.mark.anyio
async def test_IDN_S41_changing_the_password_ends_every_other_session_and_keeps_this_one(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S41`, `IDN-R18`: the right current password ends the others; this one stays."""
    async with (
        api.signed_in(app) as (first, first_token),
        api.joined(app) as (second, _second_token),
    ):
        mistaken = await api.change_password(
            first,
            current_password=WRONG_PASSWORD,
            new_password=NEW_PASSWORD,
            token=first_token,
        )

        assert mistaken.status_code == 422
        assert mistaken.json()["error"]["code"] == "invalid_current_password"
        assert mistaken.json()["error"]["field"] == "current_password"
        assert (await api.read_me(second)).status_code == 200, "nothing changed, so nothing ended"

        changed = await api.change_password(
            first, current_password=api.PASSWORD, new_password=NEW_PASSWORD, token=first_token
        )

        assert changed.status_code == 204
        assert (await api.read_me(second)).status_code == 401
        assert (await api.read_me(first)).status_code == 200, "the session that changed it survives"

    async with api.client(app) as fresh:
        assert (await api.sign_in(fresh, password=NEW_PASSWORD)).status_code == 200
    async with api.client(app, client_address="198.51.100.9") as stale:
        assert (await api.sign_in(stale, password=api.PASSWORD)).status_code == 401


@pytest.mark.anyio
async def test_IDN_R40_a_use_refreshes_the_last_seen_time_and_never_the_total_lifetime(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`IDN-R40`: each use moves the idle clock on and leaves the thirty-day cap where it was."""
    async with api.signed_in(app) as (client, _token):
        on_the_wire = identity.browser_token(client)
        digest = identity.digest_of(database, on_the_wire)
        before = identity.the_session(await identity.session_rows(database), digest=digest)
        assert before["last_seen_at"] == NOW

        clock.advance(timedelta(days=10))
        assert (await api.read_me(client)).status_code == 200

        used = identity.the_session(await identity.session_rows(database), digest=digest)
        assert used["last_seen_at"] == clock.now()
        assert used["created_at"] == before["created_at"]
        assert used["expires_at"] == before["expires_at"], "a use never extends the total lifetime"

        # Thirteen days of use after that: still good, though fourteen idle days would end it.
        clock.advance(timedelta(days=13))
        assert (await api.read_me(client)).status_code == 200

        # Past the total lifetime, a session is refused however recently it was used.
        clock.advance(DAY)
        await identity.age_session(
            database,
            token=on_the_wire,
            created_at=clock.now() - THIRTY_ONE_DAYS,
            last_seen_at=clock.now() - timedelta(hours=1),
            expires_at=clock.now() - DAY,
        )
        refused = await api.read_me(client)
        assert refused.status_code == 401
        assert refused.json()["error"]["code"] == "session_expired"


@pytest.mark.anyio
async def test_IDN_R41_a_readable_cookie_carries_the_token_a_reloaded_tab_writes_with(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R41`: the token is handed out readably as well, so a reloaded tab can still write.

    The session cookie of `IDN-R39` is `HttpOnly`, and JavaScript never sees it — which is exactly
    why the token a write carries cannot live there. A tab that has been reloaded, or a second tab
    on the same session, holds only cookies and no value out of the response that signed it in, so
    the session's own token is handed out a second time in a cookie a script may read. That is what
    makes the identity screens usable after a refresh: without it, a reloaded tab reads and cannot
    write.
    """
    async with api.client(app) as browser:
        created = await api.set_up(browser)
        assert created.status_code == 201

        cookie = identity.csrf_cookie_header(created)
        assert "httponly" not in cookie.lower(), "the token is what a script has to be able to read"
        assert "samesite=lax" in cookie.lower()
        # Plain HTTP, which development mode allows: the same condition as the session cookie.
        assert "secure" not in cookie.lower()
        # The token itself and not the session's: one goes in the header, one opens the session.
        assert identity.browser_token(browser) not in cookie

        # A reloaded tab has the cookies and nothing else, and writes with what it reads.
        reloaded = browser.cookies.get(api.CSRF_COOKIE)
        assert reloaded == api.csrf_token_of(created)
        wrote = await api.change_me(
            browser, display_name="Sam Rivera", time_zone=None, token=str(reloaded)
        )
        assert wrote.status_code == 200, wrote.text
        assert wrote.json()["member"]["display_name"] == "Sam Rivera"

        # And it goes when the session it belongs to goes, so nothing stale is left behind.
        assert (await api.sign_out(browser, token=str(reloaded))).status_code == 204
        assert browser.cookies.get(api.CSRF_COOKIE) is None


@pytest.mark.anyio
async def test_IDN_R41_the_readable_cookie_is_secure_over_https(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R41`, `IDN-R39`: over HTTPS, the token cookie carries `Secure` like the session's."""
    async with api.client(app, base_url=api.HTTPS_BASE_URL) as secure_browser:
        created = await api.set_up(secure_browser)

    assert created.status_code == 201
    cookie = identity.csrf_cookie_header(created)
    assert "secure" in cookie.lower()
    assert "httponly" not in cookie.lower()
