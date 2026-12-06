"""The narration area's two tables, and the rules they make impossible to break (slice 10.2).

The database is the real one — these tests are handed a database the migrations built — and every
row is written through the area's own metadata, which is what the adapters use. A migration that
drifts from `spendle.narration.adapters.tables` fails this file.

Two rules belong to the schema rather than to a function in Python:

- **`LLM-R03`**: the settings row is a row of its own — the switch, the base URL, the model, the
  limit and the key's ciphertext — the switch is off in a new install, the limit is at least one,
  and narration cannot be on with no base URL or no model to call, because `LLM-R06` reaches a
  provider *through* both.
- **`LLM-R24`, `LLM-R25`**: a call record's outcome is one of the three words the approved
  `calls.html` draws, a reason is words rather than a blank, and the counts and the fingerprint are
  what `LLM-R24` names. The row holds no narration and no payload — there is no column for either,
  which is what makes `LLM-R24`'s second half true by construction.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables as identity_tables
from spendle.narration.adapters import tables
from tests.support.database import TestDatabase

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: A real Argon2id hash, shaped as `members.password_is_an_argon2id_hash` requires (`IDN-R17`).
A_PASSWORD_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$c2FsdHNhbHRzYWx0c2FsdA$"
    "kZ0m1Sd0aXcwUZz2y7g0uKxw7c5m1o1jRr3gq0mZ1uY"
)
TABLES: dict[str, sa.Table] = {
    "narration_settings": tables.narration_settings,
    "narration_calls": tables.narration_calls,
    "narration_answers": tables.narration_answers,
}
TRUNCATE_ALL = sa.text(f"TRUNCATE TABLE {', '.join(sorted(TABLES))}, households, members CASCADE")


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(_truncate(database))


async def _truncate(database: TestDatabase) -> None:
    """Clear this area's tables and the household they hang off."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(TRUNCATE_ALL)


@asynccontextmanager
async def committed(database: TestDatabase) -> AsyncIterator[AsyncConnection]:
    """A connection whose work is committed when the block ends, so a check can fire."""
    async with database.connect() as connection, connection.begin():
        yield connection


def new_id() -> str:
    """An id, shaped like the ones the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


async def a_household_and_a_member(database: TestDatabase) -> tuple[str, str]:
    """A household and its active Owner, written through the identity area's tables."""
    household_id, member_id = new_id(), new_id()
    async with committed(database) as connection:
        await connection.execute(
            sa.insert(identity_tables.households).values(
                id=household_id,
                name="The Smiths",
                currency="USD",
                time_zone="America/New_York",
                created_at=NOW,
            )
        )
        await connection.execute(
            sa.insert(identity_tables.members).values(
                id=member_id,
                household_id=household_id,
                login_name="sam",
                display_name="Sam",
                password_hash=A_PASSWORD_HASH,
                role="OWNER",
                status="ACTIVE",
                time_zone=None,
                created_at=NOW,
                deactivated_at=None,
            )
        )
    return household_id, member_id


async def add_settings(database: TestDatabase, household_id: str, **overrides: Any) -> None:
    """One settings row, as a change writes one (`LLM-R03`)."""
    values: dict[str, Any] = {"household_id": household_id}
    values.update(overrides)
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.narration_settings).values(**values))


