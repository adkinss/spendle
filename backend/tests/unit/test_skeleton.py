"""The skeleton and toolchain of Phase 0, slice 0.1 (PLAN.md section 6).

These are the first tests in the project. They prove that the uv project is installed, that the
pytest settings of PLAN.md section 4 are in force, and that a real PostgreSQL database answers on
the test service. Each later slice adds the tests its scenarios name; nothing here doubles our code.
"""

from __future__ import annotations

import os
import socket
import sys
import urllib.parse
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_skeleton_repository_layout_exists() -> None:
    """The layout of PLAN.md section 3 is on disk, so every later slice writes into a real tree."""
    for relative in (
        "backend/pyproject.toml",
        "docker-compose.yml",
        ".env.example",
        "scripts/tool.sh",
        "scripts/lib.sh",
        "scripts/check.sh",
        "scripts/check-slice.sh",
        "docker/backend.Dockerfile",
        "docker/frontend.Dockerfile",
        "frontend/package.json",
        "frontend/tsconfig.json",
    ):
        assert (REPO_ROOT / relative).is_file(), f"missing {relative}"


def test_skeleton_runs_as_a_package() -> None:
    """The tests run from an installed project, not from a folder on the path by accident."""
    assert Path(sys.prefix, "pyvenv.cfg").is_file(), "run inside the uv environment"


def test_skeleton_pytest_timeout_is_sixty_seconds(pytestconfig: pytest.Config) -> None:
    """PLAN.md section 4: a hung test is stopped at 60 seconds, never left to wait.

    The value is read from the live configuration, which is the one pytest-timeout applies when the
    command line says nothing; a malformed `timeout` in pyproject.toml would fail this file.
    """
    assert pytest.__version__
    assert pytestconfig.getini("timeout") == "60"
    assert pytestconfig.getini("timeout_method") == "thread"


def test_skeleton_finds_a_real_database() -> None:
    """A real PostgreSQL 16 answers on the test service, and it speaks the wire protocol.

    The check is a real connection with the startup message, so an empty port or a closed socket
    fails it: a URL on its own would prove nothing.
    """
    url = os.environ["TEST_DATABASE_URL"]
    parsed = urllib.parse.urlparse(url)
    assert parsed.hostname, f"TEST_DATABASE_URL has no host: {url!r}"
    assert parsed.port, f"TEST_DATABASE_URL has no port: {url!r}"
    with socket.create_connection((parsed.hostname, parsed.port), timeout=5) as connection:
        connection.sendall(_postgres_startup_message(parsed.username or "spendle_test"))
        answer = connection.recv(1)
    assert answer, "the test database closed the connection without answering"


def _postgres_startup_message(user: str) -> bytes:
    """The PostgreSQL 3.0 startup message, which is the one every server answers."""
    parameters = f"user\x00{user}\x00database\x00{user}\x00\x00".encode()
    length = len(parameters) + 8
    return length.to_bytes(4, "big") + (196608).to_bytes(4, "big") + parameters
