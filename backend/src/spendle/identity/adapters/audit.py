"""The audit trail's rows: append, and nothing else (`IDN-R51`, `IDN-R52`).

There is no update and no delete here at all. `IDN-R52` says an audit record cannot be changed or
removed through the application, and the way to keep that true is for the adapter to have no method
that could.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables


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
