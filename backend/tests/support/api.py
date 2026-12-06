"""The real application, built for one test file's database, and the setup handshake (`PLAN.md` §4).

Tests drive the real HTTP layer: the application the entrypoint builds, over a database the
migrations made, with the clock handed in as the seam (`FCT-R03`). Nothing of ours is doubled.

The two helpers below are the first-run flow of `IDN-S02` as a client lives it: a page asks
`GET /api/setup` for the page's facts and its setup token, and the submission carries that token
back in the header `IDN-R41` names. Every screen after this one is reached with a session cookie, so
`client` keeps cookies the way a browser does.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date

import httpx
from starlette.types import ASGIApp

from spendle.entrypoints.api import build
from spendle.narration.adapters.openai import DEADLINE_SECONDS as NARRATION_DEADLINE
from spendle.operations.adapters.environment import Settings, read_settings
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.log_detail import LogDetail
from spendle.sync.application.retrying import Sleeper
from tests.support.database import TestDatabase
from tests.support.environment import environment_with

BASE_URL = "http://spendle.test"
HTTPS_BASE_URL = "https://spendle.test"
CSRF_HEADER = "X-CSRF-Token"
# The address a client reports unless a test says otherwise (`IDN-R35`, `IDN-R37`), and the port
# that goes with it, which is part of `scope["client"]` and which nothing in the application reads.
CLIENT_ADDRESS = "203.0.113.7"
CLIENT_PORT = 41100
# The setup page's own cookie, and the session it turns into (`IDN-R39`, `IDN-R41`).
SETUP_COOKIE = "spendle_setup"
SESSION_COOKIE = "spendle_session"
# The readable cookie that carries the session's own token, so a tab that reloads can write
# (`IDN-R41`): the session cookie is `HttpOnly` and JavaScript never sees it (`IDN-R39`).
CSRF_COOKIE = "spendle_csrf"
# A password that satisfies `IDN-R16` and is not either name of `IDN-S02`.
PASSWORD = "a-long-enough-passphrase"

SETUP_FIELDS: dict[str, str] = {
    "household_name": "The Smiths",
    "time_zone": "America/New_York",
    "login_name": "sam",
    "display_name": "Sam",
    "password": PASSWORD,
}


def settings_for(database: TestDatabase, **environment: str) -> Settings:
    """The configuration surface, read from `.env.example` and pointed at this file's database.

    A setting a test needs differently from `.env.example` is passed by name, and the reader that
    validates it is the application's own (`OPS-R02`), so a test cannot configure the application in
    a way a deployment could not.
    """
    return read_settings(environment_with(DATABASE_URL=database.url, **environment))


def app_on(
    database: TestDatabase,
    *,
    clock: Clock | None = None,
    sleeper: Sleeper | None = None,
    log_detail: LogDetail | None = None,
    narration_deadline: float = NARRATION_DEADLINE,
    **environment: str,
) -> ASGIApp:
    """The whole application, as the entrypoint builds it, pointed at this file's database.

    A setting a test needs differently from `.env.example` is passed by name, as
    `SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1"` is: the fake bank of `003` section 4 sits on a loopback
    address, so the tests that reach it turn on the one exception `SYN-R03` names, and the tests
    that hold the rule turn it off.

    `sleeper` is the second seam beside the clock, and it is the same kind of thing (`SYN-R42`): the
    waits between a sync's retries are handed in as a callable, so a test records them instead of
    spending eleven seconds per case, and the process hands in nothing and waits for real.

    `log_detail` is the third (`OPS-R38`): the process keeps one holder for the household's own
    logging switch and hands the same one to the logging adapter and to the use case that writes the
    setting, so a test that watches the switch move hands its own in here and reads the lines
    through it.

    `narration_deadline` is the fourth (`D32`): the narration client's own thirty seconds, which the
    one test that has to meet a deadline shortens and the fake answers just past.
    """
    return build(
        settings_for(database, **environment),
        clock=clock,
        sleeper=sleeper,
        log_detail=log_detail,
        narration_deadline=narration_deadline,
    )


@asynccontextmanager
async def client(
    app: ASGIApp, *, base_url: str = BASE_URL, client_address: str = CLIENT_ADDRESS
) -> AsyncIterator[httpx.AsyncClient]:
    """A client over the application's own ASGI stack, keeping cookies as a browser does.

    The address is settable because `IDN-R35` locks one client address on its own, and because
    `IDN-R37` records it: a test that needs two addresses is two clients, which is exactly what the
    request's own `scope["client"]` is. A real deployment fills it from the socket, or from
    `X-Forwarded-For` when the reverse proxy of `docker/nginx.conf` sits in front.
    """
    transport = httpx.ASGITransport(app=app, client=(client_address, CLIENT_PORT))
    async with httpx.AsyncClient(transport=transport, base_url=base_url) as made:
        yield made


async def open_setup(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/setup`: the page's facts and the token its submission must carry (`IDN-R01`)."""
    return await client.get("/api/setup")


