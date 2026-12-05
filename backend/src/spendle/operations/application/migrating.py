"""The migration step: make the application's role, migrate, then grant (`OPS-R06`, `OPS-S01`).

The order is the whole of this file's content, and each step is where it is for a reason:

1. **The role first, and only if the application is not the owner.** A database with no role for
   `DATABASE_URL` cannot be connected to at all, so a clean checkout that reached step 2 without it
   would come up with an API that refuses every request (`OPS-S01`).
2. **The migrations, as the owner.** The step runs before the application starts (`OPS-R06`), and
   the application refuses to run against a revision that is not the one it expects — 9.2's half.
3. **The grants last, because the tables have to exist.** `GRANT ... ON ALL TABLES` is a statement
   about what is there at the moment it runs; run before the migrations it would grant nothing, and
   the application would find a schema it cannot read. The default privileges cover the tables a
   later revision adds. `audit_events` is then taken back off the list (`IDN-R52`).

Nothing here knows how any of that is done: the database is a port, and what it answers with is
three method calls.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.operations.application.ports import MigratingDatabase
from spendle.operations.domain.roles import ApplicationRole, Connection, the_role_to_make


@dataclass(frozen=True)
class MigrationReport:
    """What the step did, which is what the operator reads afterwards.

    `role` is the role it made or brought up to date, and `None` when the application runs as the
    owner and there was nothing to make — a fact worth printing rather than leaving an operator to
    guess from silence.
    """

    role: ApplicationRole | None
    database: str


class RunTheMigrationStep:
    """`OPS-R06`: one migration step, over whichever database the port points at."""

    def __init__(
        self, *, database: MigratingDatabase, owner: Connection, application: Connection
    ) -> None:
        self._database = database
        self._owner = owner
        self._application = application

    async def __call__(self) -> MigrationReport:
        """Make the role if there is one to make, migrate to head, then grant."""
        role = the_role_to_make(self._owner, self._application)
        if role is not None:
            await self._database.make_or_update_role(role)
        await self._database.upgrade_to_head()
        if role is not None:
            await self._database.grant_to(role)
        return MigrationReport(role=role, database=self._owner.database)