async def add_call(
    database: TestDatabase, household_id: str, member_id: str, **overrides: Any
) -> None:
    """One call record, as a call writes one (`LLM-R24`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "member_id": member_id,
        "at": NOW,
        "model": "example-small",
        "prompt_tokens": 412,
        "completion_tokens": 96,
        "outcome": "SUCCEEDED",
        "reason": None,
        "payload_fingerprint": "9f2c1d84a6be7c0e",
    }
    values.update(overrides)
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.narration_calls).values(**values))


async def add_answer(
    database: TestDatabase, household_id: str, member_id: str, **overrides: Any
) -> None:
    """One stored narration, as the call that was kept writes one (`LLM-R18`, `LLM-R22`)."""
    values: dict[str, Any] = {
        "id": new_id(),
        "household_id": household_id,
        "member_id": member_id,
        "made_at": NOW,
        "model": "example-small",
        "text": "November has cost $80.00 so far, and one bill of $64.50 is due on 19 November.",
        "prompt_tokens": 412,
        "completion_tokens": 96,
        "payload_fingerprint": "9f2c1d84a6be7c0e",
    }
    values.update(overrides)
    async with committed(database) as connection:
        await connection.execute(sa.insert(tables.narration_answers).values(**values))


async def count_of(database: TestDatabase, table: str) -> int:
    """How many rows a table holds, counted by the database."""
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(TABLES[table]))
        return int(found.scalar_one())


async def foreign_keys_of(database: TestDatabase) -> set[tuple[str, str, str, str]]:
    """Every foreign key the narration tables really carry, read from PostgreSQL's own catalogue."""
    statement = sa.text(
        "SELECT c.conrelid::regclass::text AS held_by,"
        "       a.attname AS on_column,"
        "       c.confrelid::regclass::text || '.' || f.attname AS points_at,"
        "       CASE c.confdeltype"
        "         WHEN 'r' THEN 'RESTRICT' WHEN 'c' THEN 'CASCADE' WHEN 'n' THEN 'SET NULL'"
        "         WHEN 'd' THEN 'SET DEFAULT' ELSE 'NO ACTION' END AS on_delete"
        "  FROM pg_constraint c"
        "  JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]"
        "  JOIN pg_attribute f ON f.attrelid = c.confrelid AND f.attnum = c.confkey[1]"
        " WHERE c.contype = 'f' AND c.conrelid::regclass::text IN :tables"
    ).bindparams(sa.bindparam("tables", expanding=True))
    async with database.connect() as connection:
        found = await connection.execute(statement, {"tables": sorted(TABLES)})
        return {(str(row[0]), str(row[1]), str(row[2]), str(row[3])) for row in found}


@pytest.mark.anyio
async def test_LLM_R03_the_settings_row_starts_off_with_the_four_settings_at_their_defaults(
    database: TestDatabase,
) -> None:
    """`LLM-R01`, `LLM-R03`: a row is off, has no address, no model, a limit of 20 and no key.

    The defaults are the schema's rather than a function's, so a row written by any path at all
    starts off: what an Owner has not set is not set, and `D31` keeps the environment's own values
    as the *seed* the read answers with rather than as a second stored copy of them.
    """
    household_id, _member_id = await a_household_and_a_member(database)
    await add_settings(database, household_id)

    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(tables.narration_settings).where(
                tables.narration_settings.c.household_id == household_id
            )
        )
        row = found.mappings().one()

    assert row["enabled"] is False
    assert row["base_url"] == ""
    assert row["model"] == ""
    assert row["daily_limit"] == 20
    assert row["api_key_encrypted"] is None


@pytest.mark.anyio
async def test_LLM_R03_the_limit_is_at_least_one_and_on_needs_something_to_call(
    database: TestDatabase,
) -> None:
    """`LLM-R03`, `LLM-R06`: two states a settings row may not hold.

    A limit of zero is another way of saying off, and the switch already says it (`LLM-R01`); and
    narration that is on with no base URL or no model is a feature that cannot make the call
    `LLM-R06` describes, so the schema refuses the pair rather than leaving a screen to explain it.
    """
    household_id, _member_id = await a_household_and_a_member(database)

    with pytest.raises(IntegrityError):
        await add_settings(database, household_id, daily_limit=0)

    with pytest.raises(IntegrityError):
        await add_settings(database, household_id, enabled=True, base_url="https://x.example/v1")

    with pytest.raises(IntegrityError):
        await add_settings(database, household_id, enabled=True, model="example-small")

    with pytest.raises(IntegrityError):
        await add_settings(database, household_id, api_key_encrypted="   ")

    await add_settings(
        database,
        household_id,
        enabled=True,
        base_url="https://api.example.com/v1",
        model="example-small",
        api_key_encrypted="v1.bm9uY2U=.c2VhbGVk",
        daily_limit=1,
    )

    assert await count_of(database, "narration_settings") == 1


