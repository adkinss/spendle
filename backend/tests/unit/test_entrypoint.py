"""The API process: what it refuses, and what it serves (`OPS-R02`, `OPS-R09`; slice 0.4).

The refusal of a bad setting is the first thing an operator meets (`OPS-S02`), and the routes the
process builds are the ones the container's healthcheck asks for. Both are checked here against the
real application, with the settings read from a real environment mapping.
"""

from __future__ import annotations

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.entrypoints import api, worker
from spendle.operations.adapters.environment import read_settings
from tests.support.database import TestDatabase
from tests.support.environment import environment_with

UNREACHABLE_DATABASE_URL = "postgresql+asyncpg://spendle:spendle_test@127.0.0.1:1/spendle"


async def get(app: ASGIApp, path: str) -> httpx.Response:
    """One real HTTP request through the application's own ASGI stack."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://spendle.test") as client:
        return await client.get(path)


def test_OPS_R02_the_process_refuses_to_start_and_names_the_setting(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`OPS-S02`: a start that cannot go on stops, names the setting, and exits non-zero."""
    for name, value in environment_with(ENCRYPTION_KEY=None).items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("ENCRYPTION_KEY", raising=False)

    assert api.main() == api.REFUSED_TO_START
    refusal = capsys.readouterr().err
    assert "ENCRYPTION_KEY" in refusal
    assert "refuses to start" in refusal


#: `OPS-S02`: the three settings the scenario names, each as the scenario gives it — a key that is
#: missing, a secret of the wrong length, and a database address with no password in it.
REFUSED_STARTS: list[tuple[str, dict[str, str | None], str]] = [
    ("ENCRYPTION_KEY", {"ENCRYPTION_KEY": None}, "required"),
    ("SESSION_SECRET", {"SESSION_SECRET": "too-short"}, "at least 32 bytes"),
    (
        "DATABASE_URL",
        {"DATABASE_URL": "postgresql+asyncpg://spendle@postgres:5432/spendle"},
        "password",
    ),
]


@pytest.mark.parametrize(("setting", "change", "problem"), REFUSED_STARTS)
def test_OPS_S02_each_process_refuses_to_start_naming_the_setting_and_the_problem(
    setting: str,
    change: dict[str, str | None],
    problem: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`OPS-S02`: the API and the worker each stop, saying which setting and what is wrong.

    Both entrypoints are driven, because both read the whole surface before doing anything: a
    container that started the worker with a bad `SESSION_SECRET` would be as broken as the API, and
    the two are the two long-running processes of `OPS-R01`. What the refusal must carry is the
    setting's name and the problem — not a validation stack an operator cannot act on.

    The reader and its rules are slice 0.4's (`OPS-R02`); this test is the scenario's, holding all
    three of its cases against both processes in one place, and the slice's note says so.
    """
    for setting_name, given in environment_with(**change).items():
        monkeypatch.setenv(setting_name, given)
    # The names the change removes, rather than sets: a value of `None` in the table above.
    for unset in (name for name, value in change.items() if value is None):
        monkeypatch.delenv(unset, raising=False)

    assert api.main() == api.REFUSED_TO_START
    assert worker.main() == worker.REFUSED_TO_START

    refusal = capsys.readouterr().err
    assert refusal.count("refuses to start") == 2, "each process says why it stopped"
    assert refusal.count(setting) == 2, "each refusal names the setting"
    assert problem in refusal, "each refusal says what is wrong with it"


@pytest.mark.anyio
async def test_OPS_R09_the_process_serves_the_health_routes_from_its_settings(
    database: TestDatabase,
) -> None:
    """The routes the container's healthcheck asks for answer on what this process builds.

    The database is one the migrations made, because slice 9.2 gave readiness the schema revision to
    confirm as well (`OPS-R09`): over an unmigrated database the honest answer is a `503` naming the
    schema, which is another test's subject. The claim here is the one it has always made — the
    process serves these two routes, over the settings it read — and only the database it is made
    with changed.
    """
    settings = read_settings(environment_with(DATABASE_URL=database.url))
    app = api.build(settings)

    assert (await get(app, "/healthz")).json() == {"status": "ok"}
    assert (await get(app, "/readyz")).json() == {
        "status": "ok",
        "checks": {"database": "ok", "schema": "ok"},
    }


@pytest.mark.anyio
async def test_OPS_R11_the_process_reports_a_database_it_cannot_reach() -> None:
    """A database that is not there is a failing check, not a process that refuses to start.

    Both parts fail, and that is one failure to act on rather than two: the database cannot be
    reached, and a revision nobody can read is not one the schema probe vouches for. `OPS-R11` asks
    that the failing part be named, and the database is.
    """
    settings = read_settings(environment_with(DATABASE_URL=UNREACHABLE_DATABASE_URL))
    response = await get(api.build(settings), "/readyz")

    assert response.status_code == 503
    assert response.json()["checks"]["database"] == "failed", "the database is not named"
    assert response.json()["checks"]["schema"] == "failed"
