"""The identity schema and the rules it makes impossible to break: slice 1.2 of `PLAN.md`.

The database is the real one: the tests are handed a database made by the real migrations, and
every row is written through `spendle.identity.adapters.tables`, which is the same metadata the
repositories will use. A migration that drifts from that metadata therefore fails this file.

Two rules of the spec belong to the schema rather than to a rule in Python, and these tests hold
them where no later code can write around them:

- `IDN-R14`: a login name unique within the household without regard to case, and shaped as the
  rule says, so two members cannot share a name that differs only in case.
- `IDN-R07`: a household with at least one `ACTIVE` `OWNER` at all times, which is a deferred
  constraint trigger: it fires at commit, so ownership can move inside one transaction and a
  commit that would leave nobody in charge is refused.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.accounts.adapters import tables as accounts_tables
from spendle.bills.adapters import tables as bills_tables
from spendle.categories.adapters import tables as categories_tables
from spendle.identity.adapters import tables
from spendle.insights.adapters import tables as insights_tables
from spendle.narration.adapters import tables as narration_tables
from spendle.sync.adapters import tables as sync_tables
from spendle.tags.adapters import tables as tags_tables
from tests.support.database import TestDatabase

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
# A real Argon2id hash shape, which is all `IDN-R17` lets a password column hold.
PASSWORD_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$c2FsdHNhbHRzYWx0c2FsdA$"
    "3mFpSHmZz0n1vB0SgH3zN7lYQ0dKQ2v6pLmHq4nD8yE"
)
# The tables by name, so a helper can count or clear one without building SQL from a string.
TABLES: dict[str, sa.Table] = {
    "households": tables.households,
    "members": tables.members,
    "sessions": tables.sessions,
    "invites": tables.invites,
    "resets": tables.resets,
    "audit_events": tables.audit_events,
    # Added by slice 1.4's revision: the failed attempts `IDN-R35` counts.
    "sign_in_attempts": tables.sign_in_attempts,
    # Added by slice 1.7's revision: the asks `IDN-R31` counts, and the requests an Owner acts on.
    "reset_asks": tables.reset_asks,
    "reset_requests": tables.reset_requests,
    # Added by slice 2.2's revision: the accounts area's tables point at `households` and
    # `members`, and slice 2.5's `transfer_dismissals` is among them. `TRUNCATE` without them is
    # refused by PostgreSQL, as the note on the `reset_requests` above says for the same reason.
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
    # Added by slice 3.4's revision: the sync area's tables point at `households`, `members` and
    # `accounts`, so `TRUNCATE` without them is refused for the reason above.
    "connections": sync_tables.connections,
    "connection_accounts": sync_tables.connection_accounts,
    "sync_runs": sync_tables.sync_runs,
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
# One hash, used wherever a test needs the *same* token twice: two links, one secret.
TOKEN_HASH = "the-one-and-only-token-hash"
# `TRUNCATE` and not `DELETE`: it fires no row trigger, so clearing the tables does not run the
# `IDN-R07` check, which would refuse an empty household. The names come from the one list above.
TRUNCATE_ALL = sa.text(f"TRUNCATE TABLE {', '.join(sorted(TABLES))}")


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema.

    One database serves the whole file (`PLAN.md` section 4), and a household is a singleton, so a
    row left behind by one test would change what the next one proves. `TRUNCATE` fires no row
    trigger, so the `IDN-R07` check is untouched by clearing the tables.
    """
    asyncio.run(_truncate(database))


