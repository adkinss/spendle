"""Owner recovery from the command line: `IDN-S27` to `S29` — `IDN-R32` and `IDN-R33`.

The command is run the way the container runs it: through `spendle.entrypoints.cli`, with the
settings read from a real environment mapping pointed at this file's database and the clock handed
in as the seam (`FCT-R03`). It is not a route, and that is the whole of `IDN-R33`: no session and no
password is needed, so a household whose every Owner is locked out can still be recovered. The link
it prints is then followed through the real HTTP layer, which is what `IDN-S29` asks for.

Two things in this file are decisions rather than quotations, and each is in the slice's note:

- **A locked-out Owner is a locked one, not a deactivated one.** `S29` says "every Owner is locked
  out", and `IDN-R07`'s trigger refuses a household with no active Owner, so the lock of `IDN-R35` —
  five failed sign-ins — is how a household comes to hold an Owner who cannot sign in. The command
  is then the way back in, which is what the requirement is for.
- **The command's record is one, and it names the command.** `IDN-R51` lists "each recovery command
  run" among the acts and `IDN-S27` counts one record for a run, so the reset it prints is not a
  second `reset_created`: the act *is* the command.
"""

from __future__ import annotations

import asyncio
import functools
from datetime import UTC, datetime, timedelta

import anyio
import pytest
from starlette.types import ASGIApp

from spendle.entrypoints import cli
from spendle.identity.domain.links import RESET_LIFETIME
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.environment import environment_with
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: The address the printed link is built from (`IDN-R32`): the instance's own, as the mock shows it.
RECOVERY_BASE_URL = "https://spendle.home"
WRONG_PASSWORD = "not-the-right-passphrase"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database, clock=clock)


@pytest.fixture
def environment(database: TestDatabase, monkeypatch: pytest.MonkeyPatch) -> None:
    """The settings the command reads, pointed at this file's database (`OPS-R02`)."""
    granted = environment_with(DATABASE_URL=database.url, APP_BASE_URL=RECOVERY_BASE_URL)
    for name, value in granted.items():
        monkeypatch.setenv(name, value)


async def run_recovery(clock: FixedClock, *login_names: str) -> int:
    """Run the command the way the console script does: one call, off the test's own event loop."""
    return await anyio.to_thread.run_sync(
        functools.partial(cli.main, ["recover", *login_names], clock=clock)
    )


def the_link_in(printed: str) -> str:
    """The one reset link the command printed, which is the line at the instance's own address."""
    found = [line.strip() for line in printed.splitlines() if line.startswith(RECOVERY_BASE_URL)]
    assert len(found) == 1, f"{len(found)} links in the command's output, not one"
    return found[0]


def the_token_in(printed: str) -> str:
    """The token inside the link the command printed, taken from the address it printed it at."""
    return the_link_in(printed).rpartition("/")[2]


@pytest.mark.anyio
async def test_IDN_S27_the_recovery_command_prints_a_link_and_records_the_act(
    database: TestDatabase,
    app: ASGIApp,
    clock: FixedClock,
    environment: None,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`IDN-S27`, `IDN-R32`: a fresh link for an active Owner, and one record naming the act."""
    assert environment is None
    async with api.signed_in(app) as (_owner, owner_token):
        assert owner_token
        sam = (await identity.member_row(database, "sam"))["id"]

        code = await run_recovery(clock, "sam")

        printed = capsys.readouterr().out
        assert code == 0
        assert "sam" in printed
        assert "Owner" in printed
        assert "audit trail" in printed
        token = the_token_in(printed)

        held = await identity.reset_rows(database)
        assert len(held) == 1
        assert held[0]["member_id"] == sam
        # `IDN-R32`: the command has no session and no member behind it, so no creator is named.
        assert held[0]["created_by_member_id"] is None
        assert held[0]["created_at"] == NOW
        assert held[0]["expires_at"] == NOW + RESET_LIFETIME
        assert held[0]["used_at"] is None
        assert held[0]["token_hash"] == identity.digest_of(database, token)

        recorded = await identity.audit_rows(database, "recovery_run")
        assert len(recorded) == 1
        assert recorded[0]["acting_member_id"] == sam
        assert recorded[0]["at"] == NOW
        assert recorded[0]["details"] == {"login_name": "sam"}


@pytest.mark.anyio
async def test_IDN_S28_the_recovery_command_refuses_a_login_name_that_is_not_an_active_owner(
    database: TestDatabase,
    app: ASGIApp,
    clock: FixedClock,
    environment: None,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`IDN-S28`, `IDN-R32`: a member, a name nobody holds and a deactivated Owner are refused."""
    assert environment is None
    async with api.signed_in(app) as (owner, owner_token):
        await identity.add_member(database, login_name="alex", created_at=NOW)
        rowan = await identity.add_member(database, login_name="rowan", created_at=NOW)
        # A second Owner, so that one may be deactivated without emptying the household (`IDN-R07`).
        promoted = await api.change_role(owner, rowan, role="OWNER", token=owner_token)
        assert promoted.status_code == 200
        deactivated = await api.deactivate(owner, rowan, token=owner_token)
        assert deactivated.status_code == 200

        for login_name in ("alex", "nobody", "rowan"):
            code = await run_recovery(clock, login_name)
            written = capsys.readouterr()
            assert code != 0
            assert RECOVERY_BASE_URL not in written.out
            assert "no active Owner" in written.err

        # `IDN-S28`: nothing is printed and nothing is stored — not a reset, not a record of a run.
        assert await identity.count(database, "resets") == 0
        assert await identity.audit_rows(database, "recovery_run") == []


@pytest.mark.anyio
async def test_IDN_S29_the_command_works_while_no_owner_can_sign_in(
    database: TestDatabase,
    app: ASGIApp,
    clock: FixedClock,
    environment: None,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`IDN-S29`, `IDN-R33`: with every Owner locked out, the command is the way back in."""
    assert environment is None
    # The instance is set up, and the session that setup made is ended: nothing can reach it now.
    async with api.client(app) as first:
        created = await api.set_up(first)
        assert created.status_code == 201
        assert (await api.sign_out(first, token=api.csrf_token_of(created))).status_code == 204
        assert (await api.read_me(first)).status_code == 401

    # Five failed sign-ins lock sam's login name, and this address with it (`IDN-R35`).
    async with api.client(app) as locked_out:
        for _ in range(5):
            refused = await api.sign_in(locked_out, password=WRONG_PASSWORD)
            assert refused.status_code == 401
        still_refused = await api.sign_in(locked_out, password=api.PASSWORD)
        assert still_refused.status_code == 401
        assert still_refused.json()["error"]["code"] == "sign_in_refused"

    # `IDN-R33`: the command needs no session and no password, and this household has no way in.
    code = await run_recovery(clock, "sam")
    printed = capsys.readouterr().out
    assert code == 0
    token = the_token_in(printed)

    # The link it printed is a link like any other: it sets the password and signs the Owner in.
    async with api.client(app) as browser:
        used = await api.set_password_from_reset(browser, token, new_password=api.RESET_PASSWORD)
        assert used.status_code == 200
        assert used.json()["member"]["login_name"] == "sam"
        assert (await api.read_me(browser)).status_code == 200

    # The lock of `IDN-R35` clears on its own, fifteen minutes after the fifth failure.
    clock.advance(timedelta(minutes=15))
    async with api.client(app) as fresh:
        granted = await api.sign_in(fresh, login_name="sam", password=api.RESET_PASSWORD)
        assert granted.status_code == 200
        assert granted.json()["member"]["login_name"] == "sam"
