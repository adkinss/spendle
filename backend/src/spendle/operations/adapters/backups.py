"""The backups on disk: the pair of files one backup is, in one directory (`OPS-R17`, `OPS-R19`).

One directory, named by the `BACKUP_DIR` setting (D26), and two files per backup: `<name>.dump` and
`<name>.manifest.json`. The dump is written first and the manifest second, so a manifest on disk is
the marker that says a backup finished — which is what makes a half-written pair something retention
treats as *not a backup* rather than as a backup whose time it has to guess at (`OPS-R22`).

**Reading is forgiving in one direction, and only one.** A file that is not part of a complete pair,
or a pair whose manifest cannot be read, is left alone, reported and never deleted. The alternative
— calling an unreadable manifest the oldest backup — would delete the wrong file.

The directory is made when a backup is written, because the setting names a *path* rather than
promising that somebody made it; and every failure of the filesystem is answered as
`TheBackupCouldNotBeWritten`, naming the directory and what the system said, since that sentence is
what an operator acts on (`OPS-R22`).
"""

from __future__ import annotations

import logging
from pathlib import Path

from spendle.operations.domain.backups import (
    DUMP_SUFFIX,
    MANIFEST_SUFFIX,
    Backup,
    TheManifest,
)
from spendle.operations.domain.errors import TheBackupCannotBeRead, TheBackupCouldNotBeWritten

logger = logging.getLogger(__name__)


class TheBackupsInADirectory:
    """`OPS-R17`: the backups in one directory, as the pass and the retention rule read them."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    @property
    def directory(self) -> Path:
        """Where these backups are, which is the path a refusal names."""
        return self._directory

    async def write(self, *, name: str, dump: bytes, manifest: TheManifest) -> None:
        """The dump, and then the manifest that says the backup finished (`OPS-R17`)."""
        try:
            self._directory.mkdir(parents=True, exist_ok=True)
            (self._directory / f"{name}{DUMP_SUFFIX}").write_bytes(dump)
            (self._directory / f"{name}{MANIFEST_SUFFIX}").write_text(
                manifest.as_json(), encoding="utf-8"
            )
        except OSError as refusal:
            raise TheBackupCouldNotBeWritten(
                f"The backup could not be written to {self._directory}: {refusal}"
            ) from refusal

    async def the_backups(self) -> tuple[Backup, ...]:
        """Every complete backup, in file-name order — which is the order they were taken in.

        The *rule* orders them by the manifest's own instant (`the_ones_to_delete`), so this reader
        answers what is there rather than deciding anything: a name begins with the instant it was
        taken at (`the_name_of_a_backup`), so the order of this answer is that of a directory
        listing, and nothing here depends on it.
        """
        return tuple(
            Backup(name=name, manifest=manifest)
            for name in self._the_names_of_dumps()
            if (manifest := self._the_manifest_of(name)) is not None
        )

    async def what_is_not_a_backup(self) -> tuple[str, ...]:
        """`OPS-R22`: the files that are not part of a complete backup, which nothing deletes.

        A failed pass, a process stopped between the two writes, or a manifest somebody broke by
        hand all leave files here. They are reported rather than deleted: a file this application
        cannot recognise as its own is not one it should be removing.
        """
        wanted = {
            f"{backup.name}{ending}"
            for backup in await self.the_backups()
            for ending in (DUMP_SUFFIX, MANIFEST_SUFFIX)
        }
        return tuple(name for name in self._the_names() if name not in wanted)

    async def delete(self, name: str) -> None:
        """Both files of one backup (`OPS-R19`).

        The manifest goes first, so a deletion interrupted half-way leaves a dump with no manifest —
        a file that is not a backup, and one the next pass reports rather than counts.
        """
        try:
            for ending in (MANIFEST_SUFFIX, DUMP_SUFFIX):
                (self._directory / f"{name}{ending}").unlink()
        except OSError as refusal:
            raise TheBackupCouldNotBeWritten(
                f"The backup {name} could not be deleted from {self._directory}: {refusal}"
            ) from refusal

    def _the_names(self) -> tuple[str, ...]:
        """Every file in the directory, sorted, or nothing at all where it does not exist yet."""
        if not self._directory.is_dir():
            return ()
        return tuple(sorted(entry.name for entry in self._directory.iterdir() if entry.is_file()))

    def _the_names_of_dumps(self) -> tuple[str, ...]:
        """The backups the file names suggest: a name, wherever a dump of it is present."""
        return tuple(
            name.removesuffix(DUMP_SUFFIX)
            for name in self._the_names()
            if name.endswith(DUMP_SUFFIX)
        )

    def _the_manifest_of(self, name: str) -> TheManifest | None:
        """The manifest of the backup called `name`, or nothing where its pair is unusable.

        Both files have to be there, and the manifest has to read: anything else is a pair that is
        not a backup, and `what_is_not_a_backup` is where it is named.
        """
        manifest_path = self._directory / f"{name}{MANIFEST_SUFFIX}"
        if not manifest_path.is_file() or not (self._directory / f"{name}{DUMP_SUFFIX}").is_file():
            return None
        try:
            return TheManifest.from_json(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, KeyError) as refusal:
            logger.warning(
                "a backup's manifest could not be read, so it is not counted as a backup",
                exc_info=True,
                extra={"fields": {"manifest": str(manifest_path), "reason": str(refusal)}},
            )
            return None


class TheBackupAtAPath:
    """`OPS-R23`: the one backup a restore is pointed at, wherever on the filesystem it is.

    A backup is a pair (`OPS-R17`) and the manifest is found *beside* the dump whose path the
    operator typed, named after it. So the dump is what is typed, and this reader is deliberately
    unforgiving about the alternative: a path that does not end in `.dump` is refused by name rather
    than read as a dump, because a manifest read as one would fail the checksum check with a
    sentence about a file nobody chose.

    Nothing here is a *decision* about the dump: the bytes come back as they are and the manifest
    beside them, and `domain/restoring.py` is what says whether they may be written.
    """

    def __init__(self, path: Path) -> None:
        """The path an operator named, which is the dump's."""
        self._path = path

    @property
    def manifest_path(self) -> Path:
        """Where the manifest of this dump is: beside it, named after it (`OPS-R17`)."""
        return self._path.with_name(f"{self._path.name.removesuffix(DUMP_SUFFIX)}{MANIFEST_SUFFIX}")

    async def read(self) -> tuple[bytes, TheManifest]:
        """The dump's own bytes and its manifest, or a refusal naming what is wrong."""
        if not self._path.name.endswith(DUMP_SUFFIX):
            raise TheBackupCannotBeRead(
                f"{self._path} is not a dump: a backup's dump ends in {DUMP_SUFFIX}"
            )
        if not self._path.is_file() or not self.manifest_path.is_file():
            raise TheBackupCannotBeRead(
                f"{self._path} is not a backup: its manifest {self.manifest_path} is not beside it"
            )
        try:
            manifest = TheManifest.from_json(self.manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, KeyError) as refusal:
            raise TheBackupCannotBeRead(
                f"the manifest {self.manifest_path} could not be read: {refusal}"
            ) from refusal
        try:
            return self._path.read_bytes(), manifest
        except OSError as refusal:
            raise TheBackupCannotBeRead(
                f"the dump {self._path} could not be read: {refusal}"
            ) from refusal
