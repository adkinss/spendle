"""`OPS-S14`, `OPS-S16` and `OPS-S17`: a backup of the real database, and the refusal (slice 9.4).

Three scenarios, and each needs the real thing: `pg_dump` really running, over the database the real
migrations made, writing files into a directory of the test's own. The toolchain image carries the
same pinned client the backend image does (`docker/backend-tools.Dockerfile`, D20, D25), so this is
the worker's own dump rather than an imitation of one.

**`OPS-S14` is taken through the command.** The requirement says a backup is "takeable on demand by
a command", so the test runs `spendle backup` the way an operator does: the real command line, its
settings read from the environment, over this file's database. Then it reads the two files left.

**`OPS-S16` reads the dump as bytes.** What a backup *contains* is the claim, so the test looks in
the file: the Access URL appears nowhere in it, its encrypted form does, and the instance's key does
not. That is only possible because the dump is plain SQL (`OPS-R17`, D20), which is also what makes
it a file an operator can read.

**`OPS-S17` is the worker's.** `OPS-R22` says a backup that cannot be written is *recorded* as a
failure, and the record is `job_runs` (`OPS-R15`). So a destination the process may not write to is
arranged, a pass is made at the household's backup hour, and both halves are read: the failed run,
and the fourteen backups still there — one short of the fifteen that would have had retention delete
the oldest.
"""

from __future__ import annotations

import asyncio
import functools
import hashlib
from datetime import UTC, datetime
from pathlib import Path

import anyio
import pytest
from starlette.types import ASGIApp

from spendle.entrypoints import cli
from spendle.operations.adapters.backups import TheBackupsInADirectory
from spendle.operations.adapters.migrating import expected_revision
from spendle.operations.adapters.version import the_version_of_spendle
from spendle.operations.domain.backups import KEEPING, TheManifest
from spendle.operations.domain.jobs import JobName, JobOutcome
from tests.support import accounts, api, identity, jobs, sync
from tests.support.backups import the_backups_ending_at
from tests.support.database import TestDatabase
from tests.support.environment import environment_with
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

#: 27 November 2026, before the household's backup hour: when these tests arrange their data.
NOW = datetime(2026, 11, 27, 10, 0, tzinfo=UTC)
#: `OPS-S17`: 03:00 on 28 November where the household is, which is 08:00 UTC in November.
THE_BACKUP_HOUR = datetime(2026, 11, 28, 8, 0, tzinfo=UTC)
#: A row of the household's own, which is what makes the dump provably this database's.
A_DESCRIPTION = "Northfield Coffee"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant a backup is taken at, which is the manifest's own time (`OPS-R17`)."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The API process's app, which is how these tests arrange a household and a connection."""
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


@pytest.fixture
def backups(tmp_path: Path) -> Path:
    """Where a backup lands (`OPS-R17`, D26): a directory of this test's own.

    Nothing else writes here, so what a test reads back is exactly what its own backup wrote. The
    directory is deliberately not made: the destination is the *setting's*, and creating it when it
    is missing is the adapter's business rather than an operator's.
    """
    return tmp_path / "backups"


@pytest.fixture
def environment(backups: Path, database: TestDatabase, monkeypatch: pytest.MonkeyPatch) -> None:
    """The settings the command reads: this file's database, and where a backup goes (`OPS-R02`)."""
    granted = environment_with(DATABASE_URL=database.url, BACKUP_DIR=str(backups))
    for name, value in granted.items():
        monkeypatch.setenv(name, value)


async def a_backup_taken_by_the_command(clock: FixedClock) -> int:
    """`OPS-R18`: the command an operator runs, off the test's own event loop."""
    return await anyio.to_thread.run_sync(functools.partial(cli.main, ["backup"], clock=clock))


def the_two_files_of(backups: Path) -> tuple[Path, Path]:
    """The dump and the manifest of the one backup in `backups`, named as the writer names them."""
    written = sorted(entry.name for entry in backups.iterdir())
    assert len(written) == 2, f"a backup is a dump and a manifest, and this is {written}"
    dump, manifest = written
    assert dump.endswith(".dump"), f"the first file of a backup is not its dump: {dump}"
    assert manifest.endswith(".manifest.json"), f"the second is not its manifest: {manifest}"
    assert dump.removesuffix(".dump") == manifest.removesuffix(".manifest.json"), "two backups?"
    return backups / dump, backups / manifest


def the_outcome(outcomes: tuple[JobOutcome, ...], job: JobName) -> JobOutcome:
    """One job's answer out of a pass, which is how a test reads what happened to it (`OPS-R12`)."""
    found = [one for one in outcomes if one.job is job]
    assert len(found) == 1, f"the pass answered {len(found)} times for {job}"
    return found[0]


