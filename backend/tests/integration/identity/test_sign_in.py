"""Sign-in, sign-out and lockout, end to end: `IDN-S30` to `IDN-S35` and `IDN-S37` of slice 1.4.

The real HTTP layer the entrypoint builds, over a database the migrations made, with the clock
handed in (`FCT-R03`). Every test follows the requirement rather than the implementation: a
refusal is read as the body a client branches on, and what it did is read out of the tables rather
than trusted from a status code.

Four things in this file are decisions rather than quotations, and each is in the slice's note:

- **A malformed login name is a field refusal; one that is merely unknown is the generic one.**
  `IDN-R34` fixes one message for a name that is unknown, a password that is wrong and a member
  who is deactivated. A name that is not a login name at all (`IDN-R14`) leaks nothing about
  anyone, so it stays a form mistake with its field named.
- **A locked attempt is refused before it is counted.** Otherwise every attempt after the fifth
  would renew the window, and `IDN-R35`'s "the lock clears on its own" could never happen.
- **An ended session is refused when it is used, and signing out is how this slice uses one.**
  `S37` needs a route that uses a session, and `S34` needs signing out twice to succeed: a session
  that was signed out is deleted, so the second call finds nothing and succeeds, while one that
  ran out of time is still stored and is refused.
- **`IDN-R41` is enforced on sign-out.** It is a request that changes data and it has a session,
  so it must carry that session's own token. Sign-in itself has no session to take a token from,
  and what this slice does about that is stated in the progress note.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import sqlalchemy as sa
from starlette.types import ASGIApp

from spendle.accounts.adapters import tables as accounts_tables
from spendle.bills.adapters import tables as bills_tables
from spendle.categories.adapters import tables as categories_tables
from spendle.identity.adapters import tables
from spendle.identity.adapters.passwords import Argon2idHasher
from spendle.identity.domain.tokens import token_hash
from spendle.insights.adapters import tables as insights_tables
from spendle.narration.adapters import tables as narration_tables
from spendle.operations.adapters.environment import read_settings
from spendle.sync.adapters import tables as sync_tables
from spendle.tags.adapters import tables as tags_tables
from tests.support import api
from tests.support.database import TestDatabase
from tests.support.environment import environment_with
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
ADDRESS = api.CLIENT_ADDRESS
ANOTHER_ADDRESS = "198.51.100.9"
# `IDN-R34`'s one refusal, word for word from the approved `sign-in.html` (`docs/mocks/phase-01`).
REFUSAL_MESSAGE = (
    "Those details did not work. The login name or the password did not match, or that member is"
    " not active. Nothing was changed."
)
WRONG_PASSWORD = "not-the-right-passphrase"
# A token that is not the one the session was handed, for the refusal `IDN-R41` promises.
WRONG_TOKEN = "not-the-session-token"
# The five of `IDN-R35` and the fifteen minutes around it, as the spec states them.
FIVE = 5
FIFTEEN_MINUTES = timedelta(minutes=15)
# What a refusal by `IDN-R34` must cost at the least: an Argon2id verification, not a lookup. The
# library's own parameters spend tens of milliseconds; this floor is well under that and well over
# what a refusal that never hashed anything would take.
VERIFICATION_FLOOR = 0.01
# The tables these tests read and clear, by name, so no helper builds SQL from a string.
TABLES: dict[str, sa.Table] = {
    "households": tables.households,
    "members": tables.members,
    "sessions": tables.sessions,
    "sign_in_attempts": tables.sign_in_attempts,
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
def clock() -> FixedClock:
    """The instant these tests call now, and the one every test may move."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database, clock=clock)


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


def digest_of(database: TestDatabase, token: str) -> str:
    """What the sessions table stores in place of `token` (`IDN-R38`)."""
    settings = read_settings(environment_with(DATABASE_URL=database.url))
    return token_hash(token, key=settings.session_secret.encode())


def cookie_token(client: httpx.AsyncClient) -> str:
    """The session token this browser is holding."""
    held = client.cookies.get(api.SESSION_COOKIE)
    assert held is not None, "the browser is holding no session cookie"
    return str(held)


@asynccontextmanager
async def ready(app: ASGIApp, *, address: str = ADDRESS) -> AsyncIterator[httpx.AsyncClient]:
    """A browser that has set this instance up, and holds no session of its own afterwards."""
    async with api.client(app, client_address=address) as client:
        assert (await api.set_up(client)).status_code == 201
        client.cookies.clear()
        yield client