async def submit_setup(
    client: httpx.AsyncClient, *, token: str | None, **fields: str
) -> httpx.Response:
    """`POST /api/setup` with `SETUP_FIELDS` and whatever a test changes."""
    body = {**SETUP_FIELDS, **fields}
    headers = {} if token is None else {CSRF_HEADER: token}
    return await client.post("/api/setup", json=body, headers=headers)


async def set_up(client: httpx.AsyncClient, **fields: str) -> httpx.Response:
    """The whole first-run flow: ask for the token, then submit with it."""
    opened = await open_setup(client)
    return await submit_setup(client, token=opened.json()["csrf_token"], **fields)


async def sign_in(
    client: httpx.AsyncClient, *, login_name: str = "sam", password: str = PASSWORD
) -> httpx.Response:
    """`POST /api/sign-in` with the member of `SETUP_FIELDS` unless a test names another."""
    return await client.post("/api/sign-in", json={"login_name": login_name, "password": password})


async def sign_out(client: httpx.AsyncClient, *, token: str | None) -> httpx.Response:
    """`POST /api/sign-out`, carrying the session's own token in the header of `IDN-R41`."""
    headers = {} if token is None else {CSRF_HEADER: token}
    return await client.post("/api/sign-out", headers=headers)


def csrf_token_of(response: httpx.Response) -> str:
    """The per-session token a sign-in or a setup answers with, which a write must carry."""
    return str(response.json()["csrf_token"])


@asynccontextmanager
async def signed_in(
    app: ASGIApp,
    *,
    base_url: str = BASE_URL,
    client_address: str = CLIENT_ADDRESS,
    login_name: str = "sam",
    password: str = PASSWORD,
) -> AsyncIterator[tuple[httpx.AsyncClient, str]]:
    """A browser that has set the instance up and signed in: the client, and its session's token.

    Setup's own session ends first — properly, by signing it out rather than by dropping the
    cookie — so the browser that comes out holds exactly the one session this sign-in made, and a
    test about sessions counts what it made rather than what setup left behind (`IDN-R38`).
    """
    async with client(app, base_url=base_url, client_address=client_address) as browser:
        created = await set_up(browser)
        assert created.status_code == 201
        assert (await sign_out(browser, token=csrf_token_of(created))).status_code == 204
        granted = await sign_in(browser, login_name=login_name, password=password)
        assert granted.status_code == 200, f"the sign-in of {login_name} was refused"
        yield browser, csrf_token_of(granted)


