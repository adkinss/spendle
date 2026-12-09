"""An Owner's invitations: making one, reading them, and revoking one: `IDN-R19` to `IDN-R22`.

The real HTTP layer the entrypoint builds, over a database the migrations made, with the clock
handed in (`FCT-R03`). Each scenario is lived as a client lives it, and what a request changed is
read out of the tables rather than trusted from a status code.

Three things in this file are decisions rather than quotations, and each is in the slice's note:

- **An invitation is an Owner's act, and so is the list of them.** `IDN-R11` keeps membership and
  household settings with the Owner, and who may join the household is membership, so a MEMBER
  reading the invitations is refused by role before any row is read (`IDN-R50`).
- **An expired invitation is refused, and not moved to `EXPIRED`.** `IDN-R20`'s state column holds
  what an act wrote, and `EXPIRED` is read from the clock
  (`spendle.identity.domain.links.invitation_state`), which is how slice 1.1 settled it; so an
  expired invitation keeps its `PENDING` row and counts for nothing, which is what `IDN-R22` means
  by *pending*.
- **The refusal of an invitation that is not there is a `404`**, because the household cannot be
  asked for it, while revoking one that is no longer pending is a `409`, because the state is what
  refuses.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from starlette.types import ASGIApp

from spendle.identity.domain.links import INVITATION_LIFETIME
from spendle.identity.domain.members import MAX_MEMBERS, MAX_PENDING_INVITATIONS
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: A token no invitation answers to, which is what a wrong one passed to a write is (`IDN-R41`).
WRONG_TOKEN = "a-token-no-invitation-answers-to"
#: The token of the first invitation a limit test writes, which then ages past its seven days.
FIRST_TOKEN = "the-first-invitation"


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


@pytest.mark.anyio
async def test_IDN_S15_an_owner_creates_an_invitation_and_the_token_is_shown_once(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S15`, `IDN-R19`, `IDN-R20`: one pending invitation, one token, no plaintext stored."""
    async with api.signed_in(app) as (client, token):
        created = await api.create_invitation(client, role="MEMBER", token=token)

        assert created.status_code == 201
        body = created.json()
        assert body["invitation"]["role"] == "MEMBER"
        assert body["invitation"]["state"] == "PENDING"
        assert body["invitation"]["created_at"] == NOW.isoformat()
        assert body["invitation"]["expires_at"] == (NOW + INVITATION_LIFETIME).isoformat()
        assert body["token"]

        held = await identity.invitation_rows(database)
        assert len(held) == 1
        assert held[0]["id"] == body["invitation"]["id"]
        assert held[0]["state"] == "PENDING"
        assert held[0]["accepted_at"] is None
        assert held[0]["created_by_member_id"] == (await identity.member_row(database, "sam"))["id"]
        # `IDN-R20`: a hash of the token is stored, and the token itself is in no column at all.
        assert held[0]["token_hash"] == identity.digest_of(database, body["token"])
        assert body["token"] not in " | ".join(str(value) for value in held[0].values())
        # `IDN-R51`: the act is in the trail, with the member behind it and the time it happened.
        recorded = await identity.audit_rows(database, "invitation_created")
        assert len(recorded) == 1
        assert recorded[0]["acting_member_id"] == held[0]["created_by_member_id"]
        assert recorded[0]["at"] == NOW
        assert recorded[0]["details"] == {"role": "MEMBER"}

        # The Owner reads back what they made, and no token is in that answer either (`IDN-R20`).
        listed = await api.read_invitations(client)
        assert listed.status_code == 200
        assert listed.json()["invitations"] == [body["invitation"]]
        assert body["token"] not in listed.text


