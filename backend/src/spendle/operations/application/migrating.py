"""The migration step: make the application's role, migrate, then grant (`OPS-R06`, `OPS-S01`).

The order is the whole of this file's content, and each step is where it is for a reason:

1. **The role first, and only if the application is not the owner.** A database with no role for
   `DATABASE_URL` cannot be connected to at all, so a clean checkout that reached step 2 without it
   would come up with an API that refuses every request (`OPS-S01`).
2. **The migrations, as the owner.** The step runs before the application starts (`OPS-R06`), and
   the application refuses to run against a revision that is not the one it expects — 9.2's half.
3. **The record of the revision, between the two** (`OPS-R07`). The ledger says which revision the
   database was brought to and when, so an operator can read the history of a schema's arrivals
   without guessing from image tags. It is written before the grants because it belongs to the
   migrations, and its clock is handed in: "now" is a seam everywhere in this application
   (`FCT-R03`), and a test that pins it can say exactly what the record must hold.
4. **The grants last, because the tables have to exist.** `GRANT ... ON ALL TABLES` is a statement
   about what is there at the moment it runs; run before the migrations it would grant nothing, and
   the application would find a schema it cannot read. The default privileges cover the tables a
   later revision adds. Three rights are then taken back: `audit_events` is append-only (`IDN-R52`),
   the ledger is the step's own (`OPS-R07`), and the record of the worker's jobs is the instance's
   history (`OPS-R15`) — none of the three is the application's to rewrite.

Nothing here knows how any of that is done: the database is a port, and what it answers with is
four method calls.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.operations.application.ports import MigratingDatabase
from spendle.operations.domain.roles import ApplicationRole, Connection, the_role_to_make
from spendle.shared.domain.clock import Clock


@dataclass(frozen=True)
class MigrationReport:
    """What the step did, which is what the operator reads afterwards.

    `role` is the role it made or brought up to date, and `None` when the application runs as the
    owner and there was nothing to make — a fact worth printing rather than leaving an operator to
    guess from silence. `revision` is what the database is at now (`OPS-R07`): the one thing an
    operator needs to know about an upgrade that succeeded.
    """

    role: ApplicationRole | None
    database: str
    revision: str


class RunTheMigrationStep:
    """`OPS-R06`: one migration step, over whichever database the port points at."""

    def __init__(
        self,
        *,
        database: MigratingDatabase,
        owner: Connection,
        application: Connection,
        clock: Clock,
    ) -> None:
        self._database = database
        self._owner = owner
        self._application = application
        self._clock = clock

    async def __call__(self) -> MigrationReport:
        """Make the role if there is one, migrate to head, record the revision, then grant."""
        role = the_role_to_make(self._owner, self._application)
        if role is not None:
            await self._database.make_or_update_role(role)
        await self._database.upgrade_to_head()
        # The instant is the clock's, so a test can say what the record must hold (`FCT-R03`), and
        # it is taken after the migrations ran rather than before: this is when the revision became
        # the one being recorded.
        revision = await self._database.record_the_revision(self._clock.now())
        if role is not None:
            await self._database.grant_to(role)
        return MigrationReport(role=role, database=self._owner.database, revision=revision)
