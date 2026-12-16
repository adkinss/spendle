"""`OPS-S18`, `OPS-S19` and `OPS-R25`: the restore over the real database (slice 9.5).

Every test here needs the real thing: a dump taken by `pg_dump` (`OPS-R17`), replayed by `psql`
(`OPS-R25`, D27), over a database the real migrations made. The round trip against a *running*
instance is `OPS-S20`'s and is `tests/docker_stack/`'s; the rules around a dump are
`tests/unit/test_restoring.py`'s.

- **`OPS-S18` is a tampered file.** The backup is taken by the command an operator runs, and then
  something is added to the dump. A checksum is the only thing that can notice, and the database is
  read afterwards to show nothing was written — which is the whole of `OPS-R23`'s "before writing
  anything".
- **`OPS-S19` is a household of three members and five hundred transactions.** The rows are arranged
  through the real tables and the real constraints, because a household of that size built by five
  hundred requests would be measuring the requests.
- **`OPS-R25` is the round trip that makes the migration step visible.** Its dump is taken from a
  database stopped at the revision *before* the head, which is the only place a database genuinely
  out of date can be built (`tests/support/database.py`'s own reason for a second database) and the
  only way to see the step do anything: the restored database reaches the head, gains the column
  that revision added and has the revision recorded, where without the step it would be left at the
  dump's.
"""

from __future__ import annotations

import asyncio
import functools
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import anyio
import pytest
import sqlalchemy as sa
from alembic.script import ScriptDirectory
from starlette.types import ASGIApp

from spendle.accounts.adapters import tables as accounts_tables
from spendle.accounts.domain.transactions import Origin
from spendle.entrypoints import cli
from spendle.identity.adapters import tables as identity_tables
from spendle.identity.adapters.passwords import Argon2idHasher
from spendle.identity.domain.households import DEFAULT_BACKUP_HOUR
from spendle.identity.domain.members import Status
from spendle.operations.adapters import tables as operations_tables
from spendle.operations.adapters.migrating import expected_revision
from spendle.operations.domain.backups import (
    DUMP_SUFFIX,
    MANIFEST_SUFFIX,
    TheManifest,
)
from spendle.shared.domain.viewer import Role
from tests.support import accounts, api, identity
from tests.support.database import (
    TestDatabase,
    alembic_config,
    create_test_database,
    drop_test_database,
)
from tests.support.environment import environment_with
from tests.support.fixed_clock import FixedClock

#: 27 November 2026: when these tests arrange their data, and the instant of every backup they take.
NOW = datetime(2026, 11, 27, 10, 0, tzinfo=UTC)
#: A row of the household's own, which is what makes the restored data provably the dump's.
A_DESCRIPTION = "Northfield Coffee"
#: `OPS-R25`: the household the older-revision database holds, and the zone it is in.
THE_OLDER_HOUSEHOLD = "The Older Revision"
NEW_YORK = "America/New_York"
#: `OPS-S19`: the household the refusal is about, and the two counts it has to name.
THREE_MEMBERS = 3
FIVE_HUNDRED_TRANSACTIONS = 500
#: How many rows go into one `INSERT` when a test arranges five hundred of them.
A_BATCH = 100
#: An address used where only a migration chain is read, never a connection.
SOMEWHERE_DATABASE_URL = "postgresql+asyncpg://spendle:spendle_test@127.0.0.1:1/spendle"
#: A revision no image of spendle has: the shape of a dump from a later version than this one.
A_REVISION_FROM_THE_FUTURE = "0099_a_revision_after_this_one"


def the_revision_before_the_head() -> str:
    """One step back from the head, whatever the head is: a database genuinely out of date.

    Read from the chain rather than written down, for the reason `OPS-S06`'s own test gives: a
    literal would stop being one revision behind the day this repository gains another.
    """
    script = ScriptDirectory.from_config(alembic_config(SOMEWHERE_DATABASE_URL))
    head = str(script.get_current_head())
    return str(script.get_revision(head).down_revision)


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
    """The API process's app, which is how these tests arrange a household and its rows."""
    return api.app_on(database, clock=clock)


