"""`OPS-S20`, `OPS-R26`: the backup and restore round trip, against the real stack (slice 9.5).

`OPS-R26` asks for the round trip "against the real Docker setup" and this is it: the whole instance
up from the one documented command, a household made through the published port the way a browser
makes one, a backup taken by the command in the worker's container, and the restore run in the
migration step's container over the same database. Then the rows are compared.

**Why a digest of every table rather than a count.** `OPS-S20` says the members, accounts,
transactions, bills and insights "match the original row for row", and a count would pass for a
database whose rows had been shuffled or whose columns had gone. So each table is hashed *inside*
PostgreSQL, over its rows as text and in order, before and after: equal digests are the same rows,
the same values, in the same order. The household's own transaction is asserted by name as well, so
a failure says what went missing rather than only that something did.

**Bills and insights are empty in this stack, and that is a fact about it.** Nothing feeds them
without an aggregator: the fake bank of `003` section 4 is a fixture of the integration tests, not a
service of this stack, so no sync runs here and no bill is ever proposed. Those two tables are still
compared, as the empty tables they are — there is simply nothing in them that could differ.

**The instance is restarted after the restore, and the runbook says so too.** The restore empties
the schema under a running process, so the API's pooled connections are looking at tables that were
dropped and made again; a deployment restores with the instance stopped, and this is the shortest
faithful version of that. `readyz` afterwards is the end of the round trip: it answers only if the
restored schema is the revision the image expects (`OPS-R09`, `OPS-R25`).
"""

from __future__ import annotations

import json
import socket
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from tests.support.environment import REPO_ROOT, example_environment

pytestmark = [pytest.mark.docker_stack, pytest.mark.timeout(1800)]

COMPOSE = REPO_ROOT / "docker-compose.yml"
#: A project name of its own, so this stack cannot meet a developer's own one.
PROJECT = "spendle-ops-the-round-trip"
#: The two images this test drives commands in: the application's own (which has the command line
#: and `httpx`), and the web server's (which has `curl`, as `OPS-S01`'s test uses).
API_IMAGE = f"{PROJECT}-api"
#: `OPS-S20`: the tables whose rows have to match, which are the ones the scenario names.
TABLES = ("households", "members", "accounts", "transactions", "bills", "insights")
#: The household's own row, which is what the digests are there to be about.
A_DESCRIPTION = "Northfield Coffee"
#: The login name and password of the household this test makes (`tests/support/api.py`'s own).
LOGIN_NAME = "sam"
PASSWORD = "a-long-enough-passphrase"
#: How long one Compose call may take: the build is the slow one, and it happens once per run.
BUILD_TIMEOUT = 1500
COMMAND_TIMEOUT = 300
#: The digest of one table's rows: equal digests are the same rows, in the same order (`OPS-S20`).
#: The rows are rendered by PostgreSQL itself, so nothing of ours decides what "the same row" means.
DIGEST_OF = (
    "SELECT md5(coalesce(string_agg(x::text, chr(10) ORDER BY x::text), ''))"
    " FROM (SELECT * FROM public.{table}) x"
)
#: The household's own act, driven through the port the browser uses: setup, sign-in, then the rows.
THE_HOUSEHOLD = """
import json
import httpx

with httpx.Client(base_url="http://127.0.0.1:{port}", timeout=30) as browser:
    page = browser.get("/api/setup").json()
    made = browser.post(
        "/api/setup",
        json={{
            "household_name": "The Smiths",
            "time_zone": "America/New_York",
            "login_name": "{login}",
            "display_name": "Sam",
            "password": "{password}",
        }},
        headers={{"X-CSRF-Token": page["csrf_token"]}},
    )
    made.raise_for_status()
    granted = browser.post(
        "/api/sign-in", json={{"login_name": "{login}", "password": "{password}"}}
    )
    granted.raise_for_status()
    token = granted.json()["csrf_token"]
    account = browser.post(
        "/api/accounts",
        json={{"name": "Everyday Checking", "type": "CHECKING", "opening_balance": "100.00"}},
        headers={{"X-CSRF-Token": token}},
    )
    account.raise_for_status()
    account_id = account.json()["account"]["id"]
    written = browser.post(
        "/api/accounts/" + account_id + "/transactions",
        json={{
            "posted_date": "2026-11-20",
            "amount": "-12.34",
            "description": "{description}",
        }},
        headers={{"X-CSRF-Token": token}},
    )
    written.raise_for_status()
    print(json.dumps({{"account": account_id}}))
"""


