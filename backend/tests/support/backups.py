"""Backups arranged by a test: the real writer, over a real directory (`PLAN.md` §4, slice 9.4).

The retention rule counts backups rather than reading them, so a test that is about retention needs
backups that *exist* and nothing more: `a_backup_at` writes a pair through the real
`TheBackupsInADirectory`, which is the same code the worker's job and the operator's command run.
What a dump contains is `tests/integration/operations/test_the_backup.py`'s business, and that file
takes real ones with the real tool.

The dump's bytes here are small on purpose. The four facts of the manifest are real ones — a
checksum of those bytes, a version, a revision and an instant — and nothing in this module decides
anything by reading a dump, so a small one proves exactly as much as a large one.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from spendle.operations.adapters.backups import TheBackupsInADirectory
from spendle.operations.domain.backups import (
    Backup,
    TheManifest,
    the_checksum_of,
    the_name_of_a_backup,
)

#: What a test's dump holds: a line of SQL, which nothing in this module reads.
A_DUMP = b"--\n-- PostgreSQL database dump\n--\nSELECT 1;\n"
#: The revision a manifest names, which is one this repository really had.
A_REVISION = "0020_a_household_backup_hour"
#: The version a manifest names, which is what `pyproject.toml` declares.
A_VERSION = "0.0.0"


def a_manifest_for(at: datetime) -> TheManifest:
    """`OPS-R17`: the four facts of a manifest, at the instant a test names."""
    return TheManifest(
        spendle_version=A_VERSION,
        schema_revision=A_REVISION,
        taken_at=at,
        sha256=the_checksum_of(A_DUMP),
    )


async def a_backup_at(directory: TheBackupsInADirectory, *, at: datetime) -> Backup:
    """One backup written by the real writer, so what a test arranges is our own code's output."""
    manifest = a_manifest_for(at)
    name = the_name_of_a_backup(at)
    await directory.write(name=name, dump=A_DUMP, manifest=manifest)
    return Backup(name=name, manifest=manifest)


async def the_backups_ending_at(
    directory: TheBackupsInADirectory, *, count: int, at: datetime
) -> list[Backup]:
    """`count` backups, an hour apart, the last of them at `at`, oldest first."""
    return [
        await a_backup_at(directory, at=at - timedelta(hours=count - 1 - hour))
        for hour in range(count)
    ]