async def _truncate(database: TestDatabase) -> None:
    async with database.connect() as connection, connection.begin():
        await connection.execute(TRUNCATE_ALL)


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends."""
    async with database.connect() as connection, connection.begin():
        yield connection


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


async def add_household(connection: AsyncConnection, **overrides: Any) -> str:
    """The household of `IDN-S02`, or one with the fields a test changes."""
    values: dict[str, Any] = {
        "id": new_id(),
        "name": "The Smiths",
        "currency": "USD",
        "time_zone": "America/New_York",
        "created_at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.households).values(**values))
    return str(values["id"])


async def add_member(connection: AsyncConnection, household_id: str, **overrides: Any) -> str:
    """The Founder `sam` of `IDN-S02`, or a member with the fields a test changes.

    `login_key` is never passed: the column is generated from the name, which is what makes the
    case-insensitive uniqueness of `IDN-R14` impossible to get around.
    """
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "login_name": "sam",
        "display_name": "Sam",
        "password_hash": PASSWORD_HASH,
        "role": "OWNER",
        "status": "ACTIVE",
        "time_zone": None,
        "created_at": NOW,
        "deactivated_at": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.members).values(**values))
    return str(values["id"])


async def add_session(
    connection: AsyncConnection, household_id: str, member_id: str, **overrides: Any
) -> str:
    """A session for `member_id`, as signing in makes one (`IDN-R38`, `IDN-R40`).

    A new session is good for the total lifetime at the outside, so it is `last_seen_at` that ends
    it early once it is idle: that half of `IDN-R40` is read from the row, not stored in it.
    """
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "member_id": member_id,
        "token_hash": new_id(),
        "csrf_hash": new_id(),
        "created_at": NOW,
        "last_seen_at": NOW,
        "expires_at": NOW + 30 * DAY,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.sessions).values(**values))
    return str(values["id"])


async def add_invitation(connection: AsyncConnection, household_id: str, **overrides: Any) -> str:
    """A pending `MEMBER` invitation created by `created_by_member_id`."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "token_hash": new_id(),
        "role": "MEMBER",
        "created_by_member_id": overrides.pop("created_by_member_id", None),
        "created_at": NOW,
        "expires_at": NOW + 7 * DAY,
        "state": "PENDING",
        "accepted_at": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.invites).values(**values))
    return str(values["id"])


async def add_reset(
    connection: AsyncConnection, household_id: str, member_id: str, **overrides: Any
) -> str:
    """A reset link for `member_id`, expiring as `IDN-R28` says."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "member_id": member_id,
        "created_by_member_id": overrides.pop("created_by_member_id", None),
        "token_hash": new_id(),
        "created_at": NOW,
        "expires_at": NOW + HOUR,
        "used_at": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.resets).values(**values))
    return str(values["id"])


async def add_reset_request(
    connection: AsyncConnection, household_id: str, member_id: str, **overrides: Any
) -> str:
    """A pending reset request for `member_id`, as an ask that named them makes one (`IDN-R31`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "member_id": member_id,
        "requested_at": NOW,
        "fulfilled_at": None,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.reset_requests).values(**values))
    return str(values["id"])


async def add_audit_event(connection: AsyncConnection, household_id: str, **overrides: Any) -> None:
    """One line of the audit trail (`IDN-R51`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "acting_member_id": None,
        "kind": "setup",
        "at": NOW,
        "details": {},
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.audit_events).values(**values))


async def household_with_an_owner(database: TestDatabase) -> tuple[str, str]:
    """`IDN-S02` as the database holds it: one household and one active Owner."""
    async with committed(database) as connection:
        household_id = await add_household(connection)
        founder_id = await add_member(connection, household_id)
    return household_id, founder_id


async def add_attempt(connection: AsyncConnection, **overrides: Any) -> None:
    """One failed sign-in (`IDN-R35`), as the lockout counters are written."""
    values: dict[str, Any] = {
        "id": new_id(),
        "login_key": "sam",
        "client_address": "203.0.113.7",
        "at": NOW,
    }
    values.update(overrides)
    await connection.execute(sa.insert(tables.sign_in_attempts).values(**values))


async def columns_of(database: TestDatabase, table: str) -> set[str]:
    """The column names a table really has, read from PostgreSQL rather than from our metadata."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.text(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_name = :table AND table_schema = current_schema()"
            ),
            {"table": table},
        )
        return {str(row[0]) for row in found}


