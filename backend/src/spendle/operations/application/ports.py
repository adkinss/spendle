"""The ports the operations area needs, so its use cases do not know who answers them."""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, runtime_checkable

from spendle.operations.domain.backups import Backup, TheManifest
from spendle.operations.domain.jobs import JobName, JobRun
from spendle.operations.domain.restoring import WhatADatabaseHolds
from spendle.operations.domain.roles import ApplicationRole
from spendle.shared.domain.exporting import AFile, AnEntry
from spendle.shared.domain.timezone import Zone
from spendle.shared.domain.viewer import Viewer


@runtime_checkable
class ReadinessProbe(Protocol):
    """One part of the instance that readiness confirms (`OPS-R09`, `OPS-R11`)."""

    name: str

    async def healthy(self) -> bool:
        """Whether this part answers. Never raises: an unreachable part is simply not healthy."""
        ...


@runtime_checkable
class MigratingDatabase(Protocol):
    """What the migration step does to a database (`OPS-R06`, `OPS-R07`).

    Four calls in the order they have to happen: the role the application connects as, the
    migrations themselves, the record of the revision they reached, and the grants that let that
    role use what the migrations made.
    """

    async def make_or_update_role(self, role: ApplicationRole) -> None:
        """Create the application's role, or bring its password up to date (`OPS-R06`)."""
        ...

    async def upgrade_to_head(self) -> None:
        """Run the migrations the application expects, as the owner (`OPS-R06`)."""
        ...

    async def record_the_revision(self, applied_at: datetime) -> str:
        """`OPS-R07`: record the revision the database is now at, and when; answer that revision."""
        ...

    async def grant_to(self, role: ApplicationRole) -> None:
        """Give the role the rights the specs allow, and no others (`OPS-R06`, `IDN-R52`)."""
        ...


@runtime_checkable
class JobWork(Protocol):
    """`OPS-R12`: one job's work, which a pass runs and whose answer is that job's own.

    The pass never reads the answer: a sync's is the run it made (`SYN-R47`) and the engine's is
    what its day came to (`INS-R09`), and each belongs to the area that made it. What the machinery
    owns is that the work was run, once, under the job's lock, and recorded.
    """

    async def __call__(self) -> object:
        """Run the job."""
        ...


@runtime_checkable
class JobRuns(Protocol):
    """`OPS-R14`, `OPS-R15`: the record of each job's runs, as a pass reads it and writes it."""

    async def record(self, run: JobRun) -> None:
        """Write one run, with the words it failed with where it failed (`OPS-R15`)."""
        ...

    async def the_last_run_at(self, job: JobName) -> datetime | None:
        """`OPS-R14`: when this job last ran, or nothing when it never has."""
        ...


@runtime_checkable
class JobLock(Protocol):
    """`OPS-R13`: one run of one job at a time, however many workers are running."""

    def held(self, job: JobName) -> AbstractAsyncContextManager[bool]:
        """Whether this attempt got the job, and the lock is held until the block ends.

        A context manager rather than two calls, so a lock cannot be taken and forgotten:
        PostgreSQL's own advisory lock goes when the connection that took it does, and the block is
        what says how long that is.
        """
        ...


@runtime_checkable
class TheHouseholdToScheduleFor(Protocol):
    """`OPS-R16`: the household's zone, and the two hours its four jobs are computed from.

    The values are plain ones and their order is in the answer's own name below, which is the shape
    every crossing in this codebase has (`TheHouseholdOfTheDay` answers a date and a set of ids, and
    `TheHouseholdForTheInsights` an id and a zone): no area hands another a record of its own.
    """

    async def the_one(self) -> tuple[Zone, int, int] | None:
        """The household's zone, sync hour and backup hour — or nothing while it is unset up."""
        ...


@runtime_checkable
class TheDumpOfTheDatabase(Protocol):
    """`OPS-R17`: the database, as the dump a backup holds."""

    async def taken(self) -> bytes:
        """Take the dump, or refuse with what the tool said (`TheDumpCouldNotBeTaken`)."""
        ...