@asynccontextmanager
async def joined(
    app: ASGIApp,
    *,
    base_url: str = BASE_URL,
    client_address: str = CLIENT_ADDRESS,
    login_name: str = "sam",
    password: str = PASSWORD,
) -> AsyncIterator[tuple[httpx.AsyncClient, str]]:
    """A second, later browser on an instance that is already set up (`IDN-R43`).

    The first browser sets the instance up; every browser after it signs in, because `IDN-R01`
    closes setup for good the moment a household exists. Two of these, and a test has a member
    signed in on two browsers, which is what listing, ending and being refused a session are about.
    """
    async with client(app, base_url=base_url, client_address=client_address) as browser:
        granted = await sign_in(browser, login_name=login_name, password=password)
        assert granted.status_code == 200, f"the sign-in of {login_name} was refused"
        yield browser, csrf_token_of(granted)


# The routes slice 1.5 adds, in one place, so a test names an act rather than a path.
MEMBERS_PATH = "/api/members"
HOUSEHOLD_PATH = "/api/household"
ME_PATH = "/api/me"
MY_SESSIONS_PATH = "/api/me/sessions"
MY_PASSWORD_PATH = "/api/me/password"
# The routes slice 1.6 adds: an Owner's invitations, and the link a stranger follows.
INVITES_PATH = "/api/invites"
INVITE_LINKS_PATH = "/api/invite-links"
# The routes slice 1.7 adds: an Owner's reset links, the ask a member who cannot sign in makes, the
# pending requests an Owner acts on, and the link a member follows to set a new password.
RESET_ASKS_PATH = "/api/reset-asks"
RESET_REQUESTS_PATH = "/api/reset-requests"
RESET_LINKS_PATH = "/api/reset-links"
# The route slice 1.8 adds: the trail an active Owner reads (`IDN-R51`, `IDN-R53`).
AUDIT_PATH = "/api/audit"
# The route slice 10.2 adds: the narration's four settings, which every member reads and only an
# active Owner changes (`LLM-R02`, `LLM-R03`).
NARRATION_SETTINGS_PATH = "/api/narration/settings"
# The route slice 10.3 adds: the payload preview, which is the exact body that would be sent, the
# instruction sent with it and the fingerprint turning narration on has to carry back
# (`LLM-R04`, `LLM-R12` to `LLM-R16`).
NARRATION_PREVIEW_PATH = "/api/narration/preview"
# A password that satisfies `IDN-R16` for a member setting one from a reset link (`IDN-S24`), and
# which is neither the login name nor the display name of anybody these tests make.
RESET_PASSWORD = "a-brand-new-passphrase"
# A password that satisfies `IDN-R16` for a member joining through a link (`IDN-S16`).
JOIN_PASSWORD = "twelve-chars"


def member_role_path(member_id: str) -> str:
    """The role of one member (`IDN-R09`)."""
    return f"{MEMBERS_PATH}/{member_id}/role"


def member_deactivation_path(member_id: str) -> str:
    """The deactivation of one member (`IDN-R44`)."""
    return f"{MEMBERS_PATH}/{member_id}/deactivate"


def member_reactivation_path(member_id: str) -> str:
    """The reactivation of one member (`IDN-R46`)."""
    return f"{MEMBERS_PATH}/{member_id}/reactivate"


def my_session_path(session_id: str) -> str:
    """One of the sessions this member is signed in on (`IDN-R43`)."""
    return f"{MY_SESSIONS_PATH}/{session_id}"


def invitation_revocation_path(invite_id: str) -> str:
    """The revocation of one invitation (`IDN-R21`)."""
    return f"{INVITES_PATH}/{invite_id}/revoke"


def invite_link_path(invite_token: str) -> str:
    """The accept page's address, which is the link the Owner copies (`IDN-R19`)."""
    return f"{INVITE_LINKS_PATH}/{invite_token}"


def invite_acceptance_path(invite_token: str) -> str:
    """Where a link is submitted (`IDN-R23`)."""
    return f"{INVITE_LINKS_PATH}/{invite_token}/accept"


def member_reset_link_path(member_id: str) -> str:
    """An Owner's reset link for one member (`IDN-R27`)."""
    return f"{MEMBERS_PATH}/{member_id}/reset-link"