def a_free_port() -> int:
    """A port nothing is listening on, asked of the operating system and given straight back."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


@dataclass(frozen=True)
class Instance:
    """A stack of this module's own, and the four ways these tests reach into it."""

    port: int
    env_file: Path

    def compose(
        self, *arguments: str, timeout: int = COMMAND_TIMEOUT
    ) -> subprocess.CompletedProcess[str]:
        """One `docker compose` call against this project, with its output captured."""
        return subprocess.run(
            [
                "docker",
                "compose",
                "--project-name",
                PROJECT,
                "--project-directory",
                str(REPO_ROOT),
                "--env-file",
                str(self.env_file),
                "-f",
                str(COMPOSE),
                *arguments,
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def in_the_database(self, sql: str) -> str:
        """One statement in this stack's database, answered as text by `psql` itself."""
        asked = self.compose(
            "exec", "-T", "postgres", "psql", "-U", "spendle", "-d", "spendle", "-tAc", sql
        )
        assert asked.returncode == 0, f"{asked.stdout}\n{asked.stderr}"
        return asked.stdout.strip()

    def the_digest_of(self, table: str) -> str:
        """`OPS-S20`: one table's whole contents, hashed by the database rather than by a test."""
        return self.in_the_database(DIGEST_OF.format(table=table))

    def a_script_in_a_container(self, script: str) -> subprocess.CompletedProcess[str]:
        """One Python snippet in a throwaway container of the application's image, on the host net.

        The image is the one this stack built, so nothing is pulled for it, and it carries what the
        snippet needs: the application's own dependencies, `httpx` among them — which is how the
        household is made through the published port, the way a browser makes one.
        """
        return subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--network",
                "host",
                "--entrypoint",
                "python",
                API_IMAGE,
                "-c",
                script,
            ],
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT,
            check=False,
        )

    def a_household_through_the_port(self) -> dict[str, str]:
        """`OPS-S20`: the household, its account and one transaction, made by a client."""
        made = self.a_script_in_a_container(
            THE_HOUSEHOLD.format(
                port=self.port,
                login=LOGIN_NAME,
                password=PASSWORD,
                description=A_DESCRIPTION,
            )
        )
        assert made.returncode == 0, f"{made.stdout}\n{made.stderr}"
        household: dict[str, str] = json.loads(made.stdout.strip().splitlines()[-1])
        return household

    def from_the_host(self, path: str) -> subprocess.CompletedProcess[str]:
        """One request to the published port, made from the host's own network namespace.

        These tests run inside a container, so `127.0.0.1` there is *that* container's loopback and
        the published port is on the host's — the whole of `OPS-R04`, and the same reasoning
        `OPS-S01`'s test records.
        """
        return subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--network",
                "host",
                "--entrypoint",
                "curl",
                f"{PROJECT}-web",
                "-sS",
                f"http://127.0.0.1:{self.port}{path}",
            ],
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT,
            check=False,
        )


@pytest.fixture(scope="module")
def instance(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Instance]:
    """The whole instance, up, from the one documented command (`OPS-R01`).

    The environment is `.env.example` — the dummies a clean checkout has (`OPS-R03`) — with the
    published port moved off 8080, so this stack cannot collide with a developer's own. It is torn
    down with its volumes, so a run leaves nothing behind.
    """
    port = a_free_port()
    env_file = tmp_path_factory.mktemp("ops") / "the-round-trip.env"
    environment = {**example_environment(), "APP_PORT": str(port)}
    env_file.write_text(
        "".join(f"{name}={value}\n" for name, value in environment.items()), encoding="utf-8"
    )
    up = Instance(port=port, env_file=env_file)

    started = up.compose("--profile", "app", "up", "-d", "--build", "--wait", timeout=BUILD_TIMEOUT)
    if started.returncode != 0:
        logs = up.compose("logs", "--no-color", "--tail", "40").stdout
        up.compose("--profile", "app", "down", "-v", "--remove-orphans")
        pytest.fail(f"the instance did not come up:\n{started.stdout}\n{started.stderr}\n{logs}")

    try:
        yield up
    finally:
        up.compose("--profile", "app", "down", "-v", "--remove-orphans")


