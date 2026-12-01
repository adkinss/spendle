"""The stack's own configuration: `OPS-R01`, `OPS-R02` and `SYN-R21` (slice 3.8).

A container is given its settings by `docker-compose.yml` and by nothing else. Compose reads `.env`
for interpolation — which is what fills the values in — but it passes into a container only what the
service declares, so a service that runs the application needs every setting the reader requires
(`OPS-R02`), or it refuses to start naming the one it lacks. That is a fact about two files, so it
is held against the file itself, in the way `test_headers.py` holds `docker/nginx.conf` to the
headers the application sets.

The list below is not maintained by hand: the second test reads it out of the file, so a service
that runs the application cannot escape the check by being written under a name nobody thought of.
"""

from __future__ import annotations

import re

from spendle.operations.adapters.environment import Settings
from tests.support.environment import REPO_ROOT

COMPOSE = REPO_ROOT / "docker-compose.yml"
#: The two entrypoints that read the settings and hold the instance up: the API, and the worker.
APPLICATION_MODULES = ("spendle.entrypoints.api", "spendle.entrypoints.worker")
#: A service begins at two spaces; a setting of a service's `environment:` at six.
_SERVICE = re.compile(r"^  ([a-z][a-z0-9-]*):\s*$", re.MULTILINE)
_SETTING = re.compile(r"^      ([A-Z][A-Z0-9_]*):", re.MULTILINE)


def service_blocks() -> dict[str, str]:
    """Each service of `docker-compose.yml` and the lines that belong to it."""
    blocks: dict[str, str] = {}
    name: str | None = None
    lines: list[str] = []
    for line in COMPOSE.read_text(encoding="utf-8").splitlines():
        opening = _SERVICE.match(line)
        if opening is not None:
            if name is not None:
                blocks[name] = "\n".join(lines)
            name, lines = opening.group(1), []
            continue
        if name is not None:
            lines.append(line)
    if name is not None:
        blocks[name] = "\n".join(lines)
    return blocks


def the_service_environment(block: str) -> set[str]:
    """The settings one service declares, read from the block it holds."""
    return {found.group(1) for found in _SETTING.finditer(block)}


def test_the_services_that_run_the_application_are_the_ones_this_file_checks() -> None:
    """The list is the file's own: whatever runs `spendle.entrypoints.api` or `.worker`."""
    run_the_application = {
        name
        for name, block in service_blocks().items()
        if any(module in block for module in APPLICATION_MODULES)
    }

    assert run_the_application == {"api", "worker"}


def test_every_application_service_is_given_every_setting_the_reader_requires() -> None:
    """`OPS-R01`, `OPS-R02`: a container that runs the application can read all of its settings.

    The worker is the service this slice makes real (`SYN-R21`): it was declared in slice 0.1 with
    the API's address and key, and nothing else, so it would have refused to start for want of
    `SESSION_SECRET` and the three household defaults — the same three the API was missing. Every
    one of them is read by `read_settings` before anything else happens, so this is what a first
    start depends on, and it is checked rather than assumed.
    """
    required = set(Settings.required_setting_names())
    for name, block in sorted(service_blocks().items()):
        if not any(module in block for module in APPLICATION_MODULES):
            continue
        missing = required - the_service_environment(block)
        assert not missing, f"{name} is not given {', '.join(sorted(missing))}"
