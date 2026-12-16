"""First-run setup, end to end: `IDN-S01` to `IDN-S07` of slice 1.3.

These tests drive the real HTTP layer the entrypoint builds, over a database the migrations made,
with the clock handed in (`FCT-R03`). The two halves of `IDN-R01` are both here: nothing but setup
answers while no household exists, and setup never answers again once one does.

Three things in this file are decisions rather than quotations:

- **The gate names itself.** While no household exists every application route is refused with
  `setup_required`, including a route that does not exist yet. After setup the same path is an
  honest 404, which is how the tests tell the gate's refusal from a missing route.
- **A refused setup leaves no trace.** `IDN-R05` says "without creating anything", and every
  refusal here reads the tables to prove it, rather than trusting the status code.
- **The setup submission carries `IDN-R41`'s token.** That rule is written for a session, and
  setup is the one write that happens before any session exists: the page it serves hands the
  browser a token and the submission must bring it back. It is what stops a page on another origin
  from performing the first run of an instance that is still open.
"""

from __future__ import annotations

import asyncio
import io
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
import sqlalchemy as sa
from starlette.types import ASGIApp

from spendle.accounts.adapters import tables as accounts_tables
from spendle.bills.adapters import tables as bills_tables
from spendle.categories.adapters import tables as categories_tables
from spendle.identity.adapters import tables
from spendle.identity.domain.tokens import token_hash
from spendle.insights.adapters import tables as insights_tables
from spendle.narration.adapters import tables as narration_tables
from spendle.operations.adapters.environment import read_settings
from spendle.operations.adapters.logging import configure_logging
from spendle.sync.adapters import tables as sync_tables
from spendle.tags.adapters import tables as tags_tables
from tests.support import api
from tests.support.database import TestDatabase
from tests.support.environment import environment_with
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, tzinfo=UTC)
CLOCK = FixedClock(NOW)
TABLES: dict[str, sa.Table] = {
    "households": tables.households,
    "members": tables.members,
    "sessions": tables.sessions,
    "invites": tables.invites,
    "resets": tables.resets,
    # Slice 1.7's revision: a request names a household and a member, so a `TRUNCATE` without this
    # table is refused by PostgreSQL (`reset_requests_household_id_fkey`).
    "reset_asks": tables.reset_asks,
    "reset_requests": tables.reset_requests,
    "audit_events": tables.audit_events,
    # Slice 2.2's revision: the accounts area's tables point at `households` and `members`, so a
    # `TRUNCATE` without them is refused by PostgreSQL, as slice 1.7's note above says. Slice
    # 2.5's `transfer_dismissals` is among them for the same reason.
    "accounts": accounts_tables.accounts,
    "balance_snapshots": accounts_tables.balance_snapshots,
    "transactions": accounts_tables.transactions,
    "transaction_splits": accounts_tables.transaction_splits,
    "transfer_links": accounts_tables.transfer_links,
    "transfer_dismissals": accounts_tables.transfer_dismissals,
    # Slice 22.2's revision: the paid-through link and the pairs a member has answered about.
    "paid_through_links": accounts_tables.paid_through_links,
    "paid_through_dismissals": accounts_tables.paid_through_dismissals,
    "account_grants": accounts_tables.account_grants,
    # Slice 3.4's revision: the sync area's tables point at `households`, `members` and
    # `accounts`, so a `TRUNCATE` without them is refused by PostgreSQL for the reason above.
    "connections": sync_tables.connections,
    "connection_accounts": sync_tables.connection_accounts,
    "sync_runs": sync_tables.sync_runs,
    # Slices 27.3 and 27.4: the household's Plaid keys point at `households` and `members`, and a
    # Plaid connection's Item points at `connections`, so a `TRUNCATE` without them is refused by
    # PostgreSQL for the reason above.
    "plaid_keys": sync_tables.plaid_keys,
    "plaid_items": sync_tables.plaid_items,
    # Slice 4.2's revision: the categories area's two tables point at `households`, `accounts`
    # and `transactions`, so a `TRUNCATE` without them is refused for the reason above.
    "categories": categories_tables.categories,
    "category_rules": categories_tables.category_rules,
    # Slice 4.4's revision: `rule_application_changes` points at `households`, `transactions`,
    # `categories`, `category_rules` and `members`, so a `TRUNCATE` without it is refused too.
    "rule_application_changes": categories_tables.rule_application_changes,
    # Slice 5.2's revision: the bills area's five tables point at `households`, `members`,
    # `accounts`, `transactions` and `categories`, and `bills` points at `bill_candidates`, so a
    # `TRUNCATE` without them is refused by PostgreSQL for the reason above.
    "bill_candidates": bills_tables.bill_candidates,
    "bills": bills_tables.bills,
    "bill_occurrences": bills_tables.bill_occurrences,
    "bill_dismissals": bills_tables.bill_dismissals,
    "bill_price_history": bills_tables.bill_price_history,
    # Slice 5.4's revision: `bill_unmatches` points at `households`, `bills`, `transactions` and
    # `members`, so a `TRUNCATE` without it is refused by PostgreSQL for the reason above.
    "bill_unmatches": bills_tables.bill_unmatches,
    # Slices 7.2's and 7.4g3's revisions: the insights area's four tables point at `households` and
    # `members`, so a `TRUNCATE` without them is refused by PostgreSQL for the same reason.
    "insights": insights_tables.insights,
    "insight_evidence": insights_tables.insight_evidence,
    "insight_states": insights_tables.insight_states,
    "insight_runs": insights_tables.insight_runs,
    # Slice 10.2's revision: the narration's settings and the record each call leaves point at
    # `households` and `members`, so a `TRUNCATE` without them is refused by PostgreSQL for the same
    # reason. Slice 10.4's revision, the narration a member was given, points at both as well.
    "narration_settings": narration_tables.narration_settings,
    "narration_calls": narration_tables.narration_calls,
    "narration_answers": narration_tables.narration_answers,
    # Slice 16.3's revision: the tags area's two tables point at `households`, `categories` and
    # `transactions`, and `transactions` is cleared here, so a `TRUNCATE` without them is refused.
    "tags": tags_tables.tags,
    "transaction_tags": tags_tables.transaction_tags,
}
TRUNCATE_ALL = sa.text(f"TRUNCATE TABLE {', '.join(sorted(TABLES))}")


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(_truncate(database))


