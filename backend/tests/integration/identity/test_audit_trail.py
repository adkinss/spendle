"""The trail an active Owner reads: `IDN-S47` to `S49` — `IDN-R51`, `IDN-R52` and `IDN-R53`.

Every act of `IDN-R51` has been written by one slice or another — setup by 1.3, a sign-in and its
lockout by 1.4, a role change and a deactivation by 1.5, an invitation by 1.6, a reset and the
recovery command by 1.7 — and this is the slice that reads them back. `IDN-S47` is lived as a client
lives it: the acts are made through the routes and the command, at instants this file moves, and the
trail is then read once and checked act by act.

Three things in this file are decisions rather than quotations, and each is in the slice's note:

- **The trail's "who" is the member as they are now.** A record holds an acting member's id and not
  a copy of their name, which is what keeps `IDN-R52`'s promise that no act rewrites a record: the
  name and the role the read shows are the member's current ones.
- **The API answers a kind and its details, not a sentence.** The words the approved `audit.html`
  draws — "Changed Alex Chen's role from Viewer to Member" — are 1.9's rendering of the two, which
  keeps each act's wording with the screen that shows it.
- **Two filters, because the approved mock draws two selects**: the kind of act, and the member
  behind it. `IDN-R51` asks only that the acts are recorded; the narrowing is the read's own shape.
"""

from __future__ import annotations

import asyncio
import functools
from datetime import UTC, datetime, timedelta

import anyio
import pytest
from starlette.types import ASGIApp

from spendle.entrypoints import cli
from spendle.identity.adapters import tables
from spendle.identity.domain.members import Status
from spendle.shared.domain.viewer import Role
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.environment import environment_with
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
MINUTE = timedelta(minutes=1)
#: The address the lockout of `IDN-S47` is made from, which is not the Owner's browser (`IDN-R35`).
OTHER_ADDRESS = "198.51.100.11"
WRONG_PASSWORD = "not-the-right-passphrase"
FAILURES_THAT_LOCK = 5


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
    """The settings the recovery command reads, pointed at this file's database (`OPS-R02`)."""
    for name, value in environment_with(DATABASE_URL=database.url).items():
        monkeypatch.setenv(name, value)


async def add(
    database: TestDatabase,
    login_name: str,
    *,
    role: Role = Role.MEMBER,
    status: Status = Status.ACTIVE,
) -> str:
    """A member written straight to the schema, with the instant that goes with their status."""
    return await identity.add_member(
        database,
        login_name=login_name,
        role=role,
        status=status,
        created_at=NOW,
        deactivated_at=None if status is Status.ACTIVE else NOW,
    )


async def run_recovery(clock: FixedClock, login_name: str) -> int:
    """Run the recovery command the way the console script does (`IDN-R32`)."""
    return await anyio.to_thread.run_sync(
        functools.partial(cli.main, ["recover", login_name], clock=clock)
    )


