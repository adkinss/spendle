"""The narration tables, and the rows a test of slice 10.2 arranges (`PLAN.md` section 4).

The settings a test starts from, and the call records a daily limit is counted over, are written
here rather than made by a route: the route that turns narration on arrives with the preview in
slice 10.3, and the route that records a call arrives with the narration itself in 10.4. Every row
goes through the area's own table metadata, into the real PostgreSQL of `docker-compose.yml`, so
nothing of the application is doubled and a test reads the result back out of the tables rather than
trusting a status code.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import sqlalchemy as sa

from spendle.narration.adapters import tables
from tests.support.database import TestDatabase

#: A fingerprint of a payload, shaped as `LLM-R24` stores one: sixteen hex characters of a digest.
FINGERPRINT = "9f2c1d84a6be7c0e"


async def rows(database: TestDatabase, table: sa.Table) -> list[dict[str, Any]]:
    """Every row of `table` as the database holds it."""
    async with database.connect() as connection:
        result = await connection.execute(sa.select(table))
        return [dict(row) for row in result.mappings()]


async def settings_row(database: TestDatabase) -> dict[str, Any] | None:
    """The household's settings row, or nothing when no change has written one (`D31`)."""
    held = await rows(database, tables.narration_settings)
    assert len(held) <= 1, f"the instance holds {len(held)} narration settings rows, not one"
    return held[0] if held else None


async def call_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every call record, oldest first (`LLM-R24`)."""
    held = await rows(database, tables.narration_calls)
    return sorted(held, key=lambda row: (row["at"], str(row["id"])))


async def add_settings(
    database: TestDatabase,
    *,
    household_id: str,
    enabled: bool = False,
    base_url: str = "",
    model: str = "",
    daily_limit: int = 20,
    api_key_encrypted: str | None = None,
) -> None:
    """One settings row, as a change writes one (`LLM-R03`)."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.narration_settings).values(
                household_id=household_id,
                enabled=enabled,
                base_url=base_url,
                model=model,
                daily_limit=daily_limit,
                api_key_encrypted=api_key_encrypted,
            )
        )


async def answer_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored narration, oldest first (`LLM-R18`, `LLM-R25`)."""
    held = await rows(database, tables.narration_answers)
    return sorted(held, key=lambda row: (row["made_at"], str(row["id"])))


async def add_answer(
    database: TestDatabase,
    *,
    household_id: str,
    member_id: str,
    made_at: datetime,
    payload_fingerprint: str = FINGERPRINT,
    text: str = "a summary a household was already given",
    model: str = "example-small",
    prompt_tokens: int | None = 412,
    completion_tokens: int | None = 96,
) -> str:
    """One stored narration, as a call stores one (`LLM-R18`).

    Written straight to the schema, so a test can arrange an answer that was made before this test's
    clock — which is what tells a reuse of a stored answer from a call of the test's own.
    """
    answer_id = str(uuid.uuid4())
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.narration_answers).values(
                id=answer_id,
                household_id=household_id,
                member_id=member_id,
                made_at=made_at,
                model=model,
                text=text,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                payload_fingerprint=payload_fingerprint,
            )
        )
    return answer_id


async def add_call(
    database: TestDatabase,
    *,
    household_id: str,
    member_id: str,
    at: datetime,
    outcome: str = "SUCCEEDED",
    model: str = "example-small",
    prompt_tokens: int | None = 412,
    completion_tokens: int | None = 96,
    reason: str | None = None,
    payload_fingerprint: str = FINGERPRINT,
) -> str:
    """One call record, as a call writes one (`LLM-R24`, `LLM-R25`)."""
    call_id = str(uuid.uuid4())
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.narration_calls).values(
                id=call_id,
                household_id=household_id,
                member_id=member_id,
                at=at,
                model=model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                outcome=outcome,
                reason=reason,
                payload_fingerprint=payload_fingerprint,
            )
        )
    return call_id
