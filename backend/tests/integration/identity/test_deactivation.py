"""A status and the way back from it, end to end: `IDN-S43`, `IDN-R45` and `IDN-R46`.

`IDN-R44`'s own act, and the sessions it ends, belong to `test_sessions.py` (`IDN-S39`, `IDN-R42`).
This file is the two neighbours of that act: the household that must keep an `ACTIVE` Owner
(`IDN-R45`), and the reactivation that gives a member their access back without their sessions
(`IDN-R46`).

**`IDN-S43` is refused, and the reason is not the one its wording names.** The scenario says "GIVEN
a household whose only active Owner is `sam`, WHEN another Owner attempts to deactivate `sam`", and
those two halves cannot both be true: whoever acts is an `ACTIVE` Owner, because that is what
`require_an_owner_who_may_act` asks for, so a household that holds a second `ACTIVE` Owner does not
hold `sam` as its only one. The state `IDN-R45`'s rule refuses — a household with no active Owner —
is therefore unreachable through the route, and it is refused where it *is* reachable: by the
deferred trigger of `IDN-R07` (`test_schema.py`) and by `require_an_active_owner`
(`test_members.py`, down to its property test). This file asserts what the route does answer: `sam`,
the only active Owner, cannot step aside by deactivating himself, and the household's other Owner —
deactivated, and so without a session (`IDN-R42`) — cannot act at all. Both are refusals, which is
what the scenario's THEN asks for, and the other half of `IDN-R45` is asserted beside them: the act
*does* happen when an active Owner remains afterwards. A proposed amendment to `IDN-S43` is written
up in `docs/amendments/001-household-identity-S43.md`.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest
from starlette.types import ASGIApp

from spendle.identity.adapters import tables
from spendle.identity.domain.members import Status
from spendle.shared.domain.viewer import Role
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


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


def active_owners(held: list[dict[str, object]]) -> list[str]:
    """The login names of the household's active Owners, which `IDN-R07` keeps at one or more."""
    return [
        str(row["login_name"])
        for row in held
        if row["role"] == "OWNER" and row["status"] == "ACTIVE"
    ]


