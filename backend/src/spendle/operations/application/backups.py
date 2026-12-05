"""Taking a backup, and the pass that keeps the last fourteen: `OPS-R17` to `OPS-R22`.

Two use cases, and each is the whole of what one of `OPS-R12`'s jobs does — the backup, and the
retention pass — so the worker's schedule and the operator's command run the same code.

**Taking one** (`TakeABackup`, `OPS-R17`, `OPS-R18`). Four things, in an order that is the design:
the revision is read first, because a manifest has to name one and a backup that could not is not
worth a dump; the dump is taken next, which is the expensive part; the manifest is built around what
came back, and both files are written. The instant the backup names is the one the clock read before
any of it, so a manifest's time is when the backup *began* rather than when the dump finished, and a
test that pins the clock reads back exactly what it pinned (`FCT-R03`).

**Keeping the last fourteen** (`KeepTheLastFourteen`, `OPS-R19`, `OPS-R22`). One read of what is on
disk, one rule about which of those go, and one deletion each. What is not a backup is left where it
is and reported: a file this application cannot recognise is not one it should delete, and that is
also the whole of `OPS-R22`'s second half — a pass whose backup failed finds the count where it was
and deletes nothing.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from spendle.operations.application.ports import (
    TheBackupsOnDisk,
    TheDumpOfTheDatabase,
    TheRecordedRevision,
)
from spendle.operations.domain.backups import (
    TheManifest,
    the_checksum_of,
    the_name_of_a_backup,
    the_ones_to_delete,
)
from spendle.shared.domain.clock import Clock

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BackupReport:
    """`OPS-R17`: what a backup came to — the name its two files share, and its manifest."""

    name: str
    manifest: TheManifest


@dataclass(frozen=True)
class RetentionReport:
    """`OPS-R19`, `OPS-R22`: what the retention pass deleted, and what it left where it was."""

    deleted: tuple[str, ...]
    left_alone: tuple[str, ...]


class TakeABackup:
    """`OPS-R17`, `OPS-R18`: one backup, now, as the command and the daily job both take it."""

    def __init__(
        self,
        *,
        dump: TheDumpOfTheDatabase,
        backups: TheBackupsOnDisk,
        revision: TheRecordedRevision,
        version: str,
        clock: Clock,
    ) -> None:
        """The four things a backup is made of, and the clock its instant comes from.

        `version` is handed in rather than read here because the domain reads no settings and no
        package metadata (`PLAN.md` section 3): the composition root asks the distribution what
        version it is, and this use case writes the answer into the manifest.
        """
        self._dump = dump
        self._backups = backups
        self._revision = revision
        self._version = version
        self._clock = clock

    async def __call__(self) -> BackupReport:
        """The revision, the dump, the manifest and the two files — in that order (`OPS-R17`).

        A dump that was taken and then could not be written raises out of `write`, and the pair on
        disk is whatever landed: the manifest is written last, so whatever is left is not a backup
        and the retention pass will not count it (`OPS-R22`). Nothing here catches that failure —
        the job's own machinery records it (`OPS-R15`) and the command prints it.
        """
        taken_at = self._clock.now()
        revision = await self._revision.the_one()
        dump = await self._dump.taken()
        manifest = TheManifest(
            spendle_version=self._version,
            schema_revision=revision,
            taken_at=taken_at,
            sha256=the_checksum_of(dump),
        )
        await self._backups.write(name=the_name_of_a_backup(taken_at), dump=dump, manifest=manifest)
        logger.info(
            "a backup was taken",
            extra={
                "fields": {
                    "backup": the_name_of_a_backup(taken_at),
                    "schema_revision": revision,
                    "bytes": len(dump),
                }
            },
        )
        return BackupReport(name=the_name_of_a_backup(taken_at), manifest=manifest)


class KeepTheLastFourteen:
    """`OPS-R19`, `OPS-R22`: the pass that keeps the last fourteen backups and deletes the rest."""

    def __init__(self, *, backups: TheBackupsOnDisk) -> None:
        self._backups = backups

    async def __call__(self) -> RetentionReport:
        """What is on disk, what of it goes, and what is not a backup at all.

        The leftovers are logged and reported rather than deleted: a dump with no manifest is
        evidence that a backup failed, and an operator reading the record of the pass is better
        served by knowing it is there than by finding it quietly gone.
        """
        present = await self._backups.the_backups()
        going = the_ones_to_delete(present)
        for backup in going:
            await self._backups.delete(backup.name)
        left_alone = await self._backups.what_is_not_a_backup()
        if left_alone:
            logger.warning(
                "there are files where backups are kept that are not backups, and nothing deletes",
                extra={"fields": {"files": ", ".join(left_alone), "kept": len(present)}},
            )
        if going:
            logger.info(
                "the retention pass deleted the oldest backups",
                extra={"fields": {"deleted": len(going), "kept": len(present) - len(going)}},
            )
        return RetentionReport(
            deleted=tuple(backup.name for backup in going), left_alone=left_alone
        )
