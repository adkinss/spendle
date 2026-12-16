"""The identity tables, and the rows a test of slices 1.5 and 1.6 arrange (`PLAN.md` section 4).

Most of these tests are about one act, so the state they start from is written here rather than
made by a route: a member who is neither the Founder nor anyone a route under test made, an
invitation that has already expired, or fifty of them pending, which is what `IDN-R22`'s limit is
about. Every row goes through the same table metadata and the same hasher the application uses,
into the real PostgreSQL of `docker-compose.yml`: nothing of the application is doubled, and every
test reads the result back out of the tables rather than trusting a status code.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import httpx
import sqlalchemy as sa

from spendle.accounts.adapters import tables as accounts_tables
from spendle.bills.adapters import tables as bills_tables
from spendle.categories.adapters import tables as categories_tables
from spendle.identity.adapters import tables
from spendle.identity.adapters.passwords import Argon2idHasher
from spendle.identity.domain.links import INVITATION_LIFETIME, RESET_LIFETIME, InvitationState
from spendle.identity.domain.members import Status
from spendle.identity.domain.tokens import token_hash
from spendle.insights.adapters import tables as insights_tables
from spendle.narration.adapters import tables as narration_tables
from spendle.operations.adapters import tables as operations_tables
from spendle.operations.adapters.environment import read_settings
from spendle.shared.domain.viewer import Role
from spendle.sync.adapters import tables as sync_tables
from spendle.tags.adapters import tables as tags_tables
from tests.support import api
from tests.support.database import TestDatabase
from tests.support.environment import environment_with

#: An invitation's token, as a test writes one into the schema: only its hash is ever stored.
INVITATION_TOKEN = "an-invitation-token"
#: A reset link's token, as a test writes one into the schema: only its hash is ever stored.
RESET_TOKEN = "a-reset-token"

#: The tables these tests read and clear, by name, so no helper builds SQL from a string.
TABLES: dict[str, sa.Table] = {
    "households": tables.households,
    "members": tables.members,
    "sessions": tables.sessions,
    "sign_in_attempts": tables.sign_in_attempts,
    "invites": tables.invites,
    "resets": tables.resets,
    # Slice 1.7's revision: the asks `IDN-R31` counts, and the requests an Owner acts on.
    "reset_asks": tables.reset_asks,
    "reset_requests": tables.reset_requests,
    "audit_events": tables.audit_events,
    # Slice 2.2's revision: the accounts area's tables point at `households` and `members`, so a
    # `TRUNCATE` without them is refused by PostgreSQL (`fk_accounts_household_id` and its
    # siblings) for the same reason slice 1.7's note above records. Slice 2.5's
    # `transfer_dismissals` is among them, because `transactions` is one of the tables cleared
    # here and PostgreSQL refuses to truncate a table another one points at.
    "accounts": accounts_tables.accounts,
    "balance_snapshots": accounts_tables.balance_snapshots,
    "transactions": accounts_tables.transactions,
    "transaction_splits": accounts_tables.transaction_splits,
    "transfer_links": accounts_tables.transfer_links,
    "transfer_dismissals": accounts_tables.transfer_dismissals,
    # Slice 22.2's revision: the paid-through link and the pairs a member has answered about. They
    # are here for the same reason as the two above them: `transactions` is cleared here too, and
    # PostgreSQL refuses to truncate a table another one points at.
    "paid_through_links": accounts_tables.paid_through_links,
    "paid_through_dismissals": accounts_tables.paid_through_dismissals,
    "account_grants": accounts_tables.account_grants,
    # Slice 3.4's revision: the sync area's tables point at `households`, `members` and
    # `accounts`, so a `TRUNCATE` without them is refused by PostgreSQL
    # (`fk_connections_household_id`, `fk_connection_accounts_spendle_account_id` and their
    # siblings) for the reason above.
    "connections": sync_tables.connections,
    "connection_accounts": sync_tables.connection_accounts,
    "sync_runs": sync_tables.sync_runs,
    # Slice 27.3's revision: the household's Plaid keys point at `households` and `members`, so a
    # `TRUNCATE` without them is refused by PostgreSQL for the reason above.
    "plaid_keys": sync_tables.plaid_keys,
    # Slice 27.4's revision: a Plaid connection's Item points at `connections`, so a `TRUNCATE` of
    # `connections` without it is refused for the reason above.
    "plaid_items": sync_tables.plaid_items,
    # Slice 4.2's revision: the categories area's two tables point at `households`, `accounts` and
    # `transactions`, and `transactions` and `transaction_splits` now point at `categories`, so a
    # `TRUNCATE` without them is refused by PostgreSQL for the reason above.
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
    # Slice 9.3's revision: the worker's own record of its jobs (`OPS-R15`), which points at nothing
    # and which nothing points at, so it is cleared for the ordinary reason — one test must not meet
    # another's runs — rather than because PostgreSQL refuses a `TRUNCATE` without it.
    "job_runs": operations_tables.job_runs,
    # Slice 10.2's revision: the narration's settings and the record each call leaves, which point
    # at `households` and `members`, so a `TRUNCATE` without them is refused by PostgreSQL for the
    # reason the earlier revisions' notes record.
    "narration_settings": narration_tables.narration_settings,
    "narration_calls": narration_tables.narration_calls,
    # Slice 10.4's revision: the narration a member was given, which points at `households` and
    # `members` too — so it is named for the same reason, and because one test's stored answer must
    # not be read by the next test's request.
    "narration_answers": narration_tables.narration_answers,
    # Slice 16.3's revision: the tags area's two tables point at `households`, `categories` and
    # `transactions`, and `transactions` is one of the tables cleared here, so a `TRUNCATE` without
    # them is refused by PostgreSQL for the reason the earlier revisions' notes record.
    "tags": tags_tables.tags,
    "transaction_tags": tags_tables.transaction_tags,
}
TRUNCATE_ALL = sa.text(f"TRUNCATE TABLE {', '.join(sorted(TABLES))}")


async def truncate(database: TestDatabase) -> None:
    """Empty every table, because a household is a singleton and one test must not meet another."""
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


async def the_household(database: TestDatabase) -> dict[str, Any]:
    """The one household of `IDN-R01`, as the database holds it."""
    held = await rows(database, tables.households)
    assert len(held) == 1, f"the instance holds {len(held)} households, not one"
    return held[0]


async def member_row(database: TestDatabase, login_name: str) -> dict[str, Any]:
    """The stored member named `login_name`, as the database holds them."""
    held = [row for row in await rows(database, tables.members) if row["login_name"] == login_name]
    assert held, f"no member named {login_name}"
    return held[0]


async def session_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored session, oldest first, as the database holds it (`IDN-R38`)."""
    held = await rows(database, tables.sessions)
    return sorted(held, key=lambda row: (row["created_at"], str(row["id"])))


