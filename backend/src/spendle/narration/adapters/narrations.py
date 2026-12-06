"""The answers this household has been given, as the schema holds them (`LLM-R18`, `LLM-R22`).

Two reads and one write, and both reads are the newest row of their kind: the reuse's is the newest
answer for one member, one body and a window (`LLM-R18`), and the read a member makes later is the
newest answer for that member at all (`LLM-R22`). Neither decides a period — the window arrives as
an instant (`since`) — for the reason nothing else in this area decides a day boundary.

A row read back is a `Narration` with `SUCCEEDED` as its outcome, which is a fact of the table
rather than a column: `LLM-R19` discards a bad answer whole and `LLM-R24` keeps no narration in the
call record, so only an answer that was kept is stored at all.
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.narration.adapters import tables
from spendle.narration.domain.calls import CallOutcome
from spendle.narration.domain.narrations import Narration


class SqlNarrations:
    """The answers table, read as a reuse and as a read, and written once."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def the_last_for(
        self,
        *,
        household_id: str,
        member_id: str,
        payload_fingerprint: str,
        since: datetime,
    ) -> Narration | None:
        """`LLM-R18`: the newest answer for this member and body, made at or after `since`."""
        found = await self._connection.execute(
            self._the_newest()
            .where(
                tables.narration_answers.c.household_id == household_id,
                tables.narration_answers.c.member_id == member_id,
                tables.narration_answers.c.payload_fingerprint == payload_fingerprint,
                tables.narration_answers.c.made_at >= since,
            )
            .limit(1)
        )
        row = found.mappings().one_or_none()
        return None if row is None else _narration(row)

    async def the_last(self, *, household_id: str, member_id: str) -> Narration | None:
        """`LLM-R22`: the newest answer this member was given, whatever body it came from."""
        found = await self._connection.execute(
            self._the_newest()
            .where(
                tables.narration_answers.c.household_id == household_id,
                tables.narration_answers.c.member_id == member_id,
            )
            .limit(1)
        )
        row = found.mappings().one_or_none()
        return None if row is None else _narration(row)

    async def store(
        self, narration: Narration, *, id: str, household_id: str, member_id: str
    ) -> None:
        """`LLM-R18`, `LLM-R22`: keep one answer, so it can be reused and read later."""
        await self._connection.execute(
            sa.insert(tables.narration_answers).values(
                id=id,
                household_id=household_id,
                member_id=member_id,
                made_at=narration.made_at,
                model=narration.model,
                text=narration.text,
                prompt_tokens=narration.prompt_tokens,
                completion_tokens=narration.completion_tokens,
                payload_fingerprint=narration.payload_fingerprint,
            )
        )

    def _the_newest(self) -> sa.Select[tuple[object, ...]]:
        """Both reads are of the newest row, and a row made in one instant is told apart by id."""
        return sa.select(tables.narration_answers).order_by(
            tables.narration_answers.c.made_at.desc(), tables.narration_answers.c.id.desc()
        )


def _narration(row: RowMapping) -> Narration:
    """One stored answer as the record the rules read (`LLM-R22`)."""
    return Narration(
        text=str(row["text"]),
        model=str(row["model"]),
        made_at=row["made_at"],
        payload_fingerprint=str(row["payload_fingerprint"]),
        prompt_tokens=None if row["prompt_tokens"] is None else int(row["prompt_tokens"]),
        completion_tokens=(
            None if row["completion_tokens"] is None else int(row["completion_tokens"])
        ),
        outcome=CallOutcome.SUCCEEDED,
    )