def the_backup_the_worker_takes(instance: Instance) -> str:
    """`OPS-R18`: the backup, by the command an operator runs in the worker's container."""
    made = instance.compose("exec", "-T", "worker", "spendle", "backup")
    assert made.returncode == 0, f"{made.stdout}\n{made.stderr}"
    named = [line.strip() for line in made.stdout.splitlines() if line.strip().endswith(".dump")]
    assert len(named) == 1, f"the command named {named} rather than one dump"
    return f"/backups/{named[0]}"


def the_restore_an_operator_runs(
    instance: Instance, *, dump: str
) -> subprocess.CompletedProcess[str]:
    """`OPS-R25`: the restore, in the container the owner's address is in (`OPS-R06`).

    `migrate` is that container: it is the one service given `DATABASE_OWNER_URL`, and emptying a
    schema and replaying a dump into it are the owner's acts. It mounts the backups volume read-only
    for exactly this command.
    """
    return instance.compose(
        "--profile",
        "app",
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "migrate",
        "spendle",
        "restore",
        dump,
        "--replace",
    )


def test_OPS_S20_a_backup_of_a_household_restores_into_it_row_for_row(instance: Instance) -> None:
    """`OPS-S20`, `OPS-R25`, `OPS-R26`: the whole round trip, and the rows it is about.

    The order is what makes this a round trip rather than two unrelated facts: the household is made
    first, then its rows are hashed, then the worker takes the backup, then the restore is run over
    the same database with `--replace` — so the restored rows are the dump's, and the digest taken
    before the backup is the one they have to equal. The counts the command reports are asserted as
    well, because `OPS-R25` asks for them and a digest would say nothing about a report.

    The `/readyz` read is the last step, and it is the point of the migration step being run at
    all: it answers ok only if the schema the restore left is the revision this image expects
    (`OPS-R09`), which is what `OPS-R25`'s "so the restored data reaches the expected schema
    revision" means.
    """
    household = instance.a_household_through_the_port()
    assert household["account"], "the household's account was not made"
    assert instance.in_the_database("SELECT count(*) FROM public.members") == "1"
    assert instance.in_the_database("SELECT count(*) FROM public.transactions") == "1"
    assert (
        instance.in_the_database("SELECT description FROM public.transactions") == A_DESCRIPTION
    ), "the household's own row is not in the database this test backs up"
    before = {table: instance.the_digest_of(table) for table in TABLES}
    revision_before = instance.in_the_database("SELECT version_num FROM alembic_version")

    dump = the_backup_the_worker_takes(instance)

    restored = the_restore_an_operator_runs(instance, dump=dump)

    assert restored.returncode == 0, f"{restored.stdout}\n{restored.stderr}"
    assert "1 member" in restored.stdout, "the command does not report the members it restored"
    assert "1 transaction" in restored.stdout, "the command does not report what it restored"

    # The instance is restarted, as a deployment restoring with the instance up would be (`OPS-R26`)
    assert instance.compose("--profile", "app", "restart", "api", "worker").returncode == 0
    assert instance.compose("--profile", "app", "up", "-d", "--wait").returncode == 0
    answered = instance.from_the_host("/readyz")
    assert answered.returncode == 0, answered.stderr
    ready = json.loads(answered.stdout)
    assert ready["status"] == "ok", f"the restored instance is not ready: {ready}"

    after = {table: instance.the_digest_of(table) for table in TABLES}
    assert after == before, "the rows the scenario names are not the ones that were restored"
    assert instance.in_the_database("SELECT description FROM public.transactions") == A_DESCRIPTION
    assert instance.in_the_database("SELECT version_num FROM alembic_version") == revision_before