async def audit_rows(database: TestDatabase, kind: str | None = None) -> list[dict[str, Any]]:
    """The audit trail, oldest first, or only the records of one kind of act (`IDN-R51`)."""
    held = [
        row
        for row in await rows(database, tables.audit_events)
        if kind is None or row["kind"] == kind
    ]
    return sorted(held, key=lambda row: (row["at"], str(row["id"])))


async def add_member(
    database: TestDatabase,
    *,
    login_name: str,
    created_at: datetime,
    display_name: str | None = None,
    role: Role = Role.MEMBER,
    status: Status = Status.ACTIVE,
    password: str = api.PASSWORD,
    time_zone: str | None = None,
    deactivated_at: datetime | None = None,
) -> str:
    """A member written straight to the schema, with a real Argon2id hash of `password`.

    The id is returned because a route under test is addressed by it. `deactivated_at` has to
    agree with `status` (`members.deactivation_and_its_time_agree`), so a caller asking for a
    deactivated member also says when it happened.
    """
    household = await the_household(database)
    member_id = str(uuid.uuid4())
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.members).values(
                id=member_id,
                household_id=str(household["id"]),
                login_name=login_name,
                display_name=login_name.title() if display_name is None else display_name,
                password_hash=Argon2idHasher().hash(password),
                role=role.value,
                status=status.value,
                time_zone=time_zone,
                created_at=created_at,
                deactivated_at=deactivated_at,
            )
        )
    return member_id


