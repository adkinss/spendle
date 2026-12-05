"""`OPS-S01`: a clean checkout comes up with one command (slice 9.1).

The scenario is about the outside of the instance — a clean checkout, a running Docker, one
documented command — so nothing smaller than the real stack can hold it. This module runs the
command the runbook names, `docker compose --profile app up -d`, against the repository itself, in a
Compose project of its own, and then asks the instance the question the scenario asks: does it
answer on the loopback address with the setup page?

**Why the timeout on this module is not the suite's sixty seconds.** `pytest-timeout` allows a test
sixty seconds (`backend/pyproject.toml`), which is the right limit for a test and the wrong one for
building two images and starting five containers. The limit here is raised for that reason and said
out loud, not to let a wait pass: the build is minutes of real work the first time and cached
afterwards, and a hang still ends the run, because every `docker compose` call here carries its own
timeout as well.

**What it proves, and what it does not.** It proves that the stack the repository describes comes up
and serves the setup page: the migration step ran (the page reads the schema), the application role
exists and may read it (the API connects as it), and the reverse proxy serves the API on the one
published port. It does not prove what `tests/unit/test_compose.py` holds at the file level — that
every image is pinned and every service is given the settings it reads — because that is a fact
about the files rather than about a running stack.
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
PROJECT = "spendle-ops-the-one-command"
#: The web service's image, named the way Compose names a built one: `<project>-<service>`.
WEB_IMAGE = f"{PROJECT}-web"
#: `OPS-S01`: the page a browser is met with on a clean checkout.
SETUP_PATH = "/api/setup"
#: How long one Compose call may take: the build is the slow one, and it happens once per run.
BUILD_TIMEOUT = 1500
COMMAND_TIMEOUT = 300


def a_free_port() -> int:
    """A port nothing is listening on, asked of the operating system and given straight back."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


@dataclass(frozen=True)
class Instance:
    """A stack of this module's own, and the facts a test needs about it."""

    port: int
    env_file: Path

    def compose(
        self, *arguments: str, timeout: int = COMMAND_TIMEOUT
    ) -> subprocess.CompletedProcess[str]:
        """One `docker compose` call against this project, with its output captured.

        The `app` profile is always on: without it Compose configures nothing but the test database,
        and a question about the instance would be answered about an empty file.
        """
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
                "--profile",
                "app",
                *arguments,
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def from_the_host(self, path: str) -> subprocess.CompletedProcess[str]:
        """One request to the published port, made from the host's own network namespace.

        These tests run inside a container, so `127.0.0.1` there is *that* container's loopback,
        and the published port is on the host's — which is the whole of `OPS-R04`. So the request is
        by a throwaway container on the host's network, which is the same request a browser on that
        machine makes, and each hop of it is the real one: the published port, nginx, and the API
        behind nginx. The image is the one the stack just built, so nothing else is pulled for it.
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
                WEB_IMAGE,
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
    """The whole instance, up, from the one documented command (`OPS-R01`, `OPS-S01`).

    The environment is `.env.example` — the dummies a clean checkout has (`OPS-R03`) — with the
    published port moved off 8080, so this stack cannot collide with a developer's own instance.
    The images are built because a clean checkout has none, and the stack is torn down with its
    volumes, so a run leaves nothing behind.
    """
    port = a_free_port()
    env_file = tmp_path_factory.mktemp("ops") / "the-one-command.env"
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


def test_OPS_S01_the_one_command_answers_with_the_setup_page_on_the_loopback_address(
    instance: Instance,
) -> None:
    """`OPS-S01`: the setup page answers, which is the schema, the role and the proxy together.

    The page is asked for through the published port, so this is the path a browser takes: nginx
    serves it and proxies the API. It cannot answer unless the migration step ran and the role the
    application connects as may read the household table — the two things this slice built — so one
    answer is the whole of the chain.
    """
    answered = instance.from_the_host(SETUP_PATH)

    assert answered.returncode == 0, answered.stderr
    page = json.loads(answered.stdout)
    assert page["open"] is True, "a clean checkout's setup page is open"
    assert page["currency"] == "USD"
    assert page["csrf_token"], "the page hands out the token its submission must carry"


def test_OPS_S01_the_only_published_port_is_on_the_loopback_address(instance: Instance) -> None:
    """`OPS-R04`, `OPS-S01`: what the instance publishes is reachable from this machine only.

    `docker compose config` is asked rather than the socket, because the question is what the stack
    publishes, and the answer is the same one Compose acted on.
    """
    shown = instance.compose("config", "--format", "json")
    assert shown.returncode == 0, shown.stderr
    services = json.loads(shown.stdout)["services"]

    # A service that publishes nothing has no `ports` at all in this answer, which is the common
    # case: the API, the worker, the migration step and the database are all reached over the
    # Compose network and published nowhere.
    published = [
        (name, one) for name, details in services.items() for one in details.get("ports", [])
    ]
    assert published, "nothing is published at all, so there is nothing to reach"
    for service, mapping in published:
        assert mapping["host_ip"] in ("127.0.0.1", "::1"), (
            f"{service} publishes {mapping} beyond the loopback address"
        )
