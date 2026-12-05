"""The backup and the retention pass, assembled once for the two roots that run them.

`OPS-R18` runs a backup two ways: on demand by the command an operator types, and daily in the
worker. Both are the same use case over the same four things — the dump, the directory, the revision
and the version — so the assembly is here rather than written twice, for the reason
`spendle.entrypoints.the_insights_engine` is: two roots assembling it separately could disagree
about what a backup is, and a backup taken by hand would then not be the backup the worker takes.

The two roots read different surfaces and it makes no difference to this file: the worker has the
whole of `Settings` already (`OPS-R12`), and the command reads it too, because a backup runs in the
worker's own container — where `BACKUP_DIR` is the volume's mount point and `DATABASE_URL` is the
address the application already has. A dump needs no session secret and no key, and nothing here
decrypts anything.
"""

from __future__ import annotations

from pathlib import Path

from spendle.operations.adapters.backups import TheBackupsInADirectory
from spendle.operations.adapters.dumping import PgDump
from spendle.operations.adapters.environment import Settings
from spendle.operations.adapters.schema import TheRecordedRevision
from spendle.operations.adapters.version import the_version_of_spendle
from spendle.operations.application.backups import KeepTheLastFourteen, TakeABackup
from spendle.shared.domain.clock import Clock


def the_backups_of(settings: Settings) -> TheBackupsInADirectory:
    """`OPS-R17`: where backups live, which is the directory the setting names (D26)."""
    return TheBackupsInADirectory(Path(settings.backup_dir))


def take_a_backup(settings: Settings, *, clock: Clock) -> TakeABackup:
    """`OPS-R17`, `OPS-R18`: the backup the operator's command and the worker's job both take.

    The revision is read through the application's own address rather than the owner's: the worker
    holds exactly `DATABASE_URL` (`OPS-R01`), and the role it names may read every table the
    migration step grants — which is what makes a dump taken this way complete. The restore is the
    operator's own act, with the owner's address (`OPS-R23`).
    """
    return TakeABackup(
        dump=PgDump(settings.database_url),
        backups=the_backups_of(settings),
        revision=TheRecordedRevision(settings.database_url),
        version=the_version_of_spendle(),
        clock=clock,
    )


def keep_the_last_fourteen(settings: Settings) -> KeepTheLastFourteen:
    """`OPS-R19`: the pass that deletes what is older than the last fourteen backups."""
    return KeepTheLastFourteen(backups=the_backups_of(settings))