async def invitation_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored invitation, oldest first, as the database holds it (`IDN-R20`)."""
    held = await rows(database, tables.invites)
    return sorted(held, key=lambda row: (row["created_at"], str(row["id"])))


async def invitation_row(database: TestDatabase, token: str) -> dict[str, Any]:
    """The stored invitation whose link carries `token`, as the database holds it."""
    digest = digest_of(database, token)
    held = [row for row in await invitation_rows(database) if row["token_hash"] == digest]
    assert len(held) == 1, f"{len(held)} invitations match that token, not one"
    return held[0]


async def add_invitation(
    database: TestDatabase,
    *,
    created_at: datetime,
    token: str = INVITATION_TOKEN,
    role: Role = Role.MEMBER,
    state: InvitationState = InvitationState.PENDING,
    accepted_at: datetime | None = None,
    created_by: str | None = None,
) -> str:
    """An invitation written straight to the schema, for the state a test needs to start from.

    The route an Owner creates one with is `IDN-R19`'s and is the subject of other tests; what
    these helpers arrange is a household that already holds one invitation, or fifty, or one that
    expired last week. `IDN-R20` is kept honest here too: what goes into `token_hash` is the
    digest of a token, never the token. The id is returned because a route under test is addressed
    by it.
    """
    household = await the_household(database)
    invitation_id = str(uuid.uuid4())
    if created_by is None:
        created_by = str((await member_row(database, "sam"))["id"])
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.invites).values(
                id=invitation_id,
                household_id=str(household["id"]),
                token_hash=digest_of(database, token),
                role=role.value,
                created_by_member_id=created_by,
                created_at=created_at,
                expires_at=created_at + INVITATION_LIFETIME,
                state=state.value,
                accepted_at=accepted_at,
            )
        )
    return invitation_id


async def age_invitation(database: TestDatabase, *, token: str, created_at: datetime) -> None:
    """Give a stored invitation the instants of one made earlier, which is how a link expires.

    `IDN-R21` is seven days, and the schema keeps the expiry seven days after the creation
    (`invites.an_invitation_expires_in_seven_days`), so the two move together: this writes a link
    that was made last week, with the expiry that belongs to it.
    """
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.update(tables.invites)
            .where(tables.invites.c.token_hash == digest_of(database, token))
            .values(created_at=created_at, expires_at=created_at + INVITATION_LIFETIME)
        )


def digest_of(database: TestDatabase, token: str) -> str:
    """What the sessions table stores in place of `token` (`IDN-R38`)."""
    settings = read_settings(environment_with(DATABASE_URL=database.url))
    return token_hash(token, key=settings.session_secret.encode())


async def reset_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored reset link, oldest first, as the database holds it (`IDN-R27`)."""
    held = await rows(database, tables.resets)
    return sorted(held, key=lambda row: (row["created_at"], str(row["id"])))


async def reset_row(database: TestDatabase, token: str) -> dict[str, Any]:
    """The stored reset link whose token is `token`, as the database holds it."""
    digest = digest_of(database, token)
    held = [row for row in await reset_rows(database) if row["token_hash"] == digest]
    assert len(held) == 1, f"{len(held)} reset links match that token, not one"
    return held[0]