@pytest.fixture
def app(database: TestDatabase) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database, clock=CLOCK)


async def _truncate(database: TestDatabase) -> None:
    async with database.connect() as connection, connection.begin():
        await connection.execute(TRUNCATE_ALL)


async def rows(database: TestDatabase, table: sa.Table) -> list[dict[str, Any]]:
    """Every row of `table` as the database holds it, read straight from where the request wrote."""
    async with database.connect() as connection:
        result = await connection.execute(sa.select(table))
        return [dict(row) for row in result.mappings()]


async def count(database: TestDatabase, name: str) -> int:
    """How many rows the table `name` holds."""
    return len(await rows(database, TABLES[name]))


async def assert_nothing_was_created(database: TestDatabase) -> None:
    """`IDN-R05`: a refused setup creates no household, no member, no session and no audit line."""
    for table in ("households", "members", "sessions", "audit_events"):
        assert await count(database, table) == 0, f"a refused setup wrote to {table}"


def cookies_in(response: httpx.Response, name: str) -> list[str]:
    """Every `Set-Cookie` line the response carries for `name`, lower-cased, one per line."""
    return [
        header.lower()
        for header in response.headers.get_list("set-cookie")
        if header.lower().startswith(f"{name}=")
    ]


@pytest.mark.anyio
async def test_IDN_S01_only_setup_answers_while_no_household_exists(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R01`: the setup page answers, and every other page and API route is refused."""
    async with api.client(app) as client:
        opened = await api.open_setup(client)
        assert opened.status_code == 200
        assert opened.json()["open"] is True
        assert opened.json()["currency"] == "USD"

        for path in ("/api/household", "/api/members", "/api/sessions"):
            response = await client.get(path)
            assert response.status_code == 409
            # The refusal carries a code a client can branch on and nothing else: no household
            # data.
            assert response.json() == {
                "error": {
                    "code": "setup_required",
                    "message": "Spendle has not been set up yet.",
                }
            }
        refused_write = await client.post("/api/sign-in", json={"login_name": "sam"})
        assert refused_write.status_code == 409
        assert refused_write.json()["error"]["code"] == "setup_required"

        # A health route is not an application route: the container's own healthcheck must answer,
        # or the instance could never be reached to set it up.
        assert (await client.get("/healthz")).status_code == 200

        # What the gate refused above is not the route's own answer: with a household in place
        # these paths answer for themselves. `/api/members` is the member list slice 1.5 added,
        # and this client is signed in as the Founder by the setup it just made, so it is answered
        # (200); `/api/household` answers the settings to every member since slice 9.7
        # (`OPS-R35`), so reading it is answered too rather than being a 405; and a path that
        # names no route at all is a 404.
        assert (await api.set_up(client)).status_code == 201
        listed = await client.get("/api/members")
        assert listed.status_code == 200
        assert [one["login_name"] for one in listed.json()["members"]] == ["sam"]
        assert (await client.get("/api/household")).status_code == 200
        assert (await client.get("/api/nothing-here")).status_code == 404


@pytest.mark.anyio
async def test_IDN_S02_setup_creates_the_household_the_founder_and_a_signed_in_session(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R02`, `IDN-R03`: one household in USD, one active Owner, and a session to carry."""
    async with api.client(app) as client:
        response = await api.set_up(client)
        session_token = client.cookies.get(api.SESSION_COOKIE)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["household"]["name"] == "The Smiths"
    assert body["household"]["currency"] == "USD"
    assert body["household"]["time_zone"] == "America/New_York"
    assert body["household"]["created_at"].startswith(NOW.isoformat()[:19])
    assert body["member"]["login_name"] == "sam"
    assert body["member"]["display_name"] == "Sam"
    assert body["member"]["role"] == "OWNER"
    assert body["member"]["status"] == "ACTIVE"
    assert session_token is not None, "the response carried no signed-in session"

    households = await rows(database, tables.households)
    assert len(households) == 1
    assert households[0]["currency"] == "USD"
    assert households[0]["time_zone"] == "America/New_York"
    assert households[0]["created_at"] == NOW

    members = await rows(database, tables.members)
    assert len(members) == 1
    assert members[0]["role"] == "OWNER"
    assert members[0]["status"] == "ACTIVE"
    assert members[0]["household_id"] == households[0]["id"]
    assert members[0]["password_hash"].startswith("$argon2id$")
    assert members[0]["created_at"] == NOW

    sessions = await rows(database, tables.sessions)
    assert len(sessions) == 1
    assert sessions[0]["member_id"] == members[0]["id"]
    assert sessions[0]["household_id"] == households[0]["id"]
    assert sessions[0]["created_at"] == NOW
    assert sessions[0]["last_seen_at"] == NOW
    # `IDN-R38`: the cookie carries a token, and what is stored is a hash of it and nothing else.
    settings = read_settings(environment_with(DATABASE_URL=database.url))
    key = settings.session_secret.encode("utf-8")
    assert sessions[0]["token_hash"] == token_hash(session_token, key=key)
    assert session_token not in response.text


@pytest.mark.anyio
async def test_IDN_S03_the_setup_route_is_refused_once_a_household_exists(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R01`: once a household exists, setup refuses every request, permanently."""
    async with api.client(app) as client:
        assert (await api.set_up(client)).status_code == 201
        second_page = await api.open_setup(client)
        stale_token = "any-token-at-all"
        second_submission = await api.submit_setup(client, token=stale_token)

    for refused in (second_page, second_submission):
        assert refused.status_code == 409
        assert refused.json()["error"]["code"] == "setup_already_done"
    assert await count(database, "households") == 1
    assert await count(database, "members") == 1


@pytest.mark.anyio
async def test_IDN_S04_two_setups_at_the_same_time_settle_to_one(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R04`: exactly one succeeds, and the instance ends with one household and one Founder."""
    async with api.client(app) as first, api.client(app) as second:
        first_token = (await api.open_setup(first)).json()["csrf_token"]
        second_token = (await api.open_setup(second)).json()["csrf_token"]
        responses = await asyncio.gather(
            api.submit_setup(first, token=first_token),
            api.submit_setup(second, token=second_token),
        )

    assert sorted(response.status_code for response in responses) == [201, 409]
    refused = next(response for response in responses if response.status_code == 409)
    assert refused.json()["error"]["code"] == "setup_already_done"
    assert await count(database, "households") == 1
    assert await count(database, "members") == 1
    assert await count(database, "sessions") == 1


@pytest.mark.anyio
async def test_IDN_S05_a_login_name_of_two_characters_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R05`, `IDN-R14`: the form is told which field is wrong, and nothing is created."""
    async with api.client(app) as client:
        response = await api.set_up(client, login_name="ab")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_login_name"
    assert response.json()["error"]["field"] == "login_name"
    await assert_nothing_was_created(database)


@pytest.mark.anyio
async def test_IDN_S06_a_password_of_eleven_characters_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R05`, `IDN-R16`: the password's length is a rule, and the field is named."""
    too_short = "elevenchars"
    async with api.client(app) as client:
        response = await api.set_up(client, password=too_short)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_password"
    assert response.json()["error"]["field"] == "password"
    await assert_nothing_was_created(database)


@pytest.mark.anyio
async def test_IDN_S07_an_email_address_as_a_login_name_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R15`: login names are internal, and one shaped like an email address is refused."""
    async with api.client(app) as client:
        response = await api.set_up(client, login_name="sam@example.com")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_login_name"
    await assert_nothing_was_created(database)


@pytest.mark.anyio
async def test_IDN_R02_a_setup_whose_second_write_fails_leaves_nothing_behind(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R02`, `SPD-R26`: the household, the Founder and the session are one transaction.

    The display name here passes every rule of the credentials module and is refused by PostgreSQL
    itself: a NUL character cannot be held in a text column. The household is written first, so
    this is the real case the rule is about — a write that fails part way, with a row already in
    the transaction — rather than a refusal that happens before anything is written.
    """
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url=api.BASE_URL) as client:
        opened = await api.open_setup(client)
        response = await api.submit_setup(
            client, token=opened.json()["csrf_token"], display_name="Sa\u0000m"
        )

    assert response.status_code == 500, "PostgreSQL refused the member, so the request failed"
    await assert_nothing_was_created(database)


@pytest.mark.anyio
async def test_IDN_R03_the_currency_is_usd_and_is_not_selectable(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R03`: setup carries no currency, and one it is offered is refused, not ignored."""
    async with api.client(app) as client:
        offered = await api.set_up(client, currency="EUR")
        assert offered.status_code == 422
        await assert_nothing_was_created(database)

        accepted = await api.set_up(client)
        assert accepted.status_code == 201
        assert accepted.json()["household"]["currency"] == "USD"

    assert [row["currency"] for row in await rows(database, tables.households)] == ["USD"]


@pytest.mark.anyio
async def test_IDN_R17_the_password_is_stored_only_as_an_argon2id_hash(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R17`: an Argon2id hash with a salt, and the plaintext nowhere — row, body or log."""
    stream = io.StringIO()
    configure_logging(level="debug", stream=stream)

    async with api.client(app) as client:
        response = await api.set_up(client)

    assert response.status_code == 201
    stored = (await rows(database, tables.members))[0]["password_hash"]
    assert stored.startswith("$argon2id$")
    # `$argon2id$v=…$m=…,t=…,p=…$<salt>$<hash>`: five separators, and the salt is not empty.
    scheme, version, parameters, salt, digest = stored.split("$")[1:]
    assert scheme == "argon2id"
    assert version.startswith("v=")
    assert "m=" in parameters
    assert "t=" in parameters
    assert salt
    assert digest
    assert api.PASSWORD not in stored
    assert api.PASSWORD not in response.text
    assert api.PASSWORD not in stream.getvalue(), "the password reached a log line"


@pytest.mark.anyio
async def test_IDN_R39_the_session_cookie_is_httponly_and_samesite_lax(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R39`: JavaScript cannot read the cookie, and another origin does not send it."""
    async with api.client(app) as client:
        response = await api.set_up(client)

    session_cookies = cookies_in(response, api.SESSION_COOKIE)
    assert len(session_cookies) == 1
    assert "httponly" in session_cookies[0]
    assert "samesite=lax" in session_cookies[0]
    # Plain HTTP, which development mode allows, so the cookie is not `Secure`.
    assert "secure" not in session_cookies[0]


@pytest.mark.anyio
async def test_IDN_R39_the_session_cookie_is_secure_over_https(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R39`: a session made over HTTPS carries `Secure`, so it never travels in the clear."""
    async with api.client(app, base_url=api.HTTPS_BASE_URL) as client:
        response = await api.set_up(client)

    session_cookies = cookies_in(response, api.SESSION_COOKIE)
    assert len(session_cookies) == 1
    assert "secure" in session_cookies[0]
    assert "httponly" in session_cookies[0]


@pytest.mark.anyio
async def test_IDN_R41_a_setup_that_does_not_bring_the_token_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R41`: the one write there is before any session exists still needs the token."""
    async with api.client(app) as client:
        without_a_token = await api.submit_setup(client, token=None)
        assert without_a_token.status_code == 403
        assert without_a_token.json()["error"]["code"] == "cross_site_refused"

        await api.open_setup(client)
        wrong_token = "not-the-token-this-page-issued"
        with_a_wrong_token = await api.submit_setup(client, token=wrong_token)
        assert with_a_wrong_token.status_code == 403
        assert with_a_wrong_token.json()["error"]["code"] == "cross_site_refused"

    await assert_nothing_was_created(database)


@pytest.mark.anyio
async def test_IDN_R51_setup_is_recorded_in_the_audit_trail(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R51`: the act is recorded with the acting member, the time, and what it made."""
    async with api.client(app) as client:
        assert (await api.set_up(client)).status_code == 201

    events = await rows(database, tables.audit_events)
    assert len(events) == 1
    founder = (await rows(database, tables.members))[0]
    assert events[0]["kind"] == "setup"
    assert events[0]["acting_member_id"] == founder["id"]
    assert events[0]["household_id"] == founder["household_id"]
    assert events[0]["at"] == NOW
    assert events[0]["details"]["household_name"] == "The Smiths"


@pytest.mark.anyio
async def test_IDN_R41_setup_hands_back_a_readable_copy_of_the_session_token(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R41`: the session the Founder is signed in with is usable from a reloaded tab."""
    async with api.client(app) as client:
        response = await api.set_up(client)

        assert response.status_code == 201
        handed = cookies_in(response, api.CSRF_COOKIE)
        assert len(handed) == 1
        assert "httponly" not in handed[0], "the token is the one a script has to read"
        assert "samesite=lax" in handed[0]
        # What the browser now holds is the token its writes must carry (`IDN-R41`).
        assert client.cookies.get(api.CSRF_COOKIE) == response.json()["csrf_token"]