@pytest.mark.anyio
async def test_LLM_R24_a_call_record_holds_its_outcome_its_counts_and_a_fingerprint(
    database: TestDatabase,
) -> None:
    """`LLM-R24`, `LLM-R25`: three outcomes, words for a reason, and no blank where a fact belongs.

    The three words are the approved `calls.html`'s — succeeded, discarded, failed — and a call that
    failed may report no counts at all, because a provider that did not answer reported none
    (`LLM-R24`). The fingerprint is of the payload, and a payload that was never built has none.
    """
    household_id, member_id = await a_household_and_a_member(database)

    for outcome in ("SUCCEEDED", "DISCARDED", "FAILED"):
        await add_call(database, household_id, member_id, outcome=outcome)

    await add_call(
        database,
        household_id,
        member_id,
        outcome="DISCARDED",
        reason="it named an amount that is not in the figures it was given",
    )
    await add_call(
        database,
        household_id,
        member_id,
        outcome="FAILED",
        prompt_tokens=None,
        completion_tokens=None,
        reason="the provider did not answer within 30 seconds",
    )

    assert await count_of(database, "narration_calls") == 5

    for wrong in (
        {"outcome": "REUSED"},
        {"outcome": "SUCCEEDED", "reason": "   "},
        {"outcome": "SUCCEEDED", "prompt_tokens": -1},
        {"outcome": "SUCCEEDED", "completion_tokens": -1},
        {"outcome": "SUCCEEDED", "payload_fingerprint": "   "},
        {"outcome": "SUCCEEDED", "model": "   "},
    ):
        with pytest.raises(IntegrityError):
            await add_call(database, household_id, member_id, **wrong)

    assert await count_of(database, "narration_calls") == 5


@pytest.mark.anyio
async def test_LLM_R18_a_stored_narration_holds_its_words_its_model_and_a_fingerprint(
    database: TestDatabase,
) -> None:
    """`LLM-R18`, `LLM-R22`: what a reuse and a read answer from, and no blank where a fact belongs.

    This is the table `LLM-R24` deliberately does not put a narration in, so the row that holds one
    has to hold all of it: the words, the model that wrote them, the instant they were made at
    (`LLM-R22`) and the fingerprint of the body they came from (`LLM-R15`). A provider that reported
    no usage leaves both counts nothing, which is the same absence the call record makes.
    """
    household_id, member_id = await a_household_and_a_member(database)

    await add_answer(database, household_id, member_id)
    await add_answer(
        database,
        household_id,
        member_id,
        prompt_tokens=None,
        completion_tokens=None,
    )

    assert await count_of(database, "narration_answers") == 2

    for wrong in (
        {"text": "   "},
        {"model": "   "},
        {"payload_fingerprint": "   "},
        {"prompt_tokens": -1},
        {"completion_tokens": -1},
    ):
        with pytest.raises(IntegrityError):
            await add_answer(database, household_id, member_id, **wrong)

    assert await count_of(database, "narration_answers") == 2


@pytest.mark.anyio
async def test_the_narration_tables_point_at_the_household_and_the_member(
    database: TestDatabase,
) -> None:
    """`LLM-R24`, `IDN-R51`: a settings row, a call record and a narration belong to a real member.

    An area's metadata cannot hold a reference to another area's table, so the keys to `households`
    and `members` live in the migration alone. This is what reads them back, so a missing one fails
    here rather than in a request that trusted it.
    """
    assert await foreign_keys_of(database) == set(tables.FOREIGN_KEYS)
