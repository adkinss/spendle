"""The identity tables, and the rows a test of slice 1.5 needs to arrange (`PLAN.md` section 4).

The route that makes a second member arrives in slice 1.6 (an invitation accepted, `IDN-R23`), and
it is the subject of other tests rather than their setup, so a member who is neither the Founder nor
anything a route under test made is written here. It goes through the same hasher and the same table
metadata the application uses, into the real PostgreSQL of `docker-compose.yml`: nothing of the
application is doubled, and every test reads the result back out of the tables rather than trusting
a status code.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import httpx
import sqlalchemy as sa

from spendle.identity.adapters import tables
from spendle.identity.adapters.passwords import Argon2idHasher
from spendle.identity.domain.members import Status
from spendle.identity.domain.tokens import token_hash
from spendle.operations.adapters.environment import read_settings
from spendle.shared.domain.viewer import Role
from tests.support import api
from tests.support.database import TestDatabase
from tests.support.environment import environment_with

#: The tables these tests read and clear, by name, so no helper builds SQL from a string.
TABLES: dict[str, sa.Table] = {
    "households": tables.households,
    "members": tables.members,
    "sessions": tables.sessions,
    "sign_in_attempts": tables.sign_in_attempts,
    "invites": tables.invites,
    "resets": tables.resets,
    "audit_events": tables.audit_events,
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

    The id is returned because a route under test is addressed by it. `deactivated_at` has to agree
    with `status` (`members.deactivation_and_its_time_agree`), so a caller asking for a deactivated
    member also says when it happened.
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


def digest_of(database: TestDatabase, token: str) -> str:
    """What the sessions table stores in place of `token` (`IDN-R38`)."""
    settings = read_settings(environment_with(DATABASE_URL=database.url))
    return token_hash(token, key=settings.session_secret.encode())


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
    the idle clock, so the only way to say "last seen ten days ago" or "made thirty-one days ago" is
    to write those instants on the row.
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


def browser_token(client: httpx.AsyncClient) -> str:
    """The session token this browser is holding, or a failure that says it holds none."""
    held = client.cookies.get(api.SESSION_COOKIE)
    assert held is not None, "the browser is holding no session cookie"
    return str(held)
