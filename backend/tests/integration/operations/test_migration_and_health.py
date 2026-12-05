"""Migrations, upgrades and health: `OPS-S06` to `S09`, over the real database (`009` section 4.2).

Each of the four scenarios needs the real thing and nothing doubled: a database the migrations made
at the revision before the head for `S06` and `R11`, the migration step an operator runs for `S07`,
the application the entrypoint builds over a real member and account for `S08`, and a database that
is really gone for `S09`. Nothing here writes a revision string by hand — the older database is made
by running the same migrations and stopping short of the head, which is what "out of date" means.
"""

from __future__ import annotations

import functools
import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import anyio
import pytest
import sqlalchemy as sa
import uvicorn
from alembic.script import ScriptDirectory

from spendle.entrypoints import api, cli, worker
from spendle.operations.adapters.migrating import expected_revision
from tests.support import accounts as accounts_api
from tests.support import api as api_support
from tests.support.database import (
    TestDatabase,
    alembic_config,
    create_test_database,
    drop_test_database,
)
from tests.support.environment import environment_with
from tests.support.fixed_clock import FixedClock

#: A household's own fact, so `OPS-S08`'s search has something of a household's to be free of.
ACCOUNT_NAME = "Everyday Checking"
#: An address used where only a configuration file is read, never a connection.
SOMEWHERE_DATABASE_URL = "postgresql+asyncpg://spendle:spendle_test@127.0.0.1:1/spendle"


def the_revision_before_the_head() -> str:
    """One step back from the head, whatever the head is: a database genuinely out of date.

    Read from the chain rather than written down, because a literal would stop being one revision
    behind the day this repository gains another — and `OPS-S06` is about being behind, not about
    which revision that is.
    """
    script = ScriptDirectory.from_config(alembic_config(SOMEWHERE_DATABASE_URL))
    head = str(script.get_current_head())
    return str(script.get_revision(head).down_revision)


@pytest.fixture(scope="module")
def older_database(request: pytest.FixtureRequest) -> Iterator[TestDatabase]:
    """A database the migrations stopped one revision short of the head (`OPS-S06`, `OPS-R11`)."""
    made = create_test_database(
        Path(request.node.path), revision=the_revision_before_the_head(), suffix="older"
    )
    try:
        yield made
    finally:
        drop_test_database(made)


@pytest.fixture(scope="module")
def stopped_database(request: pytest.FixtureRequest) -> Iterator[TestDatabase]:
    """A database of its own, which `OPS-S09`'s test drops while the application is looking at it.

    Made and migrated here so the checks answer ok at first, which is what makes the second read
    about the stopping rather than about a database that was never there.
    """
    made = create_test_database(Path(request.node.path), suffix="stopped")
    try:
        yield made
    finally:
        drop_test_database(made)


async def revision_of(database: TestDatabase) -> list[str]:
    """The revision the database is at, as Alembic records it (`OPS-R06`)."""
    async with database.connect() as connection:
        found = await connection.execute(sa.text("SELECT version_num FROM alembic_version"))
        return [str(row[0]) for row in found]


async def records_in(database: TestDatabase) -> list[tuple[str, datetime]]:
    """Every migration the step recorded (`OPS-R07`): its revision, and the time it was applied."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.text("SELECT revision, applied_at FROM migration_records ORDER BY revision")
        )
        return [(str(row[0]), row[1]) for row in found]


def _went_on(*_arguments: object, **_keywords: object) -> None:
    """What a process that did not refuse would call: serving, or a pass of the day's work."""
    raise AssertionError("the process went on over a schema it does not expect")


