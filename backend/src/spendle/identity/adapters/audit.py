"""The audit trail's rows: append, read, and nothing else (`IDN-R51`, `IDN-R52`, `IDN-R53`).

There is no update and no delete here at all. `IDN-R52` says an audit record cannot be changed or
removed through the application, and the way to keep that true is for the adapter to have no method
that could.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables
from spendle.identity.domain.audit import AuditRecord


class SqlAuditTrail:
    """The trail, as an append-only table."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def record(
        self,
        *,
        id: str,
        household_id: str,
        acting_member_id: str | None,
        kind: str,
        at: datetime,
        details: Mapping[str, object],
    ) -> None:
        """Append one act, with the member behind it and the instant it happened."""
        await self._connection.execute(
            sa.insert(tables.audit_events).values(
                id=id,
                household_id=household_id,
                acting_member_id=acting_member_id,
                kind=kind,
                at=at,
                details=dict(details),
            )
        )

    async def read(
        self,
        household_id: str,
        *,
        kind: str | None = None,
        member_id: str | None = None,
    ) -> list[AuditRecord]:
        """`IDN-R51`, `IDN-R53`: the household's records, newest first, narrowed if asked.

        The order is the instant and then the id, descending. Ids are version 7 and carry the
        instant they were made, so two acts recorded in one millisecond still have one order, and
        the same read twice gives the same answer both times.
        """
        found = await self._connection.execute(
            sa.select(tables.audit_events)
            .where(
                tables.audit_events.c.household_id == household_id,
                *([] if kind is None else [tables.audit_events.c.kind == kind]),
                *(
                    []
                    if member_id is None
                    else [tables.audit_events.c.acting_member_id == member_id]
                ),
            )
            .order_by(tables.audit_events.c.at.desc(), tables.audit_events.c.id.desc())
        )
        return [_record(row) for row in found.mappings()]


def _record(row: RowMapping) -> AuditRecord:
    """One act as the domain holds it, from the row the database keeps."""
    return AuditRecord(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        acting_member_id=(
            None if row["acting_member_id"] is None else str(row["acting_member_id"])
        ),
        kind=str(row["kind"]),
        at=row["at"],
        details=dict(row["details"]),
    )