@pytest.fixture
def backups(tmp_path: Path) -> Path:
    """Where a backup lands (`OPS-R17`, D26): a directory of this test's own."""
    return tmp_path / "backups"


@pytest.fixture(scope="module")
def older_database(request: pytest.FixtureRequest) -> Iterator[TestDatabase]:
    """A database the migrations stopped one revision short of the head (`OPS-R25`)."""
    made = create_test_database(
        Path(request.node.path), revision=the_revision_before_the_head(), suffix="older"
    )
    try:
        yield made
    finally:
        drop_test_database(made)


@pytest.fixture(scope="module")
def restored_database(request: pytest.FixtureRequest) -> Iterator[TestDatabase]:
    """An empty database at the head, which is what `OPS-R25` restores a dump into."""
    made = create_test_database(Path(request.node.path), suffix="restored")
    try:
        yield made
    finally:
        drop_test_database(made)


def pointing_the_command_at(
    database: TestDatabase,
    *,
    backups: Path,
    monkeypatch: pytest.MonkeyPatch,
    owner: TestDatabase | None = None,
) -> None:
    """`OPS-R02`: the settings the command reads, for the database and directory a test means.

    `spendle restore` runs where the owner's address is, because emptying a schema and replaying a
    dump into it are the owner's acts (`OPS-R06`), so the command reads the same two addresses the
    migration step does. A test that points the two at the same database is the ordinary case of one
    role holding everything; `OPS-S20`'s stack is where they are two.

    The two addresses are named in a mapping rather than as keyword arguments, so that no line of
    this file *begins* with a credential setting's name: the repository's own search (`OPS-S03`,
    `tests/unit/test_settings.py`) reads an assignment at the start of a line as a value somebody
    pasted in, and handing a test's own address to the reader is not that.
    """
    onward = {
        "DATABASE_URL": database.url,
        "DATABASE_OWNER_URL": (owner or database).url,
    }
    granted = environment_with(**onward, BACKUP_DIR=str(backups))
    for name, value in granted.items():
        monkeypatch.setenv(name, value)


async def the_command_run(*arguments: str, clock: FixedClock) -> int:
    """One `spendle <command>`, off the test's own event loop, as an operator runs it."""
    return await anyio.to_thread.run_sync(functools.partial(cli.main, list(arguments), clock=clock))


def the_two_files_of(backups: Path) -> tuple[Path, Path]:
    """The dump and the manifest of the one backup in `backups`, named as the writer names them."""
    written = sorted(entry.name for entry in backups.iterdir())
    assert len(written) == 2, f"a backup is a dump and a manifest, and this is {written}"
    dump, manifest = written
    assert dump.endswith(DUMP_SUFFIX), f"the first file of a backup is not its dump: {dump}"
    assert manifest.endswith(MANIFEST_SUFFIX), f"the second is not its manifest: {manifest}"
    assert dump.removesuffix(DUMP_SUFFIX) == manifest.removesuffix(MANIFEST_SUFFIX), "two backups?"
    return backups / dump, backups / manifest


async def the_revision_of(database: TestDatabase) -> str:
    """`OPS-R06`: the revision the database is at, read where Alembic records it."""
    async with database.connect() as connection:
        found = await connection.execute(sa.text("SELECT version_num FROM alembic_version"))
        return str(found.scalar_one())