@runtime_checkable
class TheBackupsOnDisk(Protocol):
    """`OPS-R17`, `OPS-R19`: where backups live, as the backup and the retention pass read it."""

    async def write(self, *, name: str, dump: bytes, manifest: TheManifest) -> None:
        """Write one backup's two files, the manifest last (`OPS-R17`)."""
        ...

    async def the_backups(self) -> tuple[Backup, ...]:
        """Every complete backup there is (`OPS-R17`): a dump and a manifest that reads."""
        ...

    async def what_is_not_a_backup(self) -> tuple[str, ...]:
        """`OPS-R22`: the files left where a backup is not, which nothing deletes."""
        ...

    async def delete(self, name: str) -> None:
        """Both files of one backup (`OPS-R19`)."""
        ...


@runtime_checkable
class TheRecordedRevision(Protocol):
    """`OPS-R17`: the schema revision a backup's manifest names."""

    async def the_one(self) -> str:
        """The revision the database is at, or a refusal where it cannot be read."""
        ...


@runtime_checkable
class TheBackupOnDisk(Protocol):
    """`OPS-R23`: the one backup a restore is pointed at, wherever on the filesystem it is."""

    async def read(self) -> tuple[bytes, TheManifest]:
        """The dump's own bytes and the manifest beside them, or a refusal naming the path.

        The bytes rather than a parsed dump, because the checksum `OPS-R23` checks is a checksum *of
        the bytes* (`domain/restoring.py`): anything that re-serialised a dump could pass a check
        the file itself would fail.
        """
        ...


@runtime_checkable
class TheDatabaseToLoad(Protocol):
    """`OPS-R25`: the database a dump is replayed into, which is the owner's act (`OPS-R06`)."""

    async def loaded(self, dump: bytes) -> None:
        """Empty the schema and replay the dump, the whole of it in one transaction (D27)."""
        ...


@runtime_checkable
class TheCountsInTheDatabase(Protocol):
    """`OPS-R24`, `OPS-R25`: the counts a restore refuses on, and reports afterwards."""

    async def counted(self) -> WhatADatabaseHolds:
        """The two counts, answered by the database itself.

        `OPS-R24` reads them to refuse a database that holds data, and `OPS-R25` reads them again
        after the migration step to report what was restored: the same two numbers, from the same
        place, so the sentence an operator refused on and the report they read are the same facts.
        """
        ...


@runtime_checkable
class Repositories(Protocol):
    """`OPS-R15`: the repositories one transaction of the jobs' database hands over."""

    job_runs: JobRuns


@runtime_checkable
class JobsDatabase(Protocol):
    """`OPS-R15`: the record's own database, as a series of transactions (`SPD-R26`)."""

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...


@runtime_checkable
class TheRowsAnAreaExports(Protocol):
    """`OPS-R27`, `OPS-R28`: one area's own tables, as the CSV files an export holds.

    Declared here and implemented by the area that owns the rows, which is the arrangement every
    crossing in this codebase uses (`spendle.identity.adapters.schedule` is this area's own port
    answered by the household's row): the provider's adapter satisfies this protocol without
    importing it, and the composition root is the only layer that knows both sides.

    **The area does its own scoping.** `OPS-R28` says an export holds exactly the rows the member
    may read, and who may read what is each area's own rule — `ACC-R11`'s scope, `BIL-R36`'s bills —
    so the viewer is handed over and the rows come back already scoped. This area never filters a
    row: two copies of a visibility rule are two chances to disagree about who may see what
    (`spendle.accounts.adapters.scope` says the same of the four readers it serves).
    """

    name: str

    async def files_for(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """The files this area contributes to one member's export (`OPS-R27`)."""
        ...


@runtime_checkable
class TheArchiveOfFiles(Protocol):
    """`OPS-R27`, `OPS-R31`: the files of an export, as the bytes of one ZIP.

    A port rather than a call, because `PLAN.md` section 3 keeps the `csv` and `zipfile` modules out
    of the application layer: the domain decides what each file holds, and the writer decides only
    how text is quoted, encoded and compressed.
    """

    def write(self, *, entries: Sequence[AnEntry]) -> bytes:
        """`OPS-R27`: the entries as a file a browser saves, in the order they were handed over."""
        ...