async def indexes_of(database: TestDatabase, table: str) -> dict[str, str]:
    """The indexes a table really has, as name to definition, straight from `pg_indexes`."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.text(
                "SELECT indexname, indexdef FROM pg_indexes"
                " WHERE tablename = :table AND schemaname = current_schema()"
            ),
            {"table": table},
        )
        return {str(row[0]): str(row[1]) for row in found}


async def count_of(database: TestDatabase, table: str) -> int:
    """How many rows a table holds, counted by the database."""
    counted = TABLES[table]
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(counted))
        return int(found.scalar_one())


@pytest.mark.anyio
async def test_IDN_R01_at_most_one_household_can_be_stored(database: TestDatabase) -> None:
    """`IDN-R01`, `IDN-R04`: a second household is refused, and one household is left behind."""
    async with committed(database) as connection:
        await add_household(connection, name="The Smiths")
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_household(connection, name="The Joneses")
    assert await count_of(database, "households") == 1


@pytest.mark.anyio
async def test_IDN_R04_two_setups_at_the_same_time_leave_exactly_one_household(
    database: TestDatabase,
) -> None:
    """`IDN-R04`: two setups race, and the database settles it rather than the application.

    The second insert waits on the same unique index the first holds, and is refused the moment
    the first commits. Which of the two wins is not the point: exactly one row exists afterwards.
    """

    async def second_setup() -> str:
        """The losing setup, and what it was told."""
        async with database.connect() as connection:
            try:
                async with connection.begin():
                    await add_household(connection, name="The Joneses")
            except IntegrityError as refusal:
                return type(refusal).__name__
        return "nothing refused it"

    async with committed(database) as connection:
        await add_household(connection, name="The Smiths")
        running = asyncio.create_task(second_setup())
        # Let the second setup reach the index while the first still holds it.
        await asyncio.sleep(0.2)
    async with asyncio.timeout(10):
        outcome = await running
    assert outcome == "IntegrityError", f"the second setup was not refused: {outcome}"
    assert await count_of(database, "households") == 1


@pytest.mark.anyio
async def test_IDN_R02_a_household_needs_a_name_and_a_display_time_zone(
    database: TestDatabase,
) -> None:
    """`IDN-R02`: the name and the zone setup requires cannot be left out or left blank."""
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_household(connection, name="   ")
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_household(connection, time_zone=None)
    assert await count_of(database, "households") == 0


@pytest.mark.anyio
async def test_IDN_R03_the_household_currency_is_usd_and_is_not_a_choice(
    database: TestDatabase,
) -> None:
    """`IDN-R03`: no currency other than USD can be stored, so none can be chosen."""
    async with committed(database) as connection:
        await add_household(connection, currency="USD")
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_household(connection, currency="EUR")


async def the_hours_of(database: TestDatabase) -> tuple[int, int]:
    """The household's two hours, as the row holds them (`OPS-R32`)."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(tables.households.c.sync_hour, tables.households.c.backup_hour)
        )
        row = found.one()
        return (int(row[0]), int(row[1]))


@pytest.mark.anyio
async def test_OPS_R32_a_household_holds_two_hours_and_neither_is_outside_a_day(
    database: TestDatabase,
) -> None:
    """`OPS-R32`, `OPS-R16`: the sync hour and the backup hour, each an hour of a day.

    Both are timed in the household's own zone, so both are kept to 0 to 23: a stored 24 would be an
    hour a job could only guess at. `sync_hour` arrived with slice 3.8's revision and `backup_hour`
    with slice 9.4's, and this is the first test that holds either — so it holds both, and the
    defaults each is given when a household is written without one.
    """
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_household(connection, backup_hour=24)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_household(connection, sync_hour=-1)
    assert await count_of(database, "households") == 0, "a household that was refused got stored"

    async with committed(database) as connection:
        await add_household(connection, sync_hour=23, backup_hour=0)
    assert await the_hours_of(database) == (23, 0)

    async with committed(database) as connection:
        await connection.execute(sa.delete(tables.households))
        await add_household(connection)
    assert await the_hours_of(database) == (6, 3), "a household's own default hours are not these"


@pytest.mark.anyio
async def test_IDN_R06_a_member_holds_every_fact_the_rule_names(database: TestDatabase) -> None:
    """`IDN-R06`: id, login name, display name, hash, role, status, household and creation time.

    The status is not passed at all here, so the default the schema sets is what the read finds.
    """
    async with committed(database) as connection:
        household_id = await add_household(connection)
        member_id = new_id()
        await connection.execute(
            sa.insert(tables.members).values(
                id=member_id,
                household_id=household_id,
                login_name="sam",
                display_name="Sam",
                password_hash=PASSWORD_HASH,
                role="OWNER",
                created_at=NOW,
            )
        )
    async with database.connect() as connection:
        found = (
            (
                await connection.execute(
                    sa.select(tables.members).where(tables.members.c.id == member_id)
                )
            )
            .mappings()
            .one()
        )
    assert found["id"] == member_id
    assert found["household_id"] == household_id
    assert found["login_name"] == "sam"
    assert found["display_name"] == "Sam"
    assert found["password_hash"] == PASSWORD_HASH
    assert found["role"] == "OWNER"
    assert found["status"] == "ACTIVE"
    assert found["created_at"] == NOW


@pytest.mark.anyio
async def test_IDN_R06_a_member_must_belong_to_a_household_that_exists(
    database: TestDatabase,
) -> None:
    """`IDN-R06`: a member without a household is not a member the database will hold."""
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_member(connection, new_id())
    assert await count_of(database, "members") == 0


@pytest.mark.anyio
async def test_IDN_R06_the_role_and_status_columns_hold_only_what_the_rule_names(
    database: TestDatabase,
) -> None:
    """`IDN-R06`: three roles and two states, and no other word in either column."""
    household_id, _founder = await household_with_an_owner(database)
    for role in ("MEMBER", "VIEWER"):
        async with committed(database) as connection:
            await add_member(connection, household_id, login_name=role.lower(), role=role)
    for role in ("ADMIN", "owner", ""):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_member(connection, household_id, login_name="pat", role=role)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_member(connection, household_id, login_name="pat", status="GONE")


