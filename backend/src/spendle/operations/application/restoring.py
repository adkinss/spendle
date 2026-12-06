"""Restoring a backup: `OPS-R23` to `OPS-R25`, as one act in an order that is the design.

Four things, and the order is the whole of the requirement:

1. **The dump and its manifest are read**, from the path an operator named (`OPS-R23`). A path that
   is not a backup's pair stops here, before anything else has been asked of anything.
2. **The checks run before anything is written** (`OPS-R23`): the checksum, and then the revision.
   Both are questions about the file and about the image, so both are answerable without touching
   the database — which is the whole of what "before writing anything" has to mean.
3. **The database is asked what it holds, unless the operator said to replace it** (`OPS-R24`). One
   that holds data is refused with its two counts; `replace=True` is the operator's own decision,
   and it skips the question rather than the answer.
4. **The dump is loaded, and then the migration step runs** (`OPS-R25`): the schema is emptied and
   the dump replayed in one transaction (D27), and the step then brings the restored data to the
   revision this image expects, records that revision, and gives the application's role the rights
   it needs (`OPS-R06`). The counts are read back *after* the step, so what the report holds is the
   restored database's own answer rather than the dump's file size.

The step is called rather than reimplemented: `OPS-R25` says a restore "SHALL run the migration step
afterwards", and `RunTheMigrationStep` is that step — the same order of role, migrations, record and
grants that `spendle migrate` runs (`PLAN.md` 9.2), which a second copy here could only drift from.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from spendle.operations.application.migrating import RunTheMigrationStep
from spendle.operations.application.ports import (
    TheBackupOnDisk,
    TheCountsInTheDatabase,
    TheDatabaseToLoad,
)
from spendle.operations.domain.errors import TheRestoreWasRefused
from spendle.operations.domain.restoring import (
    WhatADatabaseHolds,
    the_refusal_for_a_database_that_holds,
    the_refusal_for_a_dump,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RestoreReport:
    """`OPS-R25`: what a restore came to — the file it was made from, the revision, the counts."""

    source: str
    revision: str
    restored: WhatADatabaseHolds


class RestoreABackup:
    """`OPS-R23` to `OPS-R25`: one backup, restored over one database."""

    def __init__(
        self,
        *,
        source: str,
        backup: TheBackupOnDisk,
        database: TheDatabaseToLoad,
        counts: TheCountsInTheDatabase,
        migration: RunTheMigrationStep,
        known_revisions: frozenset[str],
    ) -> None:
        """The file being restored, the three ports it is restored through, and the step after it.

        `source` is the path as the operator typed it, and it is here rather than read off the
        backup because it is what the report names: a file moved or renamed is still the file
        somebody pointed at. `known_revisions` is handed in rather than read here because the domain
        reads no files and no package metadata (`PLAN.md` section 3): the composition root asks the
        migrations what the chain holds, and this use case holds the answer to `OPS-R23`'s check.
        """
        self._source = source
        self._backup = backup
        self._database = database
        self._counts = counts
        self._migration = migration
        self._known_revisions = known_revisions

    async def __call__(self, *, replace: bool) -> RestoreReport:
        """Read, check, count, load, migrate, count again — in that order (`OPS-R23` to `OPS-R25`).

        Every refusal before the load is a `TheRestoreWasRefused` carrying the rule's own sentence,
        and there is one of each at most: a dump that is not its manifest's, a revision this version
        does not know, and a database that already holds data. The load itself raises out of the
        port (`TheDumpCouldNotBeLoaded`), and the migration step raises out of its own
        (`SpendleError`s the command prints and the tests assert on).
        """
        dump, manifest = await self._backup.read()
        refusal = the_refusal_for_a_dump(
            dump=dump, manifest=manifest, known_revisions=self._known_revisions
        )
        if refusal is not None:
            raise TheRestoreWasRefused(refusal)
        if not replace:
            refusal = the_refusal_for_a_database_that_holds(await self._counts.counted())
            if refusal is not None:
                raise TheRestoreWasRefused(refusal)

        await self._database.loaded(dump)
        migrated = await self._migration()
        restored = await self._counts.counted()
        logger.info(
            "a backup was restored",
            extra={
                "fields": {
                    "source": self._source,
                    "schema_revision": migrated.revision,
                    "members": restored.members,
                    "transactions": restored.transactions,
                }
            },
        )
        return RestoreReport(source=self._source, revision=migrated.revision, restored=restored)