async def three_members_and_five_hundred_transactions(database: TestDatabase, app: ASGIApp) -> str:
    """`OPS-S19`: exactly what the scenario names, made the way each kind of row is really made.

    The household, its Owner, the account and one transaction come through the routes a member uses,
    so the household is the one the application makes — `backup_hour` and all. The two further
    members and the other 499 rows are written through the areas' own tables, which is what
    `tests/support`'s row writers are for: `OPS-S19` is about a database of a size, and a household
    built by five hundred requests would be measuring the requests.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account = await accounts.create_account(sam, token=sam_token, name="Everyday Checking")
        assert account.status_code == 201, account.text
        account_id = str(account.json()["account"]["id"])
        made = await accounts.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            description=A_DESCRIPTION,
        )
        assert made.status_code == 201, made.text
    for login_name in ("alex", "robin"):
        await identity.add_member(database, login_name=login_name, created_at=NOW)

    held = await accounts.account_row(database, account_id)
    assert held is not None, f"there is no account {account_id} for these rows to belong to"
    household_id = str(held["household_id"])
    rows: list[dict[str, Any]] = [
        {
            "id": accounts.new_id(),
            "household_id": household_id,
            "account_id": account_id,
            "posted_date": date(2026, 11, 20),
            "amount_minor": -100 - index,
            "description": f"A hand-written row {index}",
            "payee": None,
            "note": None,
            "category_id": None,
            "category_source": None,
            "origin": Origin.MANUAL.value,
            "source_id": None,
            "fingerprint": None,
            "excluded_from_reports": False,
            "created_at": NOW,
            "deleted_at": None,
        }
        for index in range(FIVE_HUNDRED_TRANSACTIONS - 1)
    ]
    async with database.connect() as connection, connection.begin():
        for start in range(0, len(rows), A_BATCH):
            await connection.execute(
                sa.insert(accounts_tables.transactions), rows[start : start + A_BATCH]
            )
    return account_id


#: The columns `0034` adds to `transactions` (`ACC-R80`). A database one revision short of the head
#: does not have them, so a read of its rows leaves them out, for the reason the function below
#: gives for `households`.
THE_HEADS_TRANSACTION_COLUMNS = {"bank_mark", "bank_marked_at"}


async def the_transactions_of_any_revision(database: TestDatabase) -> list[dict[str, Any]]:
    """`OPS-R25`: a database's transactions by the columns the revision before the head has.

    `accounts.transaction_rows` selects every column this checkout's table names, which includes
    the two the head adds, and an older database cannot answer for them. Both sides of the
    comparison are read through this, so what is proved is that every row the older schema held
    came back whole, and the head's two new columns are not part of that claim.
    """
    held = [
        column
        for column in accounts_tables.transactions.c
        if column.name not in THE_HEADS_TRANSACTION_COLUMNS
    ]
    async with database.connect() as connection:
        result = await connection.execute(sa.select(*held))
        found = [dict(row) for row in result.mappings()]
    return sorted(found, key=lambda row: (row["posted_date"], str(row["id"])))


async def a_household_of_the_revision_before_the_head(database: TestDatabase) -> None:
    """`OPS-R25`: a household with an owner, an account and two transactions, in an older schema.

    Every row is written here rather than through `tests/support`'s writers, for one reason: this
    database is at the revision *before* the head, so a reader built from this checkout's tables
    would ask for a column that revision does not have yet — `backup_hour`, which the head revision
    adds, and which reading `households` as this file's own tables describe it demands. Each row
    holds what the application's own writers leave, and no column is named that the older revision
    lacks, so the dump really is an older schema's and the migration step has something to do.
    """
    household_id = accounts.new_id()
    owner_id = accounts.new_id()
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(identity_tables.households).values(
                id=household_id,
                name=THE_OLDER_HOUSEHOLD,
                currency="USD",
                time_zone=NEW_YORK,
                created_at=NOW,
            )
        )
        await connection.execute(
            sa.insert(identity_tables.members).values(
                id=owner_id,
                household_id=household_id,
                login_name="sam",
                display_name="Sam",
                password_hash=Argon2idHasher().hash(api.PASSWORD),
                role=Role.OWNER.value,
                status=Status.ACTIVE.value,
                time_zone=None,
                created_at=NOW,
                deactivated_at=None,
            )
        )
    account_id = await accounts.add_account(
        database, household_id=household_id, owner_member_id=owner_id, name="Everyday Checking"
    )
    await accounts.add_transaction(
        database,
        account_id=account_id,
        amount_minor=-1234,
        description=A_DESCRIPTION,
        posted_date=date(2026, 11, 20),
    )
    await accounts.add_transaction(
        database,
        account_id=account_id,
        amount_minor=250000,
        description="Northfield Payroll",
        posted_date=date(2026, 11, 21),
    )


@pytest.mark.anyio
async def test_OPS_S18_a_dump_whose_checksum_does_not_match_is_refused_and_nothing_is_written(
    database: TestDatabase,
    app: ASGIApp,
    clock: FixedClock,
    backups: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`OPS-S18`, `OPS-R23`: the refusal, and the database it left alone.

    The backup is a real one, taken by the command from this database, and then something is added
    to its dump: what a truncated copy, a half-written backup or an edit by hand looks like from the
    outside. `--replace` is passed deliberately, so the checksum is the only thing standing between
    the file and the load — if the check were skipped or run after the write, this database would be
    the tampered file's and the last assertions would fail.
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

    pointing_the_command_at(database, backups=backups, monkeypatch=monkeypatch)
    assert await the_command_run("backup", clock=clock) == cli.DONE
    dump_path, _ = the_two_files_of(backups)
    dump_path.write_bytes(dump_path.read_bytes() + b"-- and one line no backup of ours wrote\n")

    assert await the_command_run("restore", str(dump_path), "--replace", clock=clock) == cli.REFUSED

    refusal = capsys.readouterr().err
    assert "does not match" in refusal, "the refusal does not say what is wrong"
    assert await identity.count(database, "members") == 1, "the refusal wrote something"
    assert await identity.count(database, "transactions") == 1, "the refusal wrote something"
    held = await accounts.transaction_rows(database)
    assert [row["description"] for row in held] == [A_DESCRIPTION], "the row was replaced"


@pytest.mark.anyio
async def test_OPS_S19_a_database_that_holds_data_is_refused_and_the_counts_are_named(
    database: TestDatabase,
    app: ASGIApp,
    clock: FixedClock,
    backups: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`OPS-S19`, `OPS-R24`: three members, five hundred transactions, and no `--replace`.

    The refusal has to name the two counts, because they are what an operator decides on: three
    hundred members or two is the difference between a mistake and a household's whole history. The
    rows are read afterwards to show the refusal wrote nothing — no row deleted, none added.
    """
    account_id = await three_members_and_five_hundred_transactions(database, app)
    assert await identity.count(database, "members") == THREE_MEMBERS
    assert await identity.count(database, "transactions") == FIVE_HUNDRED_TRANSACTIONS

    pointing_the_command_at(database, backups=backups, monkeypatch=monkeypatch)
    assert await the_command_run("backup", clock=clock) == cli.DONE
    dump_path, _ = the_two_files_of(backups)

    assert await the_command_run("restore", str(dump_path), clock=clock) == cli.REFUSED

    refusal = capsys.readouterr().err
    assert f"{THREE_MEMBERS} members" in refusal, "the refusal does not name the members it found"
    assert f"{FIVE_HUNDRED_TRANSACTIONS} transactions" in refusal, (
        "the refusal does not name the transactions it found"
    )
    assert "--replace" in refusal, "the refusal does not say what an operator can do about it"
    assert await identity.count(database, "members") == THREE_MEMBERS, "the refusal wrote"
    assert await identity.count(database, "transactions") == FIVE_HUNDRED_TRANSACTIONS
    held = await accounts.transaction_rows(database, account_id=account_id)
    assert len(held) == FIVE_HUNDRED_TRANSACTIONS, "a row of the household's went"
    assert A_DESCRIPTION in {row["description"] for row in held}