@pytest.mark.anyio
async def test_IDN_S47_each_act_appears_with_its_member_and_its_time(
    database: TestDatabase,
    app: ASGIApp,
    clock: FixedClock,
    environment: None,
) -> None:
    """`IDN-S47`, `IDN-R51`: the seven acts of the scenario are in the trail, and read back."""
    assert environment is None
    async with api.signed_in(app) as (owner, owner_token):
        alex = await add(database, "alex")

        clock.advance(MINUTE)
        changed = await api.change_role(owner, alex, role="VIEWER", token=owner_token)
        assert changed.status_code == 200
        clock.advance(MINUTE)
        invited = await api.create_invitation(owner, role="MEMBER", token=owner_token)
        assert invited.status_code == 201
        clock.advance(MINUTE)
        linked = await api.create_reset_link(owner, alex, token=owner_token)
        assert linked.status_code == 201
        clock.advance(MINUTE)
        assert await run_recovery(clock, "sam") == cli.DONE
        clock.advance(MINUTE)
        assert (await api.deactivate(owner, alex, token=owner_token)).status_code == 200
        clock.advance(MINUTE)
        async with api.client(app, client_address=OTHER_ADDRESS) as stranger:
            for attempt in range(FAILURES_THAT_LOCK):
                failed = await api.sign_in(stranger, login_name="alex", password=WRONG_PASSWORD)
                assert failed.status_code == 401, f"failure {attempt + 1} was not refused"

        read = await api.read_audit(owner)

        assert read.status_code == 200
        events = read.json()["events"]

        # `IDN-R51`: each act of the scenario is there, with the member behind it and the time it
        # happened (`SPD-R05`). Setup and sign-in are what `signed_in` did, before the clock moved.
        expected = {
            "setup": ("sam", NOW),
            "sign_in": ("sam", NOW),
            "role_change": ("sam", NOW + MINUTE),
            "invitation_created": ("sam", NOW + 2 * MINUTE),
            "reset_created": ("sam", NOW + 3 * MINUTE),
            "recovery_run": ("sam", NOW + 4 * MINUTE),
            "member_deactivated": ("sam", NOW + 5 * MINUTE),
            "sign_in_lockout": ("alex", NOW + 6 * MINUTE),
        }
        for kind, (who, at) in expected.items():
            found = [event for event in events if event["kind"] == kind]
            assert len(found) == 1, f"{kind} appears {len(found)} times, not once"
            assert found[0]["member"]["login_name"] == who
            assert found[0]["at"] == at.isoformat()

        failures = [event for event in events if event["kind"] == "sign_in_failed"]
        assert len(failures) == FAILURES_THAT_LOCK
        assert {event["member"]["login_name"] for event in failures} == {"alex"}
        assert {event["at"] for event in failures} == {(NOW + 6 * MINUTE).isoformat()}

        # `IDN-R51`: the trail is read newest first, and the instants say so.
        instants = [event["at"] for event in events]
        assert instants == sorted(instants, reverse=True)
        assert events[0]["kind"] in {"sign_in_lockout", "sign_in_failed"}

        # The member a record names is the member as they are now: alex was made a `VIEWER` here and
        # deactivated afterwards, and that is what every record about alex shows.
        assert {event["member"]["role"] for event in failures} == {"VIEWER"}
        assert {event["member"]["status"] for event in failures} == {"DEACTIVATED"}

        # The details an act wrote are carried through, and no secret is anywhere in the answer.
        recorded_change = next(event for event in events if event["kind"] == "role_change")
        assert recorded_change["details"] == {
            "login_name": "alex",
            "from": "MEMBER",
            "to": "VIEWER",
        }
        lockout = next(event for event in events if event["kind"] == "sign_in_lockout")
        assert lockout["details"] == {"login_key": "alex", "client_address": OTHER_ADDRESS}
        assert "password" not in read.text