@pytest.mark.anyio
async def test_IDN_S14_a_household_of_twenty_five_cannot_invite_a_twenty_sixth(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S14`, `IDN-R08`, `IDN-R22`: a full household invites nobody, and stores nothing."""
    async with api.signed_in(app) as (client, token):
        for index in range(MAX_MEMBERS - 1):
            await identity.add_member(database, login_name=f"member{index}", created_at=NOW)
        assert await identity.count(database, "members") == MAX_MEMBERS

        refused = await api.create_invitation(client, role="VIEWER", token=token)

        assert refused.status_code == 409
        assert refused.json()["error"]["code"] == "invitation_limit"
        assert await identity.count(database, "invites") == 0


@pytest.mark.anyio
async def test_IDN_S21_fifty_pending_invitations_are_the_limit_and_a_dead_one_frees_a_slot(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S21`, `IDN-R22`: the 51st is refused, and one that is not pending is not counted."""
    async with api.signed_in(app) as (client, token):
        links = [FIRST_TOKEN, *(f"invite-{index}" for index in range(1, MAX_PENDING_INVITATIONS))]
        for link in links:
            await identity.add_invitation(database, token=link, created_at=NOW - timedelta(days=1))
        refused = await api.create_invitation(client, role="MEMBER", token=token)

        assert refused.status_code == 409
        assert refused.json()["error"]["code"] == "invitation_limit"
        assert await identity.count(database, "invites") == MAX_PENDING_INVITATIONS

        # One of the fifty reached its seven days, so it is not a pending invitation any more, and
        # the list says so (`IDN-R21`) even though the row still reads `PENDING`.
        await identity.age_invitation(
            database, token=FIRST_TOKEN, created_at=NOW - INVITATION_LIFETIME
        )
        created = await api.create_invitation(client, role="VIEWER", token=token)

        assert created.status_code == 201
        assert await identity.count(database, "invites") == MAX_PENDING_INVITATIONS + 1
        listed = await api.read_invitations(client)
        states = {entry["id"]: entry["state"] for entry in listed.json()["invitations"]}
        expired = await identity.invitation_row(database, FIRST_TOKEN)
        assert states[str(expired["id"])] == "EXPIRED"
        assert states[created.json()["invitation"]["id"]] == "PENDING"

        # A revoked invitation is not pending either, so revoking one makes room for another.
        revoked = await api.revoke_invitation(
            client, created.json()["invitation"]["id"], token=token
        )
        assert revoked.status_code == 200
        again = await api.create_invitation(client, role="MEMBER", token=token)
        assert again.status_code == 201
        assert await identity.count(database, "invites") == MAX_PENDING_INVITATIONS + 2


@pytest.mark.anyio
async def test_IDN_R21_revoking_an_invitation_stops_it_and_is_recorded(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R21`, `IDN-R51`: a revoked invitation is `REVOKED` in the row and in the trail."""
    async with api.signed_in(app) as (client, token):
        created = await api.create_invitation(client, role="MEMBER", token=token)
        invite_id = created.json()["invitation"]["id"]

        revoked = await api.revoke_invitation(client, invite_id, token=token)

        assert revoked.status_code == 200
        assert revoked.json()["state"] == "REVOKED"
        held = await identity.invitation_row(database, created.json()["token"])
        assert held["state"] == "REVOKED"
        recorded = await identity.audit_rows(database, "invitation_revoked")
        assert len(recorded) == 1
        assert recorded[0]["at"] == NOW
        assert recorded[0]["details"] == {"invitation_id": invite_id}

        # Only a pending invitation can be revoked, and the state is what refuses a second one.
        twice = await api.revoke_invitation(client, invite_id, token=token)
        assert twice.status_code == 409
        assert twice.json()["error"]["code"] == "conflict"


@pytest.mark.anyio
async def test_IDN_R21_revoking_an_invitation_that_is_not_there_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R21`: an id that names no invitation of this household is a `404`."""
    async with api.signed_in(app) as (client, token):
        before = await identity.invitation_rows(database)
        refused = await api.revoke_invitation(
            client, "00000000-0000-0000-0000-000000000000", token=token
        )

        assert refused.status_code == 404
        assert refused.json()["error"]["code"] == "invite_not_found"
        assert await identity.invitation_rows(database) == before


@pytest.mark.anyio
async def test_IDN_R26_an_invitation_may_not_carry_the_owner_role(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R26`: ownership is granted by a role change, never handed out by a link."""
    async with api.signed_in(app) as (client, token):
        refused = await api.create_invitation(client, role="OWNER", token=token)

        assert refused.status_code == 422
        assert refused.json()["error"]["code"] == "invitation_role"
        assert await identity.count(database, "invites") == 0
        assert await identity.audit_rows(database, "invitation_created") == []


@pytest.mark.anyio
async def test_IDN_S11_a_member_may_not_invite_and_nothing_is_stored(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S11`, `IDN-R11`, `IDN-R50`: the invitation clause of the scenario, refused by role."""
    async with api.signed_in(app) as (_owner, _owner_token):
        await identity.add_member(database, login_name="alex", created_at=NOW)

        async with api.joined(app, login_name="alex") as (client, token):
            trail_before = await identity.audit_rows(database)
            made = await api.create_invitation(client, role="MEMBER", token=token)
            listing = await api.read_invitations(client)

            for refused in (made, listing):
                assert refused.status_code == 403
                assert refused.json()["error"]["code"] == "forbidden"
                # `IDN-R50`, section 6: the refusal names the role that may act, in words.
                assert "Only an Owner" in refused.json()["error"]["message"]
                assert "MEMBER" not in refused.json()["error"]["message"]
            assert await identity.count(database, "invites") == 0
            assert await identity.audit_rows(database) == trail_before


@pytest.mark.anyio
async def test_IDN_R41_an_invitation_without_the_session_token_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R41`: a write without the page's token changes nothing, whichever write it is."""
    async with api.signed_in(app) as (client, _token):
        missing = await api.create_invitation(client, role="MEMBER", token=None)
        wrong = await api.create_invitation(client, role="MEMBER", token=WRONG_TOKEN)

        for refused in (missing, wrong):
            assert refused.status_code == 403
            assert refused.json()["error"]["code"] == "cross_site_refused"
        assert await identity.count(database, "invites") == 0