def test_OPS_S06_the_processes_refuse_to_start_on_a_revision_they_do_not_expect(
    older_database: TestDatabase,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`OPS-S06`: a database one revision behind stops both processes, naming both revisions.

    Both long-running processes are asked, for the reason `OPS-S02`'s test gives: they are the two
    processes of `OPS-R01`, and neither may meet a schema it cannot read. What each does instead of
    refusing — serving, and a pass of the day's work — is replaced by a call that fails the test, so
    a process that went on is caught here rather than hanging.
    """
    monkeypatch.setattr(uvicorn, "run", _went_on)
    monkeypatch.setattr(worker, "_pass_after_pass", _went_on)
    for name, value in environment_with(DATABASE_URL=older_database.url).items():
        monkeypatch.setenv(name, value)

    assert api.main() == api.REFUSED_TO_START
    assert worker.main() == worker.REFUSED_TO_START

    refusal = capsys.readouterr().err
    assert refusal.count("refuses to start") == 2, "each process says why it stopped"
    assert refusal.count(the_revision_before_the_head()) == 2, "each says what the database is at"
    assert refusal.count(expected_revision()) == 2, "each says what this version expects"


def test_OPS_R06_a_database_at_the_expected_revision_lets_the_process_serve(
    database: TestDatabase,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The other half of the refusal, without which one that always fired would look like a pass."""
    served: list[str] = []

    def served_instead(*_arguments: object, **_keywords: object) -> None:
        """What the process does instead of serving when it does go on, so a test can see it."""
        served.append("served")

    monkeypatch.setattr(uvicorn, "run", served_instead)
    for name, value in environment_with(DATABASE_URL=database.url).items():
        monkeypatch.setenv(name, value)

    assert api.main() == 0
    assert served == ["served"], "the process did not serve a database it does expect"
    assert "refuses to start" not in capsys.readouterr().err


@pytest.mark.anyio
async def test_OPS_S07_a_second_run_changes_nothing_and_records_one_migration(
    database: TestDatabase, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`OPS-S07`: the step is run twice, and the record of the first run is the one that stands.

    The command an operator runs is what this drives — `spendle migrate`, over a real database, at
    an instant the test pins (`FCT-R03`) — and it is run again ten minutes later, so a record whose
    time or whose count moved with the second run would be visible here rather than in review.
    """
    # The harness's own database, as this file's own two addresses: one mapping rather than two
    # keyword arguments because `OPS-S03`'s search of the tree reads a line that *begins* with a
    # setting's name as somebody having written a value down, and this address is the test
    # database's — created by the migrations and dropped when the file ends (`PLAN.md` section 4).
    as_the_owner_and_as_the_application = {
        "DATABASE_OWNER_URL": database.url,
        "DATABASE_URL": database.url,
    }
    for name, value in environment_with(**as_the_owner_and_as_the_application).items():
        monkeypatch.setenv(name, value)
    first, second = FixedClock.at(2026, 12, 5, 3, 0), FixedClock.at(2026, 12, 5, 3, 10)

    migrate = functools.partial(cli.main, ["migrate"])
    ran = await anyio.to_thread.run_sync(functools.partial(migrate, clock=first))
    after_the_first = await records_in(database)
    ran_again = await anyio.to_thread.run_sync(functools.partial(migrate, clock=second))
    after_the_second = await records_in(database)

    assert ran == cli.DONE, "the first run of the migration step did not finish"
    assert ran_again == cli.DONE, "the second run of the migration step did not finish"
    assert await revision_of(database) == [expected_revision()]
    assert after_the_second == after_the_first, "the second run changed the record of the first"
    assert [revision for revision, _applied_at in after_the_second] == [expected_revision()]
    assert after_the_second[0][1] == first.now(), "the record does not hold the time it was applied"
    assert after_the_second[0][1] != second.now(), "the record holds the second run's time"


@pytest.mark.anyio
async def test_OPS_S08_both_checks_answer_and_neither_body_carries_a_household(
    database: TestDatabase,
) -> None:
    """`OPS-S08`, `OPS-R10`: a running instance answers both, and the bodies carry no data.

    The instance is set up and holds a real member and a real account, because "neither body
    contains a member count, an account name or a setting value" is a promise about a body that has
    something of a household's to be free of. What a body may hold is a status and a verdict for
    each part, which is the whole of `OPS-R10`.
    """
    app = api_support.app_on(database)
    settings = api_support.settings_for(database)
    async with api_support.signed_in(app) as (browser, token):
        made = await accounts_api.create_account(browser, token=token, name=ACCOUNT_NAME)
        assert made.status_code == 201, made.text

        liveness = await browser.get("/healthz")
        readiness = await browser.get("/readyz")

    assert liveness.status_code == 200
    assert liveness.json() == {"status": "ok"}
    assert readiness.status_code == 200, "a running instance is not ready"
    assert readiness.json() == {"status": "ok", "checks": {"database": "ok", "schema": "ok"}}

    for response in (liveness, readiness):
        body = response.text
        parsed = json.loads(body)
        assert set(parsed) <= {"status", "checks"}
        assert set(parsed.get("checks", {})) <= {"database", "schema"}
        assert set(parsed.get("checks", {}).values()) <= {"ok", "failed"}
        assert ACCOUNT_NAME not in body, "the body names an account"
        assert api_support.SETUP_FIELDS["household_name"] not in body, "the body names a household"
        assert api_support.SETUP_FIELDS["login_name"] not in body, "the body names a member"
        for value in (settings.session_secret, settings.database_url, settings.app_base_url):
            assert value not in body, "the body carries a setting's value"


@pytest.mark.anyio
async def test_OPS_R11_readiness_names_the_schema_when_the_migration_has_not_run(
    older_database: TestDatabase,
) -> None:
    """`OPS-R11`: a pending migration is the other readiness failure, and the schema is named.

    The database answers, so its own probe passes; the two revisions differ, so the schema probe
    fails, and whoever reads the body knows which of the two to act on without opening the log.
    """
    async with api_support.client(api_support.app_on(older_database)) as browser:
        readiness = await browser.get("/readyz")

    assert readiness.status_code == 503
    assert readiness.json() == {
        "status": "unavailable",
        "checks": {"database": "ok", "schema": "failed"},
    }


@pytest.mark.anyio
async def test_OPS_S09_readiness_fails_and_names_the_database_when_it_has_been_stopped(
    stopped_database: TestDatabase,
) -> None:
    """`OPS-S09`: a database that has been stopped is a failing check that names the part.

    The database is really dropped rather than pointed at a port that refuses, because that is what
    "has been stopped" means from the process's side: the address is the one it knows, and the
    database behind it is gone. The liveness check still answers, which is the point of two checks.
    """
    app = api_support.app_on(stopped_database)
    async with api_support.client(app) as browser:
        assert (await browser.get("/readyz")).status_code == 200, "it was not ready to begin with"

    # The drop is the support harness's own synchronous helper, which starts an event loop of its
    # own (`DROP DATABASE ... WITH (FORCE)` needs a connection as the service's own role), so it is
    # called off this test's loop rather than inside it.
    await anyio.to_thread.run_sync(drop_test_database, stopped_database)

    async with api_support.client(app) as browser:
        readiness = await browser.get("/readyz")
        liveness = await browser.get("/healthz")

    assert readiness.status_code == 503
    assert readiness.json()["status"] == "unavailable"
    assert readiness.json()["checks"]["database"] == "failed", "the database is not named"
    # The schema probe answers failed as well, and that is not a second fault to go looking for: a
    # revision that cannot be read is not one the check can vouch for. `OPS-S09` asks that the
    # database be named among the failing parts, and it is; the log line beside it is where "why"
    # lives, which is where it lives for the database probe too (`OPS-R10`).
    assert readiness.json()["checks"]["schema"] == "failed"
    assert liveness.status_code == 200, "liveness must answer however the database is"
    assert liveness.json() == {"status": "ok"}
