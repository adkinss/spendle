"""The record each call leaves, read as the household's own day (`LLM-R10`, `LLM-R24`).

One read for now: how many calls a household made between two instants, which is what `LLM-R10`'s
daily limit is enforced by. The window is the caller's — midnight where the household is and the
next one (`SPD-R06`) — so nothing here decides a day boundary, exactly as nothing in the sync area's
window does (`SYN-R23`).

The write arrives with the narration that leaves a record, in slice 10.4: the table is here from
slice 10.2 because the limit counts it, and the row's own shape is held by
`tests/integration/narration/test_schema.py` until then.
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.narration.adapters import tables


class SqlNarrationCalls:
    """The calls table, read as the count one day's limit is measured against."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def count_between(self, household_id: str, *, since: datetime, until: datetime) -> int:
        """`LLM-R10`: how many calls this household made in `[since, until)`.

        Every row counts, whatever its outcome: `LLM-R10`'s limit is about how many times the
        household asks, and a call that failed or was discarded asked the provider just as a
        successful one did — which is also why a *reused* answer leaves no row at all (`LLM-R18`,
        `LLM-R25`).
        """
        found = await self._connection.execute(
            sa.select(sa.func.count())
            .select_from(tables.narration_calls)
            .where(
                tables.narration_calls.c.household_id == household_id,
                tables.narration_calls.c.at >= since,
                tables.narration_calls.c.at < until,
            )
        )
        return int(found.scalar_one())
