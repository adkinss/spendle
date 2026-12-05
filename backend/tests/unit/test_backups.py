"""The backup and the retention pass as rules: `OPS-R17`, `OPS-R19`, `OPS-R22` (slice 9.4).

The dump itself is a tool's output and needs a real PostgreSQL, so what a backup *contains* is
`tests/integration/operations/test_the_backup.py`. What is here is everything around it, and every
test below really writes: `TheBackupsInADirectory` is driven over a temporary directory, so the
retention rule is a claim about files that exist rather than about a list somebody typed.

`OPS-S15` lives here whole, because fifteen backups are fifteen backups whatever took them, and so
does `OPS-R22`'s second half: "no older backup is deleted as if it had succeeded" is a property of
what counts as a backup. A dump with no manifest is not one — the manifest is written last, so it is
what says a backup finished — so a pass that failed leaves the count where it was.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from spendle.operations.adapters.backups import TheBackupsInADirectory
from spendle.operations.adapters.dumping import the_command_for
from spendle.operations.application.backups import KeepTheLastFourteen
from spendle.operations.domain.backups import (
    KEEPING,
    TheManifest,
    the_address_a_tool_is_given,
    the_checksum_of,
    the_name_of_a_backup,
)
from spendle.operations.domain.errors import TheBackupCouldNotBeWritten
from tests.support.backups import A_DUMP, a_manifest_for, the_backups_ending_at

#: The instant these tests take their first backup at, and the dump's own bytes: the retention rule
#: counts backups, so what is in one does not matter to it. `OPS-S14` is where the bytes are real.
TAKEN_AT = datetime(2026, 12, 5, 3, 15, 0, tzinfo=UTC)
MANIFEST = a_manifest_for(TAKEN_AT)
#: The last instant a test writes a backup at, so fifteen of them span fifteen hours.
THE_LAST_BACKUP_AT = TAKEN_AT + timedelta(hours=14)
#: `OPS-R17`: the four facts the manifest names, and nothing else, as the file holds them.
THE_FOUR_FACTS = {"spendle_version", "schema_revision", "taken_at", "sha256"}


@pytest.mark.anyio
async def test_OPS_S15_fifteen_backups_leave_fourteen_and_the_oldest_is_the_one_deleted(
    tmp_path: Path,
) -> None:
    """`OPS-S15`, `OPS-R19`: the oldest goes, fourteen remain, and the newest is untouched.

    The newest is checked by reading its bytes rather than by counting: `OPS-R19` says the retention
    pass "SHALL never delete the newest", and a rule that deleted the wrong end of the list would
    leave fourteen files behind just as happily.
    """
    directory = TheBackupsInADirectory(tmp_path)
    written = await the_backups_ending_at(directory, count=15, at=THE_LAST_BACKUP_AT)

    report = await KeepTheLastFourteen(backups=directory)()

    remaining = await directory.the_backups()
    assert report.deleted == (written[0].name,)
    assert len(remaining) == KEEPING
    assert {one.name for one in remaining} == {one.name for one in written[1:]}
    assert not (tmp_path / f"{written[0].name}.dump").exists()
    assert not (tmp_path / f"{written[0].name}.manifest.json").exists()
    assert (tmp_path / f"{written[-1].name}.dump").read_bytes() == A_DUMP
    assert (tmp_path / f"{written[-1].name}.manifest.json").is_file()


@pytest.mark.anyio
async def test_OPS_R19_fourteen_backups_are_all_kept(tmp_path: Path) -> None:
    """`OPS-R19`: the fourteen are kept, and the pass that finds fourteen deletes nothing.

    The boundary is the point: "the last 14" means a fifteenth is what starts deleting, and a pass
    that deleted one of exactly fourteen would be deleting a backup it was told to keep.
    """
    directory = TheBackupsInADirectory(tmp_path)
    written = await the_backups_ending_at(directory, count=KEEPING, at=THE_LAST_BACKUP_AT)

    report = await KeepTheLastFourteen(backups=directory)()

    assert report.deleted == ()
    assert {one.name for one in await directory.the_backups()} == {one.name for one in written}
    assert sorted(one.name for one in tmp_path.iterdir()) == sorted(
        f"{one.name}{ending}" for one in written for ending in (".dump", ".manifest.json")
    )


@pytest.mark.anyio
async def test_OPS_R22_what_is_not_a_backup_is_left_alone_and_is_not_counted(
    tmp_path: Path,
) -> None:
    """`OPS-R22`: a dump with no manifest is not a backup, so a failed pass deletes no older one.

    The manifest is written last, so a run that died part-way leaves exactly this: a dump and no
    manifest. Counting it as a backup would mean the next retention pass deleting a good older
    backup because a bad newer one existed, which is the sentence `OPS-R22` forbids.
    """
    directory = TheBackupsInADirectory(tmp_path)
    written = await the_backups_ending_at(directory, count=KEEPING, at=THE_LAST_BACKUP_AT)
    half_written = f"{the_name_of_a_backup(TAKEN_AT + timedelta(hours=99))}.dump"
    (tmp_path / half_written).write_bytes(A_DUMP)

    report = await KeepTheLastFourteen(backups=directory)()

    assert report.deleted == ()
    assert report.left_alone == (half_written,)
    assert {one.name for one in await directory.the_backups()} == {one.name for one in written}
    assert (tmp_path / half_written).is_file(), "retention deleted something it cannot identify"


@pytest.mark.anyio
async def test_OPS_R22_a_backup_that_cannot_be_written_is_refused(tmp_path: Path) -> None:
    """`OPS-R22`: a destination that cannot be written is a refusal naming the directory.

    Nothing is left behind to be mistaken for a backup: the refusal comes out of the write itself,
    and `tests/integration/operations/test_the_backup.py` is where the *worker* records it as a
    failed run rather than stopping.
    """
    refused = tmp_path / "not-writable"
    refused.mkdir()
    refused.chmod(0o500)
    try:
        with pytest.raises(TheBackupCouldNotBeWritten) as refusal:
            await TheBackupsInADirectory(refused).write(
                name=the_name_of_a_backup(TAKEN_AT), dump=A_DUMP, manifest=MANIFEST
            )
    finally:
        refused.chmod(0o700)

    assert str(refused) in str(refusal.value)
    assert list(refused.iterdir()) == []


def test_OPS_R17_the_manifest_names_the_version_the_revision_the_time_and_the_checksum() -> None:
    """`OPS-R17`: the four facts, written down and read back as the same four."""
    written = json.loads(MANIFEST.as_json())

    assert set(written) == THE_FOUR_FACTS
    assert written["sha256"] == hashlib.sha256(A_DUMP).hexdigest()
    assert TheManifest.from_json(MANIFEST.as_json()) == MANIFEST
    assert written["taken_at"].startswith("2026-12-05T03:15:00")


def test_OPS_R17_the_checksum_is_of_the_dump_the_manifest_names() -> None:
    """`OPS-R17`: a checksum that survived a change to the dump would check nothing (`OPS-R23`)."""
    assert the_checksum_of(A_DUMP) == MANIFEST.sha256
    assert the_checksum_of(A_DUMP + b"\n") != MANIFEST.sha256
    assert len(MANIFEST.sha256) == 64, "a SHA-256 is 32 bytes, written as 64 hex digits"


def test_OPS_R17_a_dumps_address_keeps_its_password_out_of_the_command_line() -> None:
    """`OPS-R17`, `OPS-R37`: the tool is given a libpq address, and the password apart from it.

    Two things are stripped and both matter. The asyncpg driver is not something `pg_dump` knows,
    so the address would be refused outright; and an argument is readable by every process on the
    machine, so a password in one is a credential in a place `SYN-R11` does not allow.
    """
    address, password = the_address_a_tool_is_given("postgresql+asyncpg://app:secret@db:5432/db")

    assert address == "postgresql://app@db:5432/db"
    assert password == "secret"
    assert the_address_a_tool_is_given("postgresql+asyncpg://app@db/db")[1] is None


def test_OPS_R17_the_dump_is_one_an_operator_could_restore_by_hand() -> None:
    """`OPS-R17`, D20: plain SQL, no owner and no grants — a file a person can read (`OPS-S16`).

    The tests of `OPS-S16` inspect the dump, which is only possible because it is text; and the
    restore of `OPS-R25` runs as the owner and re-grants afterwards, so the dump must carry neither
    an owner to be set to nor a grant that names a role that may not exist yet.
    """
    command, environment = the_command_for("postgresql+asyncpg://app:the-password@db:5432/db")

    assert command[0] == "pg_dump"
    assert "--dbname=postgresql://app@db:5432/db" in command
    assert "--format=plain" in command
    assert "--no-owner" in command
    assert "--no-acl" in command
    assert "--no-password" in command, "a dump that can stop and ask for input is not a job"
    assert environment == {"PGPASSWORD": "the-password"}
    assert not [argument for argument in command if "the-password" in argument]


def test_a_backups_name_is_its_instant_in_the_order_time_runs() -> None:
    """`OPS-R17`: the name is the instant, so a directory listing reads as a history.

    A name two backups could share would let one replace the other without anything saying so, which
    is why the instant is written to the microsecond rather than to the second.
    """
    earlier = the_name_of_a_backup(TAKEN_AT)
    later = the_name_of_a_backup(TAKEN_AT + timedelta(microseconds=1))

    assert earlier.startswith("spendle-2026-12-05T03-15-00")
    assert earlier.endswith("Z")
    assert earlier < later
    assert the_name_of_a_backup(TAKEN_AT) == earlier
