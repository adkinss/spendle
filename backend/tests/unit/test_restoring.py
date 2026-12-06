"""The restore as rules: `OPS-R23` to `OPS-R25` (slice 9.5).

Three rules, and each is a claim about values rather than about a running system: what makes a dump
one that may be written at all (`OPS-R23`), when a database that already holds data is refused
(`OPS-R24`), and what the operator's tool is given so that replaying a dump is the one transaction
it has to be (`OPS-R25`).

What a restore *does* — a real dump loaded by `psql` into a real database, and the migration step
afterwards — is `tests/integration/operations/test_the_restore.py`'s, and the round trip against the
real stack is `tests/docker_stack/test_the_round_trip.py`'s. What is here is everything around that:
reading one backup's two files from a path, and the sentences that stop a restore before it writes
anything.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from spendle.operations.adapters.backups import TheBackupAtAPath, TheBackupsInADirectory
from spendle.operations.adapters.loading import the_command_for, the_input_for
from spendle.operations.domain.backups import (
    DUMP_SUFFIX,
    MANIFEST_SUFFIX,
    TheManifest,
    the_checksum_of,
    the_name_of_a_backup,
)
from spendle.operations.domain.errors import TheBackupCannotBeRead
from spendle.operations.domain.restoring import (
    WhatADatabaseHolds,
    the_refusal_for_a_database_that_holds,
    the_refusal_for_a_dump,
)
from tests.support.backups import A_DUMP, A_REVISION, a_manifest_for

#: The instant this file's backups were taken at, and the manifest they hold (`OPS-R17`).
TAKEN_AT = datetime(2026, 12, 5, 3, 15, 0, tzinfo=UTC)
MANIFEST = a_manifest_for(TAKEN_AT)
#: The revisions this version of spendle knows: the head, and the one before it (`OPS-R23`).
KNOWN_REVISIONS = frozenset({A_REVISION, "0019_job_runs"})
#: A revision from a later spendle than this one, which this image has no migration path from.
A_REVISION_FROM_THE_FUTURE = "0099_a_revision_after_this_one"


def test_OPS_R23_a_dump_whose_checksum_does_not_match_its_manifest_is_refused() -> None:
    """`OPS-R23`: the checksum is checked first, and a dump that fails it is refused.

    A dump is the file its manifest's SHA-256 is of (`OPS-R17`), so a file whose bytes are not that
    dump is a file something happened to: a truncated copy, a half-written backup, or one somebody
    edited. The refusal names both digests, because those are what say the file is not the one the
    manifest was written for.
    """
    changed = A_DUMP + b"-- and one line no backup of ours wrote\n"

    assert (
        the_refusal_for_a_dump(dump=A_DUMP, manifest=MANIFEST, known_revisions=KNOWN_REVISIONS)
        is None
    )

    refusal = the_refusal_for_a_dump(
        dump=changed, manifest=MANIFEST, known_revisions=KNOWN_REVISIONS
    )

    assert refusal is not None, "a dump whose checksum does not match its manifest was accepted"
    assert "does not match" in refusal
    assert MANIFEST.sha256 in refusal, "the refusal does not name the manifest's checksum"
    assert the_checksum_of(changed) in refusal, "the refusal does not name the dump's own checksum"


def test_OPS_R23_a_dump_from_a_revision_this_version_does_not_know_is_refused() -> None:
    """`OPS-R23`: the manifest's revision is checked, and one from a later spendle is refused.

    `OPS-R25` runs the migration step afterwards, which is what takes a dump at a revision this
    image ships *from* up to the one it expects. A revision the image has never heard of has no such
    path — the migrations that would arrive there are not in this image — so the dump is refused
    rather than written and left at a schema nothing here can read. The checksum passes here, so
    this is the revision check failing rather than the other one.
    """
    later = TheManifest(
        spendle_version=MANIFEST.spendle_version,
        schema_revision=A_REVISION_FROM_THE_FUTURE,
        taken_at=MANIFEST.taken_at,
        sha256=MANIFEST.sha256,
    )

    refusal = the_refusal_for_a_dump(dump=A_DUMP, manifest=later, known_revisions=KNOWN_REVISIONS)

    assert refusal is not None, "a revision this version does not know was accepted"
    assert A_REVISION_FROM_THE_FUTURE in refusal, "the refusal does not name the dump's revision"
    assert "does not know" in refusal


def test_OPS_R24_a_database_that_holds_data_is_refused_and_the_counts_are_named() -> None:
    """`OPS-R24`: the sentence an operator gets, and the one thing they do about it.

    The counts are the requirement: a refusal saying only "this database already holds data" would
    make an operator count by hand, and the two numbers are what say whether they are about to write
    over a household of two rows or of five hundred. A database that holds nothing is not refused at
    all — restoring into an empty one is the ordinary case — so this rule answers nothing there.
    """
    refusal = the_refusal_for_a_database_that_holds(WhatADatabaseHolds(members=3, transactions=500))

    assert refusal is not None, "a database holding 3 members and 500 transactions was accepted"
    assert "3 members" in refusal, "the refusal does not name how many members it found"
    assert "500 transactions" in refusal, "the refusal does not name how many transactions it found"
    assert "--replace" in refusal, "the refusal does not say what to do about it"
    assert the_refusal_for_a_database_that_holds(WhatADatabaseHolds(0, 0)) is None
    assert (
        the_refusal_for_a_database_that_holds(WhatADatabaseHolds(members=1, transactions=0))
        is not None
    )


def test_OPS_R25_the_load_empties_the_schema_and_replays_the_dump_in_one_transaction() -> None:
    """`OPS-R25`, D27: `psql`, the dump on its input, and the whole of it in one transaction.

    Two facts, and both are about what a plain dump is. It carries no `DROP` of its own (`OPS-R17`
    gives it neither `--clean` nor `--if-exists`), so a dump replayed over a schema that already has
    its tables fails on the first `CREATE TABLE` — the schema is therefore emptied first, and by the
    same two statements a database the migrations have never touched is covered. The emptying and
    the dump then go into *one* transaction, so a dump that fails half way leaves the database as it
    was rather than as an empty schema, which is the same promise `OPS-R23` makes about writing
    nothing before the checks pass.

    The password is the other half: `PGPASSWORD` in the child's environment and never an argument
    (`OPS-R37`), exactly as `pg_dump` is given it.
    """
    command, environment = the_command_for("postgresql+asyncpg://app:the-password@db:5432/db")
    loaded = the_input_for(A_DUMP).decode("utf-8")

    assert command[0] == "psql", "a text dump is replayed by psql, not by pg_restore (D20, D27)"
    assert "--dbname=postgresql://app@db:5432/db" in command
    assert "--single-transaction" in command, "the emptying and the dump are not one transaction"
    assert "--set=ON_ERROR_STOP=on" in command, "a statement that failed would be stepped over"
    assert "--no-password" in command, "a restore that can stop and ask for input is not a command"
    assert environment == {"PGPASSWORD": "the-password"}
    assert not [argument for argument in command if "the-password" in argument]
    assert "DROP SCHEMA public CASCADE" in loaded, "the schema is not emptied first"
    assert "CREATE SCHEMA public" in loaded, "the schema is not made again"
    assert loaded.endswith(A_DUMP.decode("utf-8")), "the dump is not replayed after the emptying"


@pytest.mark.anyio
async def test_OPS_R23_a_path_that_is_not_a_backup_is_refused(tmp_path: Path) -> None:
    """`OPS-R23`: what the command was pointed at, refused before a database is touched at all.

    A backup is a pair (`OPS-R17`) and the manifest is found beside the dump the operator named, so
    each way of not being one is refused with the path in the sentence — the path is what they
    typed. A path that is not a dump is its own refusal rather than a confusing checksum failure
    later, because the pointer to the manifest is derived from the dump's own name and a manifest
    named by mistake would otherwise be read back as a dump.
    """
    taken_at = datetime(2026, 12, 5, 4, 0, 0, tzinfo=UTC)
    name = the_name_of_a_backup(taken_at)
    dump = tmp_path / f"{name}{DUMP_SUFFIX}"
    dump.write_bytes(A_DUMP)

    with pytest.raises(TheBackupCannotBeRead) as no_manifest:
        await TheBackupAtAPath(dump).read()
    assert str(tmp_path / f"{name}{MANIFEST_SUFFIX}") in str(no_manifest.value)

    (tmp_path / f"{name}{MANIFEST_SUFFIX}").write_text("{ not a manifest", encoding="utf-8")
    with pytest.raises(TheBackupCannotBeRead) as unreadable:
        await TheBackupAtAPath(dump).read()
    assert str(tmp_path / f"{name}{MANIFEST_SUFFIX}") in str(unreadable.value)

    with pytest.raises(TheBackupCannotBeRead) as not_a_dump:
        await TheBackupAtAPath(tmp_path / f"{name}{MANIFEST_SUFFIX}").read()
    assert DUMP_SUFFIX in str(not_a_dump.value), "nothing says what the path should have been"


@pytest.mark.anyio
async def test_a_backup_is_read_from_the_path_it_is_at(tmp_path: Path) -> None:
    """`OPS-R17`, `OPS-R23`: the dump's bytes, and the manifest its pair holds.

    The pair is written through the real writer (`TheBackupsInADirectory`), so what a restore reads
    is what a backup is. What comes back is the dump's own bytes, because the checksum of `OPS-R23`
    is a checksum *of the bytes*: something that answered a re-serialised dump could pass a check
    the file itself would fail.
    """
    taken_at = datetime(2026, 12, 5, 4, 0, 0, tzinfo=UTC)
    manifest = a_manifest_for(taken_at)
    name = the_name_of_a_backup(taken_at)
    await TheBackupsInADirectory(tmp_path).write(name=name, dump=A_DUMP, manifest=manifest)

    dump, read_back = await TheBackupAtAPath(tmp_path / f"{name}{DUMP_SUFFIX}").read()

    assert dump == A_DUMP
    assert read_back == manifest
