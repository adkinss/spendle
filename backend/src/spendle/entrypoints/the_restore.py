"""The restore, assembled for the one root that runs it: `spendle restore` (`OPS-R23` to `R25`).

The command reads the migration step's two addresses (`MigrationSettings`) rather than the
application's whole surface, because the acts are the owner's: emptying a schema and replaying a
dump into it are DDL, and the step that follows it is the one `spendle migrate` runs. Nothing here
reads the session secret or the encryption key — a restore signs nobody in and decrypts nothing —
which is almost the same reason the migration container is given two settings and no more.

It sits in a module of its own rather than beside `the_backups`, because that one is shared by the
two roots that take a backup (the worker's job and the operator's command) while this has a single
root and a different settings surface.

**Where a dump is looked for is where the operator put it.** The command is given a path, and the
manifest is found beside it (`OPS-R17`), so `docker-compose.yml` mounts the `backups` volume in
this service read-only: an operator can name `/backups/<name>.dump` because that is where the worker
wrote it, and can equally point at a copy they brought here from another machine.
"""

from __future__ import annotations

from pathlib import Path

from spendle.operations.adapters.backups import TheBackupAtAPath
from spendle.operations.adapters.counts import TheCountsInTheDatabase
from spendle.operations.adapters.environment import MigrationSettings
from spendle.operations.adapters.loading import Psql
from spendle.operations.adapters.migrating import PostgresMigrations, known_revisions
from spendle.operations.application.migrating import RunTheMigrationStep
from spendle.operations.application.restoring import RestoreABackup
from spendle.operations.domain.roles import connection_of
from spendle.shared.domain.clock import Clock


def restore_a_backup(settings: MigrationSettings, *, path: Path, clock: Clock) -> RestoreABackup:
    """`OPS-R23` to `OPS-R25`: the restore the command runs, over the database the settings name.

    The clock is handed in for the reason it is handed to the migration step (`FCT-R03`): the step
    records when a revision was first reached (`OPS-R07`), so a test that pins the clock can say
    what the record must hold.
    """
    owner = connection_of(settings.database_owner_url, setting="DATABASE_OWNER_URL")
    application = connection_of(settings.database_url, setting="DATABASE_URL")
    return RestoreABackup(
        source=str(path),
        backup=TheBackupAtAPath(path),
        database=Psql(settings.database_owner_url),
        counts=TheCountsInTheDatabase(settings.database_owner_url),
        migration=RunTheMigrationStep(
            database=PostgresMigrations(owner_url=settings.database_owner_url),
            owner=owner,
            application=application,
            clock=clock,
        ),
        known_revisions=known_revisions(),
    )