@pytest.mark.anyio
async def test_IDN_R51_the_read_is_newest_first_and_can_be_narrowed_to_a_kind_or_a_member(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`IDN-R51`: the two selects the approved `audit.html` draws, over one trail."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await add(database, "alex")
        sam = (await identity.member_row(database, "sam"))["id"]

        clock.advance(MINUTE)
        changed = await api.change_role(owner, alex, role="VIEWER", token=owner_token)
        assert changed.status_code == 200
        clock.advance(MINUTE)
        invited = await api.create_invitation(owner, role="MEMBER", token=owner_token)
        assert invited.status_code == 201
        clock.advance(MINUTE)
        async with api.client(app, client_address=OTHER_ADDRESS) as stranger:
            failed = await api.sign_in(stranger, login_name="alex", password=WRONG_PASSWORD)
            assert failed.status_code == 401

        everything = (await api.read_audit(owner)).json()["events"]

        assert [event["kind"] for event in everything[:3]] == [
            "sign_in_failed",
            "invitation_created",
            "role_change",
        ]
        # Setup and sign-in happened at one instant, so their order is the ids' (`IDN-R51`).
        assert sorted(event["kind"] for event in everything[3:]) == ["setup", "sign_in"]

        only_roles = (await api.read_audit(owner, kind="role_change")).json()["events"]
        assert [event["kind"] for event in only_roles] == ["role_change"]
        assert only_roles[0]["at"] == (NOW + MINUTE).isoformat()

        only_alex = (await api.read_audit(owner, member=alex)).json()["events"]
        assert [event["kind"] for event in only_alex] == ["sign_in_failed"]
        assert only_alex[0]["member"]["login_name"] == "alex"

        only_sam = (await api.read_audit(owner, member=sam)).json()["events"]
        assert {event["member"]["login_name"] for event in only_sam} == {"sam"}
        assert "sign_in_failed" not in [event["kind"] for event in only_sam]

        both = await api.read_audit(owner, kind="sign_in_failed", member=sam)
        assert both.json()["events"] == []
        nothing = await api.read_audit(owner, kind="no_such_kind")
        assert nothing.status_code == 200
        assert nothing.json()["events"] == []


@pytest.mark.anyio
async def test_IDN_S48_no_route_changes_or_removes_an_audit_record(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S48`, `IDN-R52`: every attempt meets no route at all, and the records stand."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await add(database, "alex")
        changed = await api.change_role(owner, alex, role="VIEWER", token=owner_token)
        assert changed.status_code == 200
        stored_before = await identity.rows(database, tables.audit_events)
        assert stored_before
        record = (await api.read_audit(owner)).json()["events"][0]
        one_record = f"{api.AUDIT_PATH}/{record['id']}"

        attempts = [
            await owner.patch(
                one_record, json={"kind": "nothing"}, headers=api.headers(owner_token)
            ),
            await owner.put(one_record, json={"kind": "nothing"}, headers=api.headers(owner_token)),
            await owner.delete(one_record, headers=api.headers(owner_token)),
            await owner.post(one_record, json={}, headers=api.headers(owner_token)),
            await owner.delete(api.AUDIT_PATH, headers=api.headers(owner_token)),
            await owner.post(api.AUDIT_PATH, json=record, headers=api.headers(owner_token)),
        ]

        for attempt in attempts:
            # There is no route for any of them: nothing matched, and nothing was refused by a rule.
            assert attempt.status_code in {404, 405}, f"{attempt.status_code} is no absent route"
        assert await identity.rows(database, tables.audit_events) == stored_before

        # Reading is the whole of what the trail answers, and reading changes nothing.
        first = (await api.read_audit(owner)).json()["events"]
        second = (await api.read_audit(owner)).json()["events"]
        assert first == second
        assert await identity.rows(database, tables.audit_events) == stored_before


@pytest.mark.anyio
async def test_IDN_S49_only_an_active_owner_reads_the_trail(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S49`, `IDN-R53`: a MEMBER and a VIEWER are refused, an active Owner is answered."""
    async with api.signed_in(app) as (owner, owner_token):
        await add(database, "alex")
        await add(database, "rowan", role=Role.VIEWER)
        casey = await add(database, "casey", role=Role.OWNER)

        for login_name, role in (("alex", "MEMBER"), ("rowan", "VIEWER")):
            async with api.joined(app, login_name=login_name) as (browser, _token):
                refused = await api.read_audit(browser)

                assert refused.status_code == 403
                assert refused.json()["error"]["code"] == "forbidden"
                # `IDN-R50` with section 6 of the plain-words amendment: the refusal names the role
                # that *may* read rather than the caller's own, so no role's code reaches a screen,
                # and it carries no record.
                message = refused.json()["error"]["message"]
                assert "Only an Owner can read the Activity log." in message
                assert role not in message
                assert "events" not in refused.json()

        answered = await api.read_audit(owner)
        assert answered.status_code == 200
        assert [event["kind"] for event in answered.json()["events"]]

        # An active Owner who is not the Founder reads it too, and `IDN-R53` says *active*: once
        # casey is deactivated their session is gone, and the read is refused before it happens.
        async with api.joined(app, login_name="casey") as (browser, _casey_token):
            assert (await api.read_audit(browser)).status_code == 200

            assert (await api.deactivate(owner, casey, token=owner_token)).status_code == 200

            refused = await api.read_audit(browser)
            assert refused.status_code == 401
            assert refused.json()["error"]["code"] == "session_expired"