async def add_deactivated_member(
    database: TestDatabase, *, login_name: str, password: str = api.PASSWORD
) -> str:
    """A member who cannot sign in, written straight to the schema.

    `IDN-R44`'s route deactivates a member and arrives in slice 1.8; `IDN-R34` needs only that a
    deactivated member exists and holds a real password hash, which this writes through the same
    hasher the application uses.
    """
    async with database.connect() as connection, connection.begin():
        holder = await connection.execute(sa.select(tables.households.c.id))
        household_id = str(holder.scalar_one())
        member_id = str(uuid.uuid4())
        await connection.execute(
            sa.insert(tables.members).values(
                id=member_id,
                household_id=household_id,
                login_name=login_name,
                display_name=login_name.title(),
                password_hash=Argon2idHasher().hash(password),
                role="MEMBER",
                status="DEACTIVATED",
                time_zone=None,
                created_at=NOW,
                deactivated_at=NOW,
            )
        )
        return member_id


async def age_session(
    database: TestDatabase,
    *,
    token: str,
    created_at: datetime,
    last_seen_at: datetime,
    expires_at: datetime,
) -> None:
    """Give a stored session instants of its own, which is how a test ages one without waiting.

    `IDN-R40` is about fourteen days and thirty of them, so there is no other way to say "this
    session was last seen two weeks ago" for a route that ends the session the moment it is used.
    """
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.update(tables.sessions)
            .where(tables.sessions.c.token_hash == digest_of(database, token))
            .values(created_at=created_at, last_seen_at=last_seen_at, expires_at=expires_at)
        )


async def member_row(database: TestDatabase, login_name: str) -> dict[str, Any]:
    """The stored member named `login_name`, as the database holds them."""
    held = [row for row in await rows(database, tables.members) if row["login_name"] == login_name]
    assert held, f"no member named {login_name}"
    return held[0]


