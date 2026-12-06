"""The record each call leaves: counted as the household's own day, and written as one (`LLM-R24`).

Two statements over one table. The count is what `LLM-R10`'s daily limit is enforced by, over a
window the caller names — midnight where the household is and the next one (`SPD-R06`) — so nothing
here decides a day boundary, exactly as nothing in the sync area's window does (`SYN-R23`). The
write is one row per call (`LLM-R24`): its time, the member, the model, the token counts, the
outcome, the reason where there is one and a fingerprint of the payload.

**The payload and the narration have no column at all.** `LLM-R24` says the record holds neither,
and a row that cannot hold them is what makes that true by construction rather than by a writer
remembering — the answer itself is stored where `LLM-R18`'s reuse can read it, and this row only
says that a call happened.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.narration.adapters import tables
from spendle.narration.domain.calls import CallOutcome, NarrationCall, NarrationCallRow


class SqlNarrationCalls:
    """The calls table, read as the count one day's limit is measured against and written once."""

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

    async def record(
        self, call: NarrationCall, *, id: str, household_id: str, member_id: str
    ) -> None:
        """`LLM-R24`: one row for one call, and nothing of what the call carried."""
        await self._connection.execute(
            sa.insert(tables.narration_calls).values(
                id=id,
                household_id=household_id,
                member_id=member_id,
                at=call.at,
                model=call.model,
                prompt_tokens=call.prompt_tokens,
                completion_tokens=call.completion_tokens,
                outcome=call.outcome.value,
                reason=call.reason,
                payload_fingerprint=call.payload_fingerprint,
            )
        )

    async def recent_in(
        self, household_id: str, *, since: datetime, limit: int
    ) -> Sequence[NarrationCallRow]:
        """`LLM-S19`, `LLM-R24`: the newest rows at or after `since`, up to `limit` of them.

        One statement over the same table, and it reads the six facts and the member who asked —
        which is every column the row has, because the two it may not hold (`LLM-R24`: the payload
        and the narration) have no column at all.
        """
        found = await self._connection.execute(
            sa.select(tables.narration_calls)
            .where(
                tables.narration_calls.c.household_id == household_id,
                tables.narration_calls.c.at >= since,
            )
            .order_by(tables.narration_calls.c.at.desc(), tables.narration_calls.c.id.desc())
            .limit(limit)
        )
        return [_row(row) for row in found.mappings()]


def _row(row: RowMapping) -> NarrationCallRow:
    """One recorded call as the domain reads it (`LLM-R24`)."""
    return NarrationCallRow(
        call=NarrationCall(
            at=row["at"],
            model=str(row["model"]),
            outcome=CallOutcome(str(row["outcome"])),
            payload_fingerprint=str(row["payload_fingerprint"]),
            prompt_tokens=None if row["prompt_tokens"] is None else int(row["prompt_tokens"]),
            completion_tokens=(
                None if row["completion_tokens"] is None else int(row["completion_tokens"])
            ),
            reason=None if row["reason"] is None else str(row["reason"]),
        ),
        member_id=str(row["member_id"]),
    )