@pytest.mark.anyio
async def test_IDN_R44_a_deactivated_member_carries_the_time_it_happened(
    database: TestDatabase,
) -> None:
    """`IDN-R44`, `IDN-R46`: the state and its time agree, so a half-made change is not a state."""
    household_id, _founder = await household_with_an_owner(database)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_member(
                connection, household_id, login_name="alex", role="MEMBER", status="DEACTIVATED"
            )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_member(
                connection, household_id, login_name="alex", role="MEMBER", deactivated_at=NOW
            )
    async with committed(database) as connection:
        await add_member(
            connection,
            household_id,
            login_name="alex",
            role="MEMBER",
            status="DEACTIVATED",
            deactivated_at=NOW,
        )
        await connection.execute(
            sa.update(tables.members)
            .where(tables.members.c.login_name == "alex")
            .values(status="ACTIVE", deactivated_at=None)
        )
    async with database.connect() as connection:
        found = (
            await connection.execute(
                sa.select(tables.members.c.status, tables.members.c.deactivated_at).where(
                    tables.members.c.login_name == "alex"
                )
            )
        ).one()
    assert found[0] == "ACTIVE"
    assert found[1] is None


@pytest.mark.anyio
async def test_IDN_R07_the_last_active_owner_cannot_be_demoted(database: TestDatabase) -> None:
    """`IDN-R07`: a commit that would leave the household without an Owner is refused."""
    _household_id, founder_id = await household_with_an_owner(database)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.update(tables.members)
                .where(tables.members.c.id == founder_id)
                .values(role="MEMBER")
            )
    async with database.connect() as connection:
        held = (
            await connection.execute(
                sa.select(tables.members.c.role, tables.members.c.status).where(
                    tables.members.c.id == founder_id
                )
            )
        ).one()
    assert held[0] == "OWNER"
    assert held[1] == "ACTIVE"


@pytest.mark.anyio
async def test_IDN_R07_the_last_active_owner_cannot_be_deactivated(database: TestDatabase) -> None:
    """`IDN-R07`, `IDN-R45`: deactivation is not a way around the rule that demotion keeps."""
    _household_id, founder_id = await household_with_an_owner(database)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.update(tables.members)
                .where(tables.members.c.id == founder_id)
                .values(status="DEACTIVATED", deactivated_at=NOW)
            )
    assert await count_of(database, "members") == 1


@pytest.mark.anyio
async def test_IDN_R07_a_household_cannot_be_emptied(database: TestDatabase) -> None:
    """`IDN-R07`: the members of a household cannot be removed, so it never holds nobody."""
    household_id, _founder = await household_with_an_owner(database)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.delete(tables.members).where(tables.members.c.household_id == household_id)
            )
    assert await count_of(database, "members") == 1


@pytest.mark.anyio
async def test_IDN_R07_ownership_moves_inside_one_transaction(database: TestDatabase) -> None:
    """`IDN-R07`, `IDN-R09`: the check is deferred, so handing ownership over is one commit.

    This is why the trigger is `DEFERRABLE INITIALLY DEFERRED`: a check that fired per row would
    refuse the demotion before the promotion had happened, and a role could never be handed over.
    """
    household_id, founder_id = await household_with_an_owner(database)
    async with committed(database) as connection:
        alex_id = await add_member(connection, household_id, login_name="alex", role="MEMBER")
    async with committed(database) as connection:
        await connection.execute(
            sa.update(tables.members).where(tables.members.c.id == alex_id).values(role="OWNER")
        )
        await connection.execute(
            sa.update(tables.members).where(tables.members.c.id == founder_id).values(role="MEMBER")
        )
    async with database.connect() as connection:
        held = (
            await connection.execute(
                sa.select(tables.members.c.login_name, tables.members.c.role)
                .where(tables.members.c.household_id == household_id)
                .order_by(tables.members.c.login_name)
            )
        ).all()
    assert [tuple(row) for row in held] == [("alex", "OWNER"), ("sam", "MEMBER")]


@pytest.mark.anyio
async def test_IDN_R14_a_login_name_is_unique_without_regard_to_case(
    database: TestDatabase,
) -> None:
    """`IDN-R14`: `Sam` and `sam` are one name, and the second one cannot be stored."""
    household_id, _founder = await household_with_an_owner(database)
    for look_alike in ("Sam", "SAM", "sAm"):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_member(connection, household_id, login_name=look_alike, role="MEMBER")
    assert await count_of(database, "members") == 1