@pytest.mark.anyio
async def test_IDN_S30_the_right_password_creates_a_session_and_the_three_refusals_are_one(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R34`: a session for the right password, and one identical refusal for three causes."""
    async with ready(app) as client:
        signed_in = await api.sign_in(client)
        assert signed_in.status_code == 200
        assert signed_in.json()["member"]["login_name"] == "sam"
        assert client.cookies.get(api.SESSION_COOKIE) is not None
        # Setup's own session, and the one this sign-in just made.
        assert await count(database, "sessions") == 2

        await add_deactivated_member(database, login_name="alex")
        refusals = [
            await api.sign_in(client, password=WRONG_PASSWORD),
            await api.sign_in(client, login_name="nobody"),
            await api.sign_in(client, login_name="alex", password=api.PASSWORD),
        ]

        assert [response.status_code for response in refusals] == [401, 401, 401]
        bodies = [response.json() for response in refusals]
        assert bodies[1] == bodies[2] == bodies[0]
        assert bodies[0]["error"] == {
            "code": "sign_in_refused",
            "message": REFUSAL_MESSAGE,
        }
        assert await count(database, "sessions") == 2, "a refused sign-in created a session"


@pytest.mark.anyio
async def test_IDN_S31_five_failures_lock_the_login_name_until_the_fifteen_minutes_pass(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`IDN-R35`: the sixth attempt is refused even with the right password, and time unlocks it."""
    async with ready(app) as client:
        for _ in range(FIVE):
            refusal = await api.sign_in(client, password=WRONG_PASSWORD)
            assert refusal.status_code == 401

        locked_out = await api.sign_in(client)
        assert locked_out.status_code == 401
        assert locked_out.json()["error"] == {
            "code": "sign_in_refused",
            "message": REFUSAL_MESSAGE,
        }
        assert await count(database, "sessions") == 1, "the locked attempt made a session"
        assert await count(database, "sign_in_attempts") == FIVE

        clock.advance(FIFTEEN_MINUTES)

        signed_in = await api.sign_in(client)
        assert signed_in.status_code == 200
        assert await count(database, "sessions") == 2


@pytest.mark.anyio
async def test_IDN_S32_five_failures_from_one_address_lock_that_address(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R35`: five names from one address are one lockout, and another address is untouched."""
    async with ready(app, address=ANOTHER_ADDRESS) as locked_out:
        for index in range(FIVE):
            refusal = await api.sign_in(locked_out, login_name=f"nobody{index}")
            assert refusal.status_code == 401

        # The sixth attempt from that address is refused though the name and the password are
        # right.
        assert (await api.sign_in(locked_out)).status_code == 401
        assert await count(database, "sessions") == 1

    async with api.client(app, client_address=ADDRESS) as elsewhere:
        assert (await api.sign_in(elsewhere)).status_code == 200
        assert await count(database, "sessions") == 2


@pytest.mark.anyio
async def test_IDN_S33_the_stored_password_is_an_argon2id_hash_and_no_log_line_carries_it(
    database: TestDatabase, app: ASGIApp, caplog: pytest.LogCaptureFixture
) -> None:
    """`IDN-R17`: a hash with a salt of its own, no plaintext anywhere, and nothing in the log."""
    async with ready(app) as client:
        with caplog.at_level(logging.DEBUG):
            signed_in = await api.sign_in(client)
        assert signed_in.status_code == 200
        assert api.PASSWORD not in signed_in.text

    stored = str((await member_row(database, "sam"))["password_hash"])
    parts = stored.split("$")
    assert len(parts) == 6, f"not the shape Argon2id writes: {stored}"
    assert parts[1] == "argon2id"
    assert parts[4], "the stored hash carries no salt"
    assert parts[5], "the stored hash carries no digest"
    assert api.PASSWORD not in stored
    assert "sam" not in stored
    assert all(api.PASSWORD not in record.getMessage() for record in caplog.records)


@pytest.mark.anyio
async def test_IDN_S34_signing_out_twice_succeeds_and_the_session_is_gone(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R36`: signing out ends this session, and asking a second time is safe."""
    async with ready(app) as client:
        token = api.csrf_token_of(await api.sign_in(client))
        held = cookie_token(client)
        assert await count(database, "sessions") == 2

        assert (await api.sign_out(client, token=token)).status_code == 204
        assert (await api.sign_out(client, token=token)).status_code == 204

        digests = [str(row["token_hash"]) for row in await rows(database, tables.sessions)]
        assert digest_of(database, held) not in digests, "the session is still stored"
        assert len(digests) == 1, "setup's own session went with it"


@pytest.mark.anyio
async def test_IDN_S35_a_successful_sign_in_is_recorded_with_the_time_and_the_address(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R37`, `IDN-R51`: one record, naming the member, the instant and the client address."""
    async with ready(app, address=ANOTHER_ADDRESS) as client:
        assert (await api.sign_in(client)).status_code == 200

    recorded = [
        row for row in await rows(database, tables.audit_events) if row["kind"] == "sign_in"
    ]
    assert len(recorded) == 1, f"a sign-in wrote {len(recorded)} records"
    assert recorded[0]["at"] == NOW
    assert recorded[0]["details"]["client_address"] == ANOTHER_ADDRESS
    assert str(recorded[0]["acting_member_id"]) == str((await member_row(database, "sam"))["id"])


@pytest.mark.anyio
async def test_IDN_S37_a_session_that_ended_is_refused_when_it_is_used(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R40`: fourteen days without use and thirty in all, whichever arrives first."""
    async with ready(app) as client:
        idled = await api.sign_in(client)
        idle_token, idle_csrf = cookie_token(client), api.csrf_token_of(idled)
        client.cookies.clear()
        aged = await api.sign_in(client)
        aged_token, aged_csrf = cookie_token(client), api.csrf_token_of(aged)

        # Last seen a fortnight ago, with ten days of its total lifetime still to run.
        await age_session(
            database,
            token=idle_token,
            created_at=NOW - 20 * DAY,
            last_seen_at=NOW - 14 * DAY,
            expires_at=NOW + 10 * DAY,
        )
        # Used an hour ago, and created so long ago that its thirty days are up.
        await age_session(
            database,
            token=aged_token,
            created_at=NOW - 31 * DAY,
            last_seen_at=NOW - HOUR,
            expires_at=NOW - DAY,
        )

        client.cookies.set(api.SESSION_COOKIE, idle_token)
        idled_refusal = await api.sign_out(client, token=idle_csrf)
        client.cookies.set(api.SESSION_COOKIE, aged_token)
        aged_refusal = await api.sign_out(client, token=aged_csrf)

    for refusal in (idled_refusal, aged_refusal):
        assert refusal.status_code == 401
        assert refusal.json()["error"] == {
            "code": "session_expired",
            "message": "This session has ended. Sign in again.",
        }

    # A refused use changes nothing, which is what "ends when it is next used" means in the
    # tables.
    held = {str(row["token_hash"]): row for row in await rows(database, tables.sessions)}
    assert held[digest_of(database, idle_token)]["last_seen_at"] == NOW - 14 * DAY
    assert held[digest_of(database, aged_token)]["last_seen_at"] == NOW - HOUR


@pytest.mark.anyio
async def test_IDN_R34_the_three_refusals_take_about_the_same_time(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R34`: a refusal costs the same whether the name is unknown, the password wrong, or both.

    The tolerance this threshold fixes the requirement's "within a tolerance the tests fix". It is
    loose enough for a loaded machine and tight enough to catch the refusal that short-circuits:
    the unknown login name and the deactivated member are verified against nothing, which costs
    what a verification costs, so the three are within a small factor of one another.
    """
    async with ready(app) as client:
        await add_deactivated_member(database, login_name="alex")
        durations: dict[str, float] = {}
        for login_name, password in (
            ("sam", WRONG_PASSWORD),
            ("nobody", api.PASSWORD),
            ("alex", api.PASSWORD),
        ):
            started = time.perf_counter()
            refused = await api.sign_in(client, login_name=login_name, password=password)
            durations[login_name] = time.perf_counter() - started
            assert refused.status_code == 401

    quickest, slowest = min(durations.values()), max(durations.values())
    assert slowest >= VERIFICATION_FLOOR, f"no refusal spent a verification: {durations}"
    assert quickest >= slowest / 3, f"one refusal is much cheaper than another: {durations}"


@pytest.mark.anyio
async def test_IDN_R35_a_locked_attempt_is_refused_before_it_is_counted(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R35`: the lock clears on its own, which it could not do if it renewed itself."""
    async with ready(app) as client:
        for _ in range(FIVE):
            assert (await api.sign_in(client, password=WRONG_PASSWORD)).status_code == 401
        trail = await rows(database, tables.audit_events)

        assert (await api.sign_in(client, password=WRONG_PASSWORD)).status_code == 401

        assert await count(database, "sign_in_attempts") == FIVE
        assert await rows(database, tables.audit_events) == trail


@pytest.mark.anyio
async def test_IDN_R36_signing_out_without_a_session_cookie_succeeds(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R36`: a browser holding no session is not told off for signing out.

    The instance is set up, so this is a real request to a real route rather than the gate's
    refusal: what is absent is the cookie, which is the state a browser is in before it signs in
    and after it has signed out.
    """
    async with ready(app) as client:
        assert (await api.sign_out(client, token=None)).status_code == 204
        assert await count(database, "sessions") == 1, "setup's own session was ended"


@pytest.mark.anyio
async def test_IDN_R41_signing_out_without_the_sessions_token_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R41`: a request that changes data carries the session's own token."""
    async with ready(app) as client:
        signed_in = await api.sign_in(client)

        without = await api.sign_out(client, token=None)
        wrong = await api.sign_out(client, token=WRONG_TOKEN)

        assert (without.status_code, wrong.status_code) == (403, 403)
        assert wrong.json()["error"]["code"] == "cross_site_refused"
        assert await count(database, "sessions") == 2, "a refused sign-out ended the session"

        ended = await api.sign_out(client, token=api.csrf_token_of(signed_in))
        assert ended.status_code == 204
        assert await count(database, "sessions") == 1


@pytest.mark.anyio
async def test_IDN_R51_a_failed_sign_in_names_the_member_it_was_for(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R51`, `IDN-R37`: a failed sign-in records the member and the address."""
    async with ready(app) as client:
        assert (await api.sign_in(client, password=WRONG_PASSWORD)).status_code == 401

    written = [
        row for row in await rows(database, tables.audit_events) if row["kind"] == "sign_in_failed"
    ]
    assert len(written) == 1
    assert written[0]["at"] == NOW
    assert written[0]["details"] == {"login_key": "sam", "client_address": ADDRESS}
    assert str(written[0]["acting_member_id"]) == str((await member_row(database, "sam"))["id"])


@pytest.mark.anyio
async def test_IDN_R51_a_lockout_is_recorded_once_from_the_fifth_failure(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R51`: five failures, one lockout, and the trail says which name and which address."""
    async with ready(app) as client:
        for _ in range(FIVE):
            assert (await api.sign_in(client, login_name="nobody")).status_code == 401

    records = await rows(database, tables.audit_events)
    failures = [row for row in records if row["kind"] == "sign_in_failed"]
    lockouts = [row for row in records if row["kind"] == "sign_in_lockout"]

    assert len(failures) == FIVE
    assert all(row["acting_member_id"] is None for row in failures)
    assert len(lockouts) == 1, f"the fifth failure wrote {len(lockouts)} lockouts"
    assert lockouts[0]["at"] == NOW
    assert lockouts[0]["details"] == {"login_key": "nobody", "client_address": ADDRESS}