@pytest.mark.anyio
async def test_IDN_S43_a_household_cannot_be_left_without_an_active_owner(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S43`, `IDN-R45`: sam is the only active Owner, and no attempt at him changes that."""
    async with api.signed_in(app) as (owner, owner_token):
        sam = (await identity.member_row(database, "sam"))["id"]
        # The household's other Owner is deactivated, so sam is the only active Owner it holds.
        await add(database, "alex", role=Role.OWNER, status=Status.DEACTIVATED)
        members_before = await identity.rows(database, tables.members)
        trail_before = await identity.audit_rows(database)

        # WHEN sam — the only active Owner — attempts to deactivate himself.
        own_status = await api.deactivate(owner, sam, token=owner_token)

        # THEN it is refused, and the household still holds an active Owner.
        assert (own_status.status_code, own_status.json()["error"]["code"]) == (409, "self_change")
        assert active_owners(members_before) == ["sam"]
        assert await identity.rows(database, tables.members) == members_before
        assert await identity.audit_rows(database) == trail_before

        # WHEN the other Owner attempts it, that Owner has no session to act with (`IDN-R42`), and
        # signing in is refused with the one sentence of `IDN-R34`.
        async with api.client(app, client_address="198.51.100.9") as without_a_session:
            refused = await api.deactivate(without_a_session, sam, token=None)
            assert refused.status_code == 401
            assert refused.json()["error"]["code"] == "session_expired"
            cannot_sign_in = await api.sign_in(without_a_session, login_name="alex")
            assert cannot_sign_in.status_code == 401
            assert cannot_sign_in.json()["error"]["code"] == "sign_in_refused"

        assert active_owners(await identity.rows(database, tables.members)) == ["sam"]
        # The one thing a refused request may write is the record of the failure itself
        # (`IDN-R35`); nothing about sam, or about the household's membership, changed. The kinds
        # are compared in order rather than as a sequence: every act here happened at one instant,
        # so the trail's newest-first order cannot separate them (`IDN-R51`).
        assert sorted(row["kind"] for row in await identity.audit_rows(database)) == [
            "setup",
            "sign_in",
            "sign_in_failed",
        ]


@pytest.mark.anyio
async def test_IDN_R45_an_owner_deactivates_another_while_an_active_owner_remains(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R45`: the act happens, and the household keeps an active Owner afterwards.

    This is the other side of `IDN-S43`: the refusals there were about sam being the household's
    last active Owner, not about deactivation being an act that cannot be performed at all.
    """
    async with api.signed_in(app) as (owner, owner_token):
        alex = await add(database, "alex")
        promoted = await api.change_role(owner, alex, role="OWNER", token=owner_token)
        assert promoted.status_code == 200
        assert active_owners(await identity.rows(database, tables.members)) == ["sam", "alex"]

        deactivated = await api.deactivate(owner, alex, token=owner_token)

        assert deactivated.status_code == 200
        assert (deactivated.json()["status"], deactivated.json()["role"]) == (
            "DEACTIVATED",
            "OWNER",
        )
        held = await identity.member_row(database, "alex")
        assert (held["status"], held["deactivated_at"], held["role"]) == (
            "DEACTIVATED",
            NOW,
            "OWNER",
        )
        assert active_owners(await identity.rows(database, tables.members)) == ["sam"]


@pytest.mark.anyio
async def test_IDN_R46_reactivating_a_member_gives_back_their_role_and_not_their_sessions(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R46`: the access returns with the role it had, and the ended session stays ended."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await add(database, "alex", role=Role.VIEWER)

        async with api.joined(app, login_name="alex") as (browser, _alex_token):
            assert (await api.read_me(browser)).status_code == 200
            assert (await api.deactivate(owner, alex, token=owner_token)).status_code == 200
            assert (await api.read_me(browser)).status_code == 401

            restored = await api.reactivate(owner, alex, token=owner_token)

            assert restored.status_code == 200
            assert (restored.json()["status"], restored.json()["role"]) == ("ACTIVE", "VIEWER")
            held = await identity.member_row(database, "alex")
            assert (held["status"], held["deactivated_at"], held["role"]) == (
                "ACTIVE",
                None,
                "VIEWER",
            )
            # `IDN-R46`: the session deactivation ended is not restored, so the browser is refused.
            assert (await api.read_me(browser)).status_code == 401
            # The password they always had works again, with the role they held all along.
            granted = await api.sign_in(browser, login_name="alex")
            assert granted.status_code == 200
            assert granted.json()["member"]["status"] == "ACTIVE"
            assert granted.json()["member"]["role"] == "VIEWER"

            # `IDN-R51`: the act is in the trail, naming the member behind it and the instant.
            recorded = await identity.audit_rows(database, "member_reactivated")
            assert len(recorded) == 1
            assert (
                recorded[0]["acting_member_id"]
                == (await identity.member_row(database, "sam"))["id"]
            )
            assert recorded[0]["at"] == NOW
            assert recorded[0]["details"] == {"login_name": "alex"}


@pytest.mark.anyio
async def test_IDN_R46_reactivating_a_member_who_is_already_active_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R46`: there is nothing to restore, so the act is refused rather than repeated."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await add(database, "alex")
        trail_before = await identity.audit_rows(database)

        refused = await api.reactivate(owner, alex, token=owner_token)

        assert (refused.status_code, refused.json()["error"]["code"]) == (409, "already_active")
        assert await identity.audit_rows(database) == trail_before


@pytest.mark.anyio
async def test_IDN_R46_reactivation_is_refused_by_role_and_for_a_member_who_is_not_there(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R46`, `IDN-R50`: a MEMBER is refused by role, and an id nobody holds is not found."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await add(database, "alex", status=Status.DEACTIVATED)
        await add(database, "kim")

        absent = await api.reactivate(
            owner, "00000000-0000-0000-0000-000000000000", token=owner_token
        )
        assert (absent.status_code, absent.json()["error"]["code"]) == (404, "member_not_found")

        async with api.joined(app, login_name="kim") as (member_browser, member_token):
            refused = await api.reactivate(member_browser, alex, token=member_token)

            assert refused.status_code == 403
            assert refused.json()["error"]["code"] == "forbidden"
            assert "MEMBER" in refused.json()["error"]["message"]
        assert (await identity.member_row(database, "alex"))["status"] == "DEACTIVATED"