@pytest.mark.anyio
async def test_IDN_R14_the_key_a_login_name_is_compared_in_comes_from_the_name(
    database: TestDatabase,
) -> None:
    """`IDN-R14`: the comparison key is generated, so a row cannot disagree with its own name."""
    household_id, _founder = await household_with_an_owner(database)
    async with database.connect() as connection:
        held = (
            await connection.execute(
                sa.select(tables.members.c.login_name, tables.members.c.login_key)
            )
        ).one()
    assert tuple(held) == ("sam", "sam")
    with pytest.raises(sa.exc.DBAPIError):
        async with committed(database) as connection:
            await connection.execute(
                sa.insert(tables.members).values(
                    id=new_id(),
                    household_id=household_id,
                    login_name="pat",
                    login_key="someone-else",
                    display_name="Pat",
                    password_hash=PASSWORD_HASH,
                    role="MEMBER",
                    created_at=NOW,
                )
            )


@pytest.mark.anyio
async def test_IDN_R14_the_unique_index_covers_the_household_and_the_key(
    database: TestDatabase,
) -> None:
    """`IDN-R14`: uniqueness is scoped to the household, which is what the index says.

    A second household cannot be stored (`IDN-R01`), so the household half of the index cannot be
    exercised by two rows; the definition is where it is held instead.
    """
    unique = {
        name: definition
        for name, definition in (await indexes_of(database, "members")).items()
        if definition.startswith("CREATE UNIQUE INDEX") and "login_key" in definition
    }
    assert len(unique) == 1, f"expected exactly one unique login-name index, got {unique}"
    definition = next(iter(unique.values()))
    assert "household_id" in definition, definition
    assert "login_key" in definition, definition


REFUSED_LOGIN_NAMES = ("ab", "a" * 65, "sam smith", "sám", "sam!", "sam\n", "sam;drop")

ACCEPTED_LOGIN_NAMES = ("pat", "a.b-c_9", "Ab3")


@pytest.mark.parametrize("value", REFUSED_LOGIN_NAMES)
@pytest.mark.anyio
async def test_IDN_R14_a_login_name_carries_only_the_shape_the_rule_names(
    database: TestDatabase, value: str
) -> None:
    """`IDN-R14`: 3 to 64 characters, letters, digits, dot, dash or underscore, and nothing else."""
    household_id, _founder = await household_with_an_owner(database)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_member(connection, household_id, login_name=value, role="MEMBER")


@pytest.mark.parametrize("value", ACCEPTED_LOGIN_NAMES)
@pytest.mark.anyio
async def test_IDN_R14_a_login_name_of_the_named_shape_is_stored(
    database: TestDatabase, value: str
) -> None:
    """`IDN-R14`: a name inside the rule is stored as it was typed."""
    household_id, _founder = await household_with_an_owner(database)
    async with committed(database) as connection:
        await add_member(connection, household_id, login_name=value, role="MEMBER")
    async with database.connect() as connection:
        stored = (
            await connection.execute(
                sa.select(tables.members.c.login_name).where(tables.members.c.login_name == value)
            )
        ).scalar_one()
    assert stored == value


REFUSED_EMAIL_NAMES = ("sam@example.com", "SAM@EXAMPLE.COM", "sam@localhost", "a@b.c")


@pytest.mark.parametrize("value", REFUSED_EMAIL_NAMES)
@pytest.mark.anyio
async def test_IDN_R15_an_email_address_is_never_a_login_name(
    database: TestDatabase, value: str
) -> None:
    """`IDN-R15`: a login name is internal and is never an email address."""
    household_id, _founder = await household_with_an_owner(database)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_member(connection, household_id, login_name=value, role="MEMBER")


@pytest.mark.anyio
async def test_IDN_R17_only_an_argon2id_hash_is_stored_as_a_password(
    database: TestDatabase,
) -> None:
    """`IDN-R17`: a password column that cannot hold plaintext cannot leak one."""
    household_id, _founder = await household_with_an_owner(database)
    for not_a_hash in ("hunter2hunter2", "$2b$12$" + "x" * 43, ""):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_member(
                    connection,
                    household_id,
                    login_name="pat",
                    role="MEMBER",
                    password_hash=not_a_hash,
                )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_member(
                connection, household_id, login_name="pat", role="MEMBER", password_hash=None
            )


