"""Roles, the member list and the viewer identity, end to end: `IDN-S08` to `S11` and `S13`.

The real HTTP layer the entrypoint builds, over a database the migrations made, with the clock
handed in (`FCT-R03`). Each scenario is lived as a client lives it, and what a request changed is
read out of the tables rather than trusted from a status code.

Three things in this file are decisions rather than quotations, and each is in the slice's note:

- **The member list is the Owner's screen.** `IDN-R11` puts membership, roles and household settings
  with an active Owner, and a list of who is in the household is not shared money data, so a MEMBER
  and a VIEWER are refused by role with the role named (`IDN-R50`).
- **A refusal by role happens before anything is read.** The acting member's role is checked first,
  which is what `IDN-R50` asks for, so a MEMBER asking for the member list reads no member row.
- **The invitation clause of `S11` is asserted by slice 1.6**, where the route that creates an
  invitation exists; this file asserts the two acts whose routes exist now.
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
HOUSEHOLD_ZONE = "America/New_York"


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


async def alex_member(database: TestDatabase) -> str:
    """A second member of the household, written straight to the schema after setup has happened.

    The route that makes one is an invitation accepted (`IDN-R23`), which slice 1.6 writes; these
    tests are about roles, so the member exists before the request under test. A member belongs to a
    household, so this is called once the instance is set up rather than from a fixture.
    """
    return await identity.add_member(database, login_name="alex", created_at=NOW)


@pytest.mark.anyio
async def test_IDN_S08_an_owner_reads_the_member_list_with_roles_states_and_creation_times(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S08`, `IDN-R48`: the Owner sees every member, with the role, the state and the time."""
    async with api.signed_in(app) as (client, _token):
        alex = await alex_member(database)
        await identity.add_member(
            database,
            login_name="robin",
            role=Role.VIEWER,
            status=Status.DEACTIVATED,
            created_at=NOW,
            deactivated_at=NOW,
        )
        listed = await api.read_members(client)

        assert listed.status_code == 200
        members = {entry["login_name"]: entry for entry in listed.json()["members"]}
        assert set(members) == {"sam", "alex", "robin"}
        assert members["alex"]["id"] == alex
        assert members["sam"]["role"] == "OWNER"
        assert members["sam"]["status"] == "ACTIVE"
        assert members["sam"]["created_at"] == NOW.isoformat()
        assert members["alex"]["role"] == "MEMBER"
        assert members["alex"]["status"] == "ACTIVE"
        # `IDN-R47`: a deactivated member is listed, marked as deactivated, and never hidden.
        assert members["robin"]["role"] == "VIEWER"
        assert members["robin"]["status"] == "DEACTIVATED"
        # Nothing about a password is in the answer (`IDN-R17`).
        assert "password" not in listed.text