def reset_request_link_path(request_id: str) -> str:
    """Turning one pending request into a reset link (`IDN-R31`)."""
    return f"{RESET_REQUESTS_PATH}/{request_id}/link"


def reset_link_path(reset_token: str) -> str:
    """The address inside a reset link, which is what the Owner copies (`IDN-R27`)."""
    return f"{RESET_LINKS_PATH}/{reset_token}"


async def create_reset_link(
    client: httpx.AsyncClient, member_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/members/{id}/reset-link`: an Owner's link for a member (`IDN-R27`)."""
    return await client.post(member_reset_link_path(member_id), headers=headers(token))


async def read_reset_requests(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/reset-requests`: the pending asks an Owner acts on (`IDN-R31`)."""
    return await client.get(RESET_REQUESTS_PATH)


async def fulfil_reset_request(
    client: httpx.AsyncClient, request_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/reset-requests/{id}/link`: an ask turned into a link (`IDN-R31`)."""
    return await client.post(reset_request_link_path(request_id), headers=headers(token))


async def ask_for_reset(client: httpx.AsyncClient, *, login_name: str) -> httpx.Response:
    """`POST /api/reset-asks`: the ask of a member who cannot sign in (`IDN-R31`).

    It carries no session cookie and no per-session token, because the member asking cannot sign in;
    that is the whole point of the route (`IDN-R31`).
    """
    return await client.post(RESET_ASKS_PATH, json={"login_name": login_name})


async def read_reset_link(client: httpx.AsyncClient, reset_token: str) -> httpx.Response:
    """`GET /api/reset-links/{token}`: what the new-password page is shown (`IDN-R29`)."""
    return await client.get(reset_link_path(reset_token))


async def set_password_from_reset(
    client: httpx.AsyncClient, reset_token: str, *, new_password: str
) -> httpx.Response:
    """`POST /api/reset-links/{token}`: the new password, the ended sessions, the session.

    `IDN-R29` is the act: it sets the password and ends every session of the member, and the session
    it answers with is the one that act makes. Like the acceptance of an invitation, it carries no
    per-session token: there is no identity behind the request yet, and this is the one that makes
    one (`IDN-R41`).
    """
    return await client.post(reset_link_path(reset_token), json={"new_password": new_password})


def headers(token: str | None) -> dict[str, str]:
    """The header `IDN-R41` names, or none at all when a test is checking its absence."""
    return {} if token is None else {CSRF_HEADER: token}


async def read_members(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/members`: the member list an Owner reads (`IDN-S08`)."""
    return await client.get(MEMBERS_PATH)


async def change_role(
    client: httpx.AsyncClient, member_id: str, *, role: str, token: str | None
) -> httpx.Response:
    """`PATCH /api/members/{id}/role`: another member's role (`IDN-R09`)."""
    return await client.patch(
        member_role_path(member_id), json={"role": role}, headers=headers(token)
    )


async def deactivate(
    client: httpx.AsyncClient, member_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/members/{id}/deactivate`: a member stops being able to sign in (`IDN-R44`)."""
    return await client.post(member_deactivation_path(member_id), headers=headers(token))


async def reactivate(
    client: httpx.AsyncClient, member_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/members/{id}/reactivate`: their access comes back, their sessions do not
    (`IDN-R46`).
    """
    return await client.post(member_reactivation_path(member_id), headers=headers(token))


#: The window `read_audit` asks for unless a test names its own. `OPS-R36` asks the read to page and
#: `pagination.py` gives it no default, so the window is the caller's; these tests call a trail of
#: one scenario, which is far inside a single page.
A_TRAILS_PAGE = 200


async def read_audit(
    client: httpx.AsyncClient,
    *,
    kind: str | None = None,
    member: str | None = None,
    since: date | None = None,
    until: date | None = None,
    limit: int = A_TRAILS_PAGE,
    offset: int = 0,
) -> httpx.Response:
    """`GET /api/audit`: the trail an active Owner reads, newest first (`IDN-R51`, `IDN-R53`).

    The four filters are the approved `audit.html`'s: the kind of act, the member behind it, and the
    two dates of its From and To fields (`OPS-R36`), each left out unless a test names it. The
    window is named too, because the read has no page size of its own (`pagination.py`).
    """
    asked: dict[str, str | int] = {"limit": limit, "offset": offset}
    for name, value in (("kind", kind), ("member", member), ("since", since), ("until", until)):
        if value is not None:
            asked[name] = value.isoformat() if isinstance(value, date) else value
    return await client.get(AUDIT_PATH, params=asked)


async def change_household(
    client: httpx.AsyncClient,
    *,
    name: str,
    time_zone: str,
    token: str | None,
    sync_hour: int | None = None,
    backup_hour: int | None = None,
    detailed_logging: bool | None = None,
    confirm_time_zone_change: bool = False,
) -> httpx.Response:
    """`PATCH /api/household`: a household setting, which only an Owner changes (`IDN-R11`).

    `sync_hour` is `SYN-R21`'s and `backup_hour` is `OPS-R18`'s: the hours the day's jobs run at, in
    the household's own zone. `detailed_logging` is `OPS-R38`'s switch. Each is left out of the body
    unless a test names it, so a test that is about one setting does not have to say what the others
    are as well — which is what "additive" means here.

    `confirm_time_zone_change` is `OPS-R33`'s second step, and it is sent only when a test asks for
    it: a test about the two-step change has to be able to send a move *without* it.
    """
    body: dict[str, object] = {"name": name, "time_zone": time_zone}
    for setting, value in (
        ("sync_hour", sync_hour),
        ("backup_hour", backup_hour),
        ("detailed_logging", detailed_logging),
    ):
        if value is not None:
            body[setting] = value
    if confirm_time_zone_change:
        body["confirm_time_zone_change"] = True
    return await client.patch(HOUSEHOLD_PATH, json=body, headers=headers(token))


async def read_household(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/household`: the five settings, which every member reads (`OPS-R35`)."""
    return await client.get(HOUSEHOLD_PATH)


async def read_narration_settings(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/narration/settings`: the narration's settings, which every member reads."""
    return await client.get(NARRATION_SETTINGS_PATH)


async def change_narration_settings(
    client: httpx.AsyncClient, *, token: str | None, **settings: object
) -> httpx.Response:
    """`PATCH /api/narration/settings`: a setting, or the switch, which only an Owner changes.

    A setting a test does not name is left out of the body rather than sent as null, because the
    route is additive: what a form does not mention is a setting that did not move. `enabled=False`
    is therefore sent as itself, which is how a test turns narration off (`LLM-R02`).
    """
    body = {name: value for name, value in settings.items() if value is not None}
    return await client.patch(NARRATION_SETTINGS_PATH, json=body, headers=headers(token))


async def read_narration_preview(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/narration/preview`: the body that would be sent and its fingerprint (`LLM-R14`)."""
    return await client.get(NARRATION_PREVIEW_PATH)


#: The route slice 10.4 adds: the narration a member asks for, and the one they were last given
#: (`LLM-R17`, `LLM-R18`, `LLM-R22`). One address for both, because both are about the one narration
#: this member has now.
NARRATION_PATH = "/api/narration"


async def ask_for_a_narration(client: httpx.AsyncClient, *, token: str | None) -> httpx.Response:
    """`POST /api/narration`: a narration of this member's own figures (`LLM-R17`).

    A write, so it carries the session's own token (`IDN-R41`): the call it may make is recorded,
    and the answer it may store is stored for the member who asked.
    """
    return await client.post(NARRATION_PATH, headers=headers(token))


async def read_the_narration(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/narration`: the last narration this member was given (`LLM-R18`, `LLM-R22`)."""
    return await client.get(NARRATION_PATH)


#: The route slice 10.5 adds: the record each call leaves, which an active Owner reads (`LLM-R24`,
#: `LLM-R20`).
NARRATION_CALLS_PATH = "/api/narration/calls"


async def read_the_call_records(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/narration/calls`: the calls this household made, which an Owner reads."""
    return await client.get(NARRATION_CALLS_PATH)


async def preview_time_zone_change(client: httpx.AsyncClient, *, time_zone: str) -> httpx.Response:
    """`GET /api/household/time-zone-preview`: what a zone change would move (`OPS-R33`)."""
    return await client.get(f"{HOUSEHOLD_PATH}/time-zone-preview", params={"time_zone": time_zone})


async def read_me(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/me`: the viewer identity every request is resolved to (`IDN-R48`)."""
    return await client.get(ME_PATH)


async def change_me(
    client: httpx.AsyncClient,
    *,
    display_name: str,
    time_zone: str | None,
    token: str | None,
    **extra: str,
) -> httpx.Response:
    """`PATCH /api/me`: the member's own display name and time zone (`IDN-R13`)."""
    body = {"display_name": display_name, "time_zone": time_zone, **extra}
    return await client.patch(ME_PATH, json=body, headers=headers(token))


async def change_password(
    client: httpx.AsyncClient,
    *,
    current_password: str,
    new_password: str,
    token: str | None,
) -> httpx.Response:
    """`POST /api/me/password`: the member's own password (`IDN-R18`)."""
    body = {"current_password": current_password, "new_password": new_password}
    return await client.post(MY_PASSWORD_PATH, json=body, headers=headers(token))


async def read_sessions(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/me/sessions`: the sessions this member is signed in on (`IDN-R43`)."""
    return await client.get(MY_SESSIONS_PATH)


async def end_session(
    client: httpx.AsyncClient, session_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE /api/me/sessions/{id}`: one of this member's own sessions ends (`IDN-R43`)."""
    return await client.delete(my_session_path(session_id), headers=headers(token))


async def end_other_sessions(client: httpx.AsyncClient, *, token: str | None) -> httpx.Response:
    """`DELETE /api/me/sessions`: every session of this member except the one asking (`IDN-R43`)."""
    return await client.delete(MY_SESSIONS_PATH, headers=headers(token))


async def create_invitation(
    client: httpx.AsyncClient, *, role: str, token: str | None
) -> httpx.Response:
    """`POST /api/invites`: an Owner's invitation, whose token comes back once (`IDN-R19`)."""
    return await client.post(INVITES_PATH, json={"role": role}, headers=headers(token))


async def read_invitations(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/invites`: the invitations an Owner reads (`IDN-R20`, `IDN-R22`)."""
    return await client.get(INVITES_PATH)


async def revoke_invitation(
    client: httpx.AsyncClient, invite_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/invites/{id}/revoke`: a pending invitation stops working (`IDN-R21`)."""
    return await client.post(invitation_revocation_path(invite_id), headers=headers(token))


async def read_invite_link(client: httpx.AsyncClient, invite_token: str) -> httpx.Response:
    """`GET /api/invite-links/{token}`: what the accept page is shown, which no session guards."""
    return await client.get(invite_link_path(invite_token))


async def accept_invitation(
    client: httpx.AsyncClient,
    invite_token: str,
    *,
    login_name: str,
    display_name: str,
    password: str,
) -> httpx.Response:
    """`POST /api/invite-links/{token}/accept`: the form a member joining fills in (`IDN-R23`).

    It carries no per-session token, for the reason sign-in does not: there is no session yet, and
    this request is the one that makes one (`IDN-R41`).
    """
    body = {"login_name": login_name, "display_name": display_name, "password": password}
    return await client.post(invite_acceptance_path(invite_token), json=body)