@pytest.mark.anyio
async def test_IDN_R17_there_is_no_column_that_could_hold_the_password_itself(
    database: TestDatabase,
) -> None:
    """`IDN-R17`: the plaintext has nowhere to go in the members table."""
    columns = await columns_of(database, "members")
    assert "password_hash" in columns
    assert {name for name in columns if "password" in name} == {"password_hash"}


@pytest.mark.anyio
async def test_IDN_R20_an_invitation_holds_the_facts_the_rule_names_and_no_token(
    database: TestDatabase,
) -> None:
    """`IDN-R20`: id, role, creating member, creation time, expiry time and state, and a hash.

    The household is the one column beyond that list: every read is scoped by it (`IDN-R49`).
    There is no column a plaintext token could be written to, which is what `IDN-R20` asks for.
    """
    columns = await columns_of(database, "invites")
    assert columns == {
        "id",
        "household_id",
        "token_hash",
        "role",
        "created_by_member_id",
        "created_at",
        "expires_at",
        "state",
        "accepted_at",
    }
    household_id, founder_id = await household_with_an_owner(database)
    async with committed(database) as connection:
        invitation_id = await add_invitation(
            connection, household_id, created_by_member_id=founder_id
        )
    async with database.connect() as connection:
        held = (
            (
                await connection.execute(
                    sa.select(tables.invites).where(tables.invites.c.id == invitation_id)
                )
            )
            .mappings()
            .one()
        )
    assert held["role"] == "MEMBER"
    assert held["state"] == "PENDING"
    assert held["created_by_member_id"] == founder_id
    assert held["created_at"] == NOW
    assert held["expires_at"] == NOW + 7 * DAY


@pytest.mark.anyio
async def test_IDN_R20_an_invitation_token_hash_is_unique_and_always_present(
    database: TestDatabase,
) -> None:
    """`IDN-R20`: one link, one hash, and every invitation carries one."""
    household_id, founder_id = await household_with_an_owner(database)
    async with committed(database) as connection:
        await add_invitation(
            connection, household_id, created_by_member_id=founder_id, token_hash=TOKEN_HASH
        )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_invitation(
                connection, household_id, created_by_member_id=founder_id, token_hash=TOKEN_HASH
            )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_invitation(
                connection, household_id, created_by_member_id=founder_id, token_hash=None
            )


@pytest.mark.anyio
async def test_IDN_R21_an_invitation_expires_seven_days_after_it_is_created(
    database: TestDatabase,
) -> None:
    """`IDN-R21`: the expiry is the one the rule fixes, and no other can be stored."""
    household_id, founder_id = await household_with_an_owner(database)
    for wrong_expiry in (NOW + 6 * DAY, NOW + 8 * DAY, NOW + HOUR):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_invitation(
                    connection,
                    household_id,
                    created_by_member_id=founder_id,
                    expires_at=wrong_expiry,
                )
    async with committed(database) as connection:
        await add_invitation(connection, household_id, created_by_member_id=founder_id)
    assert await count_of(database, "invites") == 1


@pytest.mark.anyio
async def test_IDN_R26_an_invitation_cannot_carry_the_owner_role(database: TestDatabase) -> None:
    """`IDN-R26`: ownership is granted by a role change, never by an invitation."""
    household_id, founder_id = await household_with_an_owner(database)
    for role in ("MEMBER", "VIEWER"):
        async with committed(database) as connection:
            await add_invitation(
                connection, household_id, created_by_member_id=founder_id, role=role
            )
    for role in ("OWNER", "ADMIN", "owner"):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_invitation(
                    connection, household_id, created_by_member_id=founder_id, role=role
                )


@pytest.mark.anyio
async def test_IDN_R20_an_invitation_state_is_one_of_the_four_the_rule_names(
    database: TestDatabase,
) -> None:
    """`IDN-R20`, `IDN-R23`: the four states, and the acceptance time only one of them carries."""
    household_id, founder_id = await household_with_an_owner(database)
    for state in ("REVOKED", "EXPIRED"):
        async with committed(database) as connection:
            await add_invitation(
                connection, household_id, created_by_member_id=founder_id, state=state
            )
    for state, accepted_at in (("ACCEPTED", None), ("PENDING", NOW), ("REVOKED", NOW)):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_invitation(
                    connection,
                    household_id,
                    created_by_member_id=founder_id,
                    state=state,
                    accepted_at=accepted_at,
                )
    async with committed(database) as connection:
        await add_invitation(
            connection,
            household_id,
            created_by_member_id=founder_id,
            state="ACCEPTED",
            accepted_at=NOW,
        )
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_invitation(
                connection, household_id, created_by_member_id=founder_id, state="USED"
            )