@pytest.mark.anyio
async def test_OPS_S14_the_command_writes_a_dump_and_a_manifest_that_matches_it(
    database: TestDatabase,
    app: ASGIApp,
    clock: FixedClock,
    environment: None,
    backups: Path,
) -> None:
    """`OPS-S14`, `OPS-R17`, `OPS-R18`: both files, the four facts, and the checksum is the dump's.

    The household really has data — an account and a transaction, made through the routes a member
    uses — because a dump of an empty database would pass a check that only counted files. The
    transaction's own description is what the dump is asked for: if the backup had captured the
    schema and nothing else, this is the assertion that would fail.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account = await accounts.create_account(sam, token=sam_token, name="Everyday Checking")
        assert account.status_code == 201, account.text
        made = await accounts.create_transaction(
            sam,
            token=sam_token,
            account_id=str(account.json()["account"]["id"]),
            description=A_DESCRIPTION,
        )
        assert made.status_code == 201, made.text

    assert await a_backup_taken_by_the_command(clock) == cli.DONE

    dump_path, manifest_path = the_two_files_of(backups)
    dump = dump_path.read_bytes()
    manifest = TheManifest.from_json(manifest_path.read_text(encoding="utf-8"))

    assert manifest.sha256 == hashlib.sha256(dump).hexdigest()
    assert manifest.taken_at == clock.now()
    assert manifest.schema_revision == expected_revision()
    assert manifest.spendle_version == the_version_of_spendle()
    assert A_DESCRIPTION.encode() in dump, "the dump does not hold the household's own rows"
    assert b"public.households" in dump, "the dump names no table of the schema"


@pytest.mark.anyio
async def test_OPS_S16_a_backup_holds_the_credential_encrypted_and_the_key_nowhere(
    database: TestDatabase,
    app: ASGIApp,
    clock: FixedClock,
    environment: None,
    backups: Path,
) -> None:
    """`OPS-S16`, `OPS-R20`: what a backup holds of a connection, and what it does not.

    Three facts about one file, and the middle one is the point: the ciphertext is in the backup —
    the connection's row is part of the database — the Access URL is not, and the key that would
    open it is not either. So a backup is not a way to read a credential, and a copy of it that left
    the machine would carry nothing that could be turned back into one (`SYN-R09`, `SYN-R11`).
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await sync.a_claimed_connection(sam, token=sam_token, bank=bank)
        access_url = bank.access_url
    row = await sync.connection_row(database, connection_id)
    assert row is not None, "the connection this test claimed is not in the database"
    stored = str(row["encrypted_access_url"])

    assert await a_backup_taken_by_the_command(clock) == cli.DONE

    dump_path, _ = the_two_files_of(backups)
    dump = dump_path.read_bytes()
    key = api.settings_for(database, BACKUP_DIR=str(backups)).encryption_key_text

    assert stored.encode() in dump, "the credential's encrypted form is not in the backup"
    assert access_url.encode() not in dump, "the Access URL is in the backup in the clear"
    assert connection_id.encode() in dump, "the connection's own row is not in the backup"
    assert key.encode() not in dump, "the key the credential is encrypted with is in the backup"


@pytest.mark.anyio
async def test_OPS_S17_a_destination_that_cannot_be_written_is_recorded_and_deletes_nothing(
    database: TestDatabase,
    app: ASGIApp,
    clock: FixedClock,
    backups: Path,
) -> None:
    """`OPS-S17`, `OPS-R22`: the failed run, and the fourteen backups that are still there.

    Fourteen backups are arranged, which is one short of the fifteen that would have retention
    delete the oldest: so if the failed pass deleted anything at all, this test finds thirteen. The
    destination is a directory the process may not write to, which is `OPS-S17`'s own premise, and
    the pass runs at the household's backup hour — 03:00 where the household is — where the backup
    and the retention pass are the only two jobs owed.
    """
    refused = backups / "not-writable"
    directory = TheBackupsInADirectory(refused)
    written = await the_backups_ending_at(directory, count=KEEPING, at=NOW)
    # The household the pass schedules for, set up through the route every test in this file uses.
    async with api.signed_in(app):
        pass
    refused.chmod(0o500)
    try:
        clock.set(THE_BACKUP_HOUR)
        outcomes = await jobs.a_pass(database, clock=clock, backup_dir=refused)
    finally:
        refused.chmod(0o700)

    failed = the_outcome(outcomes, JobName.BACKUP).run
    assert failed is not None, "the backup job did not run at all"
    assert failed.failure is not None, "a backup that could not be written was recorded as a run"
    assert failed.failure.startswith("TheBackupCouldNotBeWritten: ")
    assert str(refused) in failed.failure, "the refusal does not say where the backup was going"
    kept = the_outcome(outcomes, JobName.RETENTION).run
    assert kept is not None
    assert kept.failure is None, "the retention pass failed because the backup did"
    assert sorted(entry.name for entry in refused.iterdir()) == sorted(
        f"{one.name}{ending}" for one in written for ending in (".dump", ".manifest.json")
    )