@pytest.mark.anyio
async def test_IDN_S09_an_owner_makes_a_member_an_owner_and_the_household_holds_two(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S09`, `IDN-R09`, `IDN-R26`: a role change makes a second active Owner, recorded."""
    async with api.signed_in(app) as (client, token):
        alex = await alex_member(database)
        changed = await api.change_role(client, alex, role="OWNER", token=token)

        assert changed.status_code == 200
        assert changed.json()["role"] == "OWNER"
        assert changed.json()["login_name"] == "alex"
        owners = [
            row
            for row in await identity.rows(database, tables.members)
            if row["role"] == "OWNER" and row["status"] == "ACTIVE"
        ]
        assert {row["login_name"] for row in owners} == {"sam", "alex"}
        # `IDN-R51`: the act is in the trail, with the member behind it and the time it happened.
        recorded = await identity.audit_rows(database, "role_change")
        assert len(recorded) == 1
        assert recorded[0]["acting_member_id"] == (await identity.member_row(database, "sam"))["id"]
        assert recorded[0]["at"] == NOW
        assert recorded[0]["details"] == {"login_name": "alex", "from": "MEMBER", "to": "OWNER"}

        # `IDN-R26`, the other way round: `alex` grants the role back, and the household holds one.
        back = await api.change_role(client, alex, role="MEMBER", token=token)
        assert back.status_code == 200
        owners_again = [
            row
            for row in await identity.rows(database, tables.members)
            if row["role"] == "OWNER" and row["status"] == "ACTIVE"
        ]
        assert [row["login_name"] for row in owners_again] == ["sam"]


@pytest.mark.anyio
async def test_IDN_R09_a_role_change_of_a_member_who_is_not_there_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R09`: there is no member with that id, so there is no role to change."""
    async with api.signed_in(app) as (client, token):
        members_before = await identity.rows(database, tables.members)
        refused = await api.change_role(
            client, "00000000-0000-0000-0000-000000000000", role="OWNER", token=token
        )

        assert refused.status_code == 404
        assert refused.json()["error"]["code"] == "member_not_found"
        assert await identity.rows(database, tables.members) == members_before


@pytest.mark.anyio
async def test_IDN_S10_the_only_owner_cannot_change_their_own_role_or_deactivate_themselves(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S10`, `IDN-R10`: both of sam's attempts are refused and sam stays the active Owner."""
    async with api.signed_in(app) as (client, token):
        sam = (await identity.member_row(database, "sam"))["id"]
        own_role = await api.change_role(client, sam, role="MEMBER", token=token)
        own_status = await api.deactivate(client, sam, token=token)

        assert (own_role.status_code, own_role.json()["error"]["code"]) == (409, "self_change")
        assert (own_status.status_code, own_status.json()["error"]["code"]) == (409, "self_change")
        held = await identity.member_row(database, "sam")
        assert (held["role"], held["status"], held["deactivated_at"]) == ("OWNER", "ACTIVE", None)


@pytest.mark.anyio
async def test_IDN_S11_a_member_is_refused_by_role_and_no_record_changes(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S11`, `IDN-R11`, `IDN-R50`: every Owner-only act is refused, with the role named."""
    async with api.signed_in(app) as (_owner, _owner_token):
        sam = (await identity.member_row(database, "sam"))["id"]
        await alex_member(database)
        members_before = await identity.rows(database, tables.members)
        household_before = await identity.the_household(database)

        async with api.joined(app, login_name="alex") as (client, token):
            trail_before = await identity.audit_rows(database)
            role = await api.change_role(client, sam, role="MEMBER", token=token)
            settings = await api.change_household(
                client, name="The Joneses", time_zone="Europe/Paris", token=token
            )
            listing = await api.read_members(client)
            deactivation = await api.deactivate(client, sam, token=token)

            for refused in (role, settings, listing, deactivation):
                assert refused.status_code == 403
                assert refused.json()["error"]["code"] == "forbidden"
                # `IDN-R50`, section 6: the refusal names the role that may act, in words.
                assert "Only an Owner" in refused.json()["error"]["message"]
                assert "MEMBER" not in refused.json()["error"]["message"]
            assert await identity.rows(database, tables.members) == members_before
            assert await identity.the_household(database) == household_before
            assert await identity.audit_rows(database) == trail_before


@pytest.mark.anyio
async def test_IDN_S13_a_member_changes_their_own_name_and_zone_and_not_their_role(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S13`, `IDN-R13`: the two facts a member owns change, and nothing else about them."""
    async with api.signed_in(app) as (_owner, _owner_token):
        alex = await alex_member(database)

        async with api.joined(app, login_name="alex") as (client, token):
            changed = await api.change_me(
                client, display_name="Alexandra", time_zone="Europe/Paris", token=token
            )

            assert changed.status_code == 200
            assert changed.json()["member"]["display_name"] == "Alexandra"
            assert changed.json()["time_zone"] == "Europe/Paris"
            held = await identity.member_row(database, "alex")
            assert (held["display_name"], held["time_zone"]) == ("Alexandra", "Europe/Paris")

            # `IDN-R50` puts the refusal by role before every other check, so a MEMBER asking for
            # their own role is refused as a MEMBER; the self rule of `IDN-R10` is what an Owner
            # meets, and `IDN-S10` is where that is asserted.
            refused = await api.change_role(client, alex, role="OWNER", token=token)
            assert refused.status_code == 403
            assert refused.json()["error"]["code"] == "forbidden"
            assert "Only an Owner" in refused.json()["error"]["message"]
            assert "MEMBER" not in refused.json()["error"]["message"]
            # A body that carries a role at all is not a profile, and changes nothing (`IDN-R13`).
            carrying_role = await api.change_me(
                client,
                display_name="Alexandra",
                time_zone="Europe/Paris",
                token=token,
                role="OWNER",
            )
            assert carrying_role.status_code == 422
            assert (await identity.member_row(database, "alex"))["role"] == "MEMBER"

            cleared = await api.change_me(client, display_name="Alex", time_zone=None, token=token)
            assert cleared.status_code == 200
            assert (await identity.member_row(database, "alex"))["time_zone"] is None
            # With no zone of their own, the member follows the household (`IDN-R13`, `IDN-R48`).
            assert cleared.json()["time_zone"] == HOUSEHOLD_ZONE


@pytest.mark.anyio
async def test_IDN_R48_the_viewer_identity_is_the_household_the_member_the_role_and_the_zone(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R48`: every request is resolved to one identity; a request without one is refused."""
    async with api.signed_in(app) as (client, _token):
        household = await identity.the_household(database)
        answered = await api.read_me(client)

        assert answered.status_code == 200
        body = answered.json()
        assert body["household"]["id"] == str(household["id"])
        assert body["household"]["time_zone"] == HOUSEHOLD_ZONE
        assert body["member"]["login_name"] == "sam"
        assert body["member"]["role"] == "OWNER"
        assert body["time_zone"] == HOUSEHOLD_ZONE, "the house's zone, as sam has none"

        client.cookies.clear()
        unidentifiable = await api.read_me(client)
        assert unidentifiable.status_code == 401
        assert unidentifiable.json()["error"]["code"] == "session_expired"