@pytest.mark.anyio
async def test_IDN_R27_only_a_hash_of_a_reset_token_is_stored(database: TestDatabase) -> None:
    """`IDN-R27`: the reset row holds a hash, and has no column a token could be written to."""
    household_id, founder_id = await household_with_an_owner(database)
    columns = await columns_of(database, "resets")
    assert columns == {
        "id",
        "household_id",
        "member_id",
        "created_by_member_id",
        "token_hash",
        "created_at",
        "expires_at",
        "used_at",
    }
    async with committed(database) as connection:
        reset_id = await add_reset(
            connection, household_id, founder_id, created_by_member_id=founder_id
        )
    async with database.connect() as connection:
        held = (
            (
                await connection.execute(
                    sa.select(tables.resets).where(tables.resets.c.id == reset_id)
                )
            )
            .mappings()
            .one()
        )
    assert held["token_hash"]
    assert held["used_at"] is None


@pytest.mark.anyio
async def test_IDN_R33_a_reset_needs_no_member_to_have_asked(database: TestDatabase) -> None:
    """`IDN-R33`, `IDN-R32`: the recovery command has no session, so its reset has no creator."""
    household_id, founder_id = await household_with_an_owner(database)
    async with committed(database) as connection:
        await add_reset(connection, household_id, founder_id)
    assert await count_of(database, "resets") == 1


@pytest.mark.anyio
async def test_IDN_R28_a_reset_link_expires_one_hour_after_it_is_created(
    database: TestDatabase,
) -> None:
    """`IDN-R28`: the hour is the rule, and a longer-lived reset cannot be stored."""
    household_id, founder_id = await household_with_an_owner(database)
    for wrong_expiry in (NOW + 2 * HOUR, NOW + DAY, NOW + 59 * timedelta(minutes=1)):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_reset(connection, household_id, founder_id, expires_at=wrong_expiry)
    assert await count_of(database, "resets") == 0


@pytest.mark.anyio
async def test_IDN_R31_an_ask_holds_the_address_and_names_nobody(database: TestDatabase) -> None:
    """`IDN-R31`: the asks are the counter, so a row names an address and no member at all.

    A counter that named the member would let the household read which login names were asked for
    from one address, and that is the one thing the identical answer of `IDN-R31` must not say. It
    names no household either, for the same reason `sign_in_attempts` does not (`IDN-R35`).
    """
    columns = await columns_of(database, "reset_asks")
    assert columns == {"id", "client_address", "requested_at"}

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await connection.execute(
                sa.insert(tables.reset_asks).values(
                    id=new_id(), client_address="   ", requested_at=NOW
                )
            )
    assert await count_of(database, "reset_asks") == 0


@pytest.mark.anyio
async def test_IDN_R31_a_member_holds_one_pending_request_and_it_is_answered_after_it_is_made(
    database: TestDatabase,
) -> None:
    """`IDN-R31`: one pending request per member, answered no earlier than it was asked for."""
    columns = await columns_of(database, "reset_requests")
    assert columns == {"id", "household_id", "member_id", "requested_at", "fulfilled_at"}
    household_id, founder_id = await household_with_an_owner(database)

    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_reset_request(connection, household_id, founder_id, fulfilled_at=NOW - HOUR)

    async with committed(database) as connection:
        pending = await add_reset_request(connection, household_id, founder_id)

    # A second *pending* request for the same member is not a state the schema can hold: the
    # Owner's screen shows one ask per member, and a second row would be the same ask twice.
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_reset_request(connection, household_id, founder_id)

    # An answered request leaves the member free to ask again, which is what "pending" means.
    async with committed(database) as connection:
        await connection.execute(
            sa.update(tables.reset_requests)
            .where(tables.reset_requests.c.id == pending)
            .values(fulfilled_at=NOW)
        )
        await add_reset_request(connection, household_id, founder_id)
    assert await count_of(database, "reset_requests") == 2


@pytest.mark.anyio
async def test_IDN_R38_a_session_holds_the_facts_the_rule_names(database: TestDatabase) -> None:
    """`IDN-R38`, `IDN-R41`, `IDN-R48`: the member, the household, a token hash, a request-token
    hash, the creation time, the last-seen time and the expiry."""
    household_id, founder_id = await household_with_an_owner(database)
    assert await columns_of(database, "sessions") == {
        "id",
        "household_id",
        "member_id",
        "token_hash",
        "csrf_hash",
        "created_at",
        "last_seen_at",
        "expires_at",
    }
    async with committed(database) as connection:
        session_id = await add_session(connection, household_id, founder_id)
    async with database.connect() as connection:
        held = (
            (
                await connection.execute(
                    sa.select(tables.sessions).where(tables.sessions.c.id == session_id)
                )
            )
            .mappings()
            .one()
        )
    assert held["household_id"] == household_id
    assert held["member_id"] == founder_id
    assert held["token_hash"]
    assert held["csrf_hash"]
    assert held["created_at"] == NOW
    assert held["last_seen_at"] == NOW