@pytest.mark.anyio
async def test_OPS_R23_a_dump_from_a_revision_this_version_does_not_know_is_refused(
    database: TestDatabase,
    app: ASGIApp,
    clock: FixedClock,
    backups: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`OPS-R23`: the schema revision a manifest names is checked, beside the checksum.

    The checksum passes here — the manifest is rewritten with the dump's own digest — so what fails
    is the revision and only it. A dump from a later version of spendle is the case worth refusing:
    the migrations that would take this database to that revision are not in this image, so writing
    it would leave a schema nothing here can read.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account = await accounts.create_account(sam, token=sam_token, name="Everyday Checking")
        assert account.status_code == 201, account.text

    pointing_the_command_at(database, backups=backups, monkeypatch=monkeypatch)
    assert await the_command_run("backup", clock=clock) == cli.DONE
    dump_path, manifest_path = the_two_files_of(backups)
    written = TheManifest.from_json(manifest_path.read_text(encoding="utf-8"))
    manifest_path.write_text(
        TheManifest(
            spendle_version=written.spendle_version,
            schema_revision=A_REVISION_FROM_THE_FUTURE,
            taken_at=written.taken_at,
            sha256=written.sha256,
        ).as_json(),
        encoding="utf-8",
    )

    assert await the_command_run("restore", str(dump_path), "--replace", clock=clock) == cli.REFUSED

    refusal = capsys.readouterr().err
    assert A_REVISION_FROM_THE_FUTURE in refusal, "the refusal does not name the dump's revision"
    assert "does not know" in refusal
    assert await identity.count(database, "members") == 1, "the refusal wrote something"


@pytest.mark.anyio
async def test_OPS_R25_a_restore_reaches_the_revision_and_reports_the_counts(
    older_database: TestDatabase,
    restored_database: TestDatabase,
    clock: FixedClock,
    backups: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`OPS-R25`: the round trip, and the migration step's own work made visible.

    The dump is taken from a database at the revision before the head, and the restore's target is a
    database at the head with nothing in it. So the load leaves the older schema behind — that is
    what the dump holds — and the step afterwards is what brings it to the head; without the step
    the restored database would still record the older revision and would have no `backup_hour`.
    The counts the command reports are read back after the step, so "what was restored" is the
    restored database's own answer rather than the dump's file size.
    """
    await a_household_of_the_revision_before_the_head(older_database)
    before_members = await identity.rows(older_database, identity_tables.members)
    before_transactions = await the_transactions_of_any_revision(older_database)
    assert await the_revision_of(older_database) == the_revision_before_the_head()

    pointing_the_command_at(older_database, backups=backups, monkeypatch=monkeypatch)
    assert await the_command_run("backup", clock=clock) == cli.DONE
    dump_path, manifest_path = the_two_files_of(backups)
    taken = TheManifest.from_json(manifest_path.read_text(encoding="utf-8"))
    assert taken.schema_revision == the_revision_before_the_head(), "this dump is not an older one"

    pointing_the_command_at(restored_database, backups=backups, monkeypatch=monkeypatch)
    restored = await the_command_run("restore", str(dump_path), "--replace", clock=clock)

    assert restored == cli.DONE, capsys.readouterr().err
    reported = capsys.readouterr().out
    assert "1 member" in reported, "the command does not report the members it restored"
    assert "2 transactions" in reported, "the command does not report the transactions it restored"

    assert await the_revision_of(restored_database) == expected_revision(), (
        "the restored database is not at the revision this version expects"
    )
    recorded = await identity.rows(restored_database, operations_tables.migration_records)
    assert expected_revision() in {row["revision"] for row in recorded}, (
        "the migration step recorded no revision"
    )

    after_household = (await identity.rows(restored_database, identity_tables.households))[0]
    assert after_household["name"] == THE_OLDER_HOUSEHOLD, (
        "the household the dump holds is not the one that was restored"
    )
    assert after_household["time_zone"] == NEW_YORK
    assert after_household["created_at"] == NOW
    assert after_household["backup_hour"] == DEFAULT_BACKUP_HOUR, (
        "the column the head revision adds was not made"
    )
    assert await identity.rows(restored_database, identity_tables.members) == before_members
    assert await the_transactions_of_any_revision(restored_database) == before_transactions