async def add_reset(
    database: TestDatabase,
    *,
    created_at: datetime,
    login_name: str = "sam",
    token: str = RESET_TOKEN,
    created_by: str | None = "sam",
    used_at: datetime | None = None,
) -> str:
    """A reset link written straight to the schema, for the state a test needs to start from.

    `created_by` of `None` is `IDN-R32`'s link: the recovery command has no session and no member
    behind it, so the reset it prints names no creator. The id is returned because a route under
    test is addressed by it.
    """
    household = await the_household(database)
    member = await member_row(database, login_name)
    creator = None if created_by is None else str((await member_row(database, created_by))["id"])
    reset_id = str(uuid.uuid4())
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.resets).values(
                id=reset_id,
                household_id=str(household["id"]),
                member_id=str(member["id"]),
                created_by_member_id=creator,
                token_hash=digest_of(database, token),
                created_at=created_at,
                expires_at=created_at + RESET_LIFETIME,
                used_at=used_at,
            )
        )
    return reset_id


async def age_reset(database: TestDatabase, *, token: str, created_at: datetime) -> None:
    """Give a stored reset link the instants of one made earlier, which is how it expires.

    `IDN-R28` is one hour, and the schema keeps the expiry an hour after the creation
    (`resets.a_reset_expires_in_an_hour`), so the two move together: this writes a link made
    before the hour it lives.
    """
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.update(tables.resets)
            .where(tables.resets.c.token_hash == digest_of(database, token))
            .values(created_at=created_at, expires_at=created_at + RESET_LIFETIME)
        )


async def reset_ask_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored ask, oldest first, as the database holds it (`IDN-R31`).

    The asks are the counter, and nothing else: they hold no member, so a household can see how
    many were made from an address without learning which names they were about.
    """
    held = await rows(database, tables.reset_asks)
    return sorted(held, key=lambda row: (row["requested_at"], str(row["id"])))


async def reset_request_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored reset request, oldest first, as the database holds it (`IDN-R31`)."""
    held = await rows(database, tables.reset_requests)
    return sorted(held, key=lambda row: (row["requested_at"], str(row["id"])))


async def age_session(
    database: TestDatabase,
    *,
    token: str,
    created_at: datetime,
    last_seen_at: datetime,
    expires_at: datetime,
) -> None:
    """Give a stored session instants of its own, which is how a test ages one without waiting.

    `IDN-R40` is about fourteen days of idleness and thirty days in total, and every use refreshes
    the idle clock, so the only way to say "last seen ten days ago" or "made thirty-one days ago"
    is to write those instants on the row.
    """
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.update(tables.sessions)
            .where(tables.sessions.c.token_hash == digest_of(database, token))
            .values(created_at=created_at, last_seen_at=last_seen_at, expires_at=expires_at)
        )


def the_session(held: list[dict[str, Any]], *, digest: str) -> dict[str, Any]:
    """The one session whose stored hash is `digest`."""
    found = [row for row in held if row["token_hash"] == digest]
    assert len(found) == 1, f"{len(found)} sessions match that token, not one"
    return found[0]


def session_cookie_header(response: httpx.Response) -> str:
    """The one `Set-Cookie` header that hands out the session, and its flags (`IDN-R39`).

    A response can carry more than one cookie — setup's own cookie is cleared on the way out — so
    the header is found by name rather than by position, and more than one match is a fault worth
    failing on rather than a header to pick from.
    """
    held = [
        header
        for header in response.headers.get_list("set-cookie")
        if header.startswith(f"{api.SESSION_COOKIE}=")
    ]
    assert len(held) == 1, f"{len(held)} session cookies in one response"
    return held[0]


def csrf_cookie_header(response: httpx.Response) -> str:
    """The one `Set-Cookie` header that hands out the session's own token (`IDN-R41`).

    It is found by name rather than by position, because a response can carry more than one
    cookie, and the value it carries is the one a write must repeat in the header.
    """
    held = [
        header
        for header in response.headers.get_list("set-cookie")
        if header.startswith(f"{api.CSRF_COOKIE}=")
    ]
    assert len(held) == 1, f"{len(held)} readable-token cookies in one response"
    return held[0]


def browser_token(client: httpx.AsyncClient) -> str:
    """The session token this browser is holding, or a failure that says it holds none."""
    held = client.cookies.get(api.SESSION_COOKIE)
    assert held is not None, "the browser is holding no session cookie"
    return str(held)