@pytest.mark.anyio
async def test_IDN_R38_a_session_token_hash_is_unique(database: TestDatabase) -> None:
    """`IDN-R38`: one token, one session, so two sessions cannot share a token."""
    household_id, founder_id = await household_with_an_owner(database)
    async with committed(database) as connection:
        await add_session(connection, household_id, founder_id, token_hash=TOKEN_HASH)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_session(connection, household_id, founder_id, token_hash=TOKEN_HASH)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_session(connection, household_id, founder_id, token_hash=None)


@pytest.mark.anyio
async def test_IDN_R41_a_session_cannot_be_stored_without_its_request_token(
    database: TestDatabase,
) -> None:
    """`IDN-R41`: every request that changes data carries a per-session token, so a session without
    the hash of one to check it against could never let its own browser write anything."""
    household_id, founder_id = await household_with_an_owner(database)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_session(connection, household_id, founder_id, csrf_hash=None)


@pytest.mark.anyio
async def test_IDN_R40_no_session_can_outlive_its_limits(database: TestDatabase) -> None:
    """`IDN-R40`: 30 days in total is a cap the row itself carries, and no other row can be stored.

    The idle half of the rule is deliberately not here: it is read from `last_seen_at` at every
    use (`spendle.identity.domain.sessions.has_ended`, which slice 1.1 holds), so it is not a
    property of a stored row. What is refused here is an expiry beyond the total lifetime, an
    expiry at creation, and a use that predates the session; what is stored is the row signing in
    writes, a session used today and capped ten days later, and a row that is idle but still a
    legal one.
    """
    household_id, founder_id = await household_with_an_owner(database)
    impossible = (
        {"expires_at": NOW + 31 * DAY},
        {"expires_at": NOW},
        {"last_seen_at": NOW - timedelta(seconds=1)},
        {"created_at": NOW - 31 * DAY, "last_seen_at": NOW, "expires_at": NOW + 10 * DAY},
    )
    for values in impossible:
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_session(connection, household_id, founder_id, **values)
    async with committed(database) as connection:
        await add_session(connection, household_id, founder_id)
        await add_session(
            connection,
            household_id,
            founder_id,
            created_at=NOW - 20 * DAY,
            last_seen_at=NOW,
            expires_at=NOW + 10 * DAY,
        )
        await add_session(
            connection,
            household_id,
            founder_id,
            created_at=NOW - 30 * DAY,
            last_seen_at=NOW - 20 * DAY,
            expires_at=NOW,
        )
    assert await count_of(database, "sessions") == 3


@pytest.mark.anyio
async def test_IDN_R35_a_failed_attempt_is_stored_with_its_name_its_address_and_its_time(
    database: TestDatabase,
) -> None:
    """`IDN-R35`: the three facts a failure is counted by, and none of them may be blank.

    There is no member behind an attempt on purpose: what is kept is the login name that was
    *typed*, which is a name nobody holds in the case `S32` turns on, so the table names no member
    and holds no foreign key.
    """
    assert await columns_of(database, "sign_in_attempts") == {
        "id",
        "login_key",
        "client_address",
        "at",
    }
    for blank in ({"login_key": ""}, {"client_address": ""}, {"at": None}):
        with pytest.raises(IntegrityError):
            async with committed(database) as connection:
                await add_attempt(connection, **blank)
    async with committed(database) as connection:
        await add_attempt(connection)
        await add_attempt(connection, login_key="nobody", client_address="198.51.100.9")
    assert await count_of(database, "sign_in_attempts") == 2


@pytest.mark.anyio
async def test_IDN_R51_an_audit_record_needs_its_kind_and_its_time(database: TestDatabase) -> None:
    """`IDN-R51`, `IDN-R33`: each act is recorded with its kind and its time, and an act with no
    member behind it — the recovery command — has no acting member to name."""
    household_id, founder_id = await household_with_an_owner(database)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_audit_event(connection, household_id, kind=None)
    with pytest.raises(IntegrityError):
        async with committed(database) as connection:
            await add_audit_event(connection, household_id, at=None)
    async with committed(database) as connection:
        await add_audit_event(connection, household_id, acting_member_id=founder_id, kind="sign-in")
    assert await count_of(database, "audit_events") == 1
