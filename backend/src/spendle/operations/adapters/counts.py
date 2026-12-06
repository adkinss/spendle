"""How much data a database holds: the two counts `OPS-R24` names and `OPS-R25` reports.

`members` belongs to the identity area and `transactions` to the accounts one, and this reader is
the operations area's own. That is the same reach `adapters/migrating.py` already makes: the
migration step's grants name `audit_events`, `migration_records` and `job_runs` — tables of other
areas — because an operational act is about the database as a whole rather than about one area's
rules. What the restore needs is exactly that kind of fact: how much is in there, not whose it is.

**A table that is not there holds nothing.** A database the migrations have never touched has no
`members` and no `transactions`, and that is an answer rather than a failure: `OPS-R24` refuses a
restore over *data*, so a database with no schema at all is one a restore may write into. Existence
is asked with `to_regclass` first, so nothing is decided by catching an error and reading its code.

The engine is poolless, as every other one-shot reader here is: a restore asks twice and keeps
nothing open between the two — once before the load to refuse a database that holds data and once
after the migration step to report what was restored.
"""

from __future__ import annotations

from sqlalchemy import TextClause, text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine
from sqlalchemy.pool import NullPool

from spendle.operations.domain.restoring import WhatADatabaseHolds

#: `OPS-R24`: the two tables the counts are of, named once each so no query is built from a string.
MEMBERS = "public.members"
TRANSACTIONS = "public.transactions"
#: The patience a database that is not answering is given, which is the readiness probes' own.
CONNECT_TIMEOUT_SECONDS = 5.0
_DOES_IT_EXIST = text("SELECT to_regclass(:name) IS NOT NULL")
_HOW_MANY_MEMBERS = text("SELECT count(*) FROM members")
_HOW_MANY_TRANSACTIONS = text("SELECT count(*) FROM transactions")


class TheCountsInTheDatabase:
    """`OPS-R24`, `OPS-R25`: the two counts, read as the role that owns the database."""

    def __init__(self, url: str, *, timeout: float = CONNECT_TIMEOUT_SECONDS) -> None:
        """The owner's address, because an operational count is the owner's read (`OPS-R06`)."""
        self._url = url
        self._timeout = timeout

    async def counted(self) -> WhatADatabaseHolds:
        """The members and the transactions this database holds, counted by the database itself."""
        engine = create_async_engine(
            self._url, poolclass=NullPool, connect_args={"timeout": self._timeout}
        )
        try:
            async with engine.connect() as connection:
                return WhatADatabaseHolds(
                    members=await self._how_many(
                        connection, where=MEMBERS, counted_by=_HOW_MANY_MEMBERS
                    ),
                    transactions=await self._how_many(
                        connection, where=TRANSACTIONS, counted_by=_HOW_MANY_TRANSACTIONS
                    ),
                )
        finally:
            await engine.dispose()

    async def _how_many(
        self, connection: AsyncConnection, *, where: str, counted_by: TextClause
    ) -> int:
        """How many rows the table `where` holds, or none at all where that table is not there."""
        held = await connection.execute(_DOES_IT_EXIST, {"name": where})
        if not held.scalar_one():
            return 0
        counted = await connection.execute(counted_by)
        return int(counted.scalar_one())
