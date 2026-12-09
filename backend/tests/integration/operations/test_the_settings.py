"""The household's own settings: `OPS-S25` to `S27` — `OPS-R32` to `OPS-R35`, `OPS-R38`.

The five settings are readable by every member and changeable by an active Owner alone, every change
is recorded with the acting member and both values, and the display time zone is the one setting
whose change takes two steps. This file lives them as a client lives them: the routes are called,
the stored row is read back, and nothing of ours is doubled (`PLAN.md` section 4).

Three things here are decisions rather than quotations, and each is in the slice's note:

- **The settings are read at `GET /api/household`.** `OPS-R35` makes "the settings" readable by
  every member; the request's identity (`IDN-R48`) has already resolved the household, so the read
  is that answer with no role check on it rather than a second query.
- **The change is confirmed with a word in the same body.** `OPS-R33` asks for a confirmation
  *separate from the edit*, and the separate step is the preview the Owner reads first; the body
  carries `confirm_time_zone_change` because a change that is not finished yet has to be refused
  rather than saved.
- **The record's two values are `from` and `to`.** `OPS-R34` names "the old value and the new one";
  the trail has said the same thing in those two keys since slice 1.5 (`IDN-S47`), and one trail
  with two shapes for one idea is how two screens come to disagree about a change.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from starlette.types import ASGIApp

from spendle.identity.domain.audit import SETTINGS_CHANGED_KIND
from spendle.identity.domain.members import Status
from spendle.shared.domain.viewer import Role
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
MINUTE = timedelta(minutes=1)
# The zone setup settles the household in (`api.SETUP_FIELDS`), and the zone it is moved to
# (`OPS-S26`).
NEW_YORK = str(api.SETUP_FIELDS["time_zone"])
CHICAGO = "America/Chicago"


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


async def add(database: TestDatabase, login_name: str, *, role: Role = Role.MEMBER) -> str:
    """A member written straight to the schema, for the roles `OPS-R35` is about."""
    return await identity.add_member(
        database, login_name=login_name, role=role, status=Status.ACTIVE, created_at=NOW
    )


@pytest.mark.anyio
async def test_OPS_S25_every_member_reads_the_settings_and_only_an_owner_changes_them(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`OPS-S25`, `OPS-R32`, `OPS-R35`: three roles read; the two who are not Owners are refused."""
    async with api.signed_in(app) as (owner, owner_token):
        await add(database, "alex")
        await add(database, "rowan", role=Role.VIEWER)

        seen: list[dict[str, object]] = []
        for login_name, role in (("sam", "OWNER"), ("alex", "MEMBER"), ("rowan", "VIEWER")):
            async with api.joined(app, login_name=login_name) as (browser, token):
                read = await api.read_household(browser)

                assert read.status_code == 200, f"{login_name} could not read the settings"
                seen.append(read.json())

                if role == "OWNER":
                    assert owner_token
                    continue
                refused = await api.change_household(
                    browser, name="Somewhere Else", time_zone=CHICAGO, token=token
                )

                # `OPS-R35`, `IDN-R50`: the refusal names the role that may act, in words.
                assert refused.status_code == 403
                assert refused.json()["error"]["code"] == "forbidden"
                assert "Only an Owner" in refused.json()["error"]["message"]
                assert role not in refused.json()["error"]["message"]

        # All three saw the same five settings, and none of the refusals moved one.
        assert seen[0] == seen[1] == seen[2]
        assert seen[0]["name"] == api.SETUP_FIELDS["household_name"]
        assert seen[0]["time_zone"] == NEW_YORK
        assert seen[0]["sync_hour"] == 6
        assert seen[0]["backup_hour"] == 3
        assert seen[0]["detailed_logging"] is False
        stored = await identity.the_household(database)
        assert stored["name"] == api.SETUP_FIELDS["household_name"]
        assert stored["time_zone"] == NEW_YORK
        assert SETTINGS_CHANGED_KIND not in {
            event["kind"] for event in (await api.read_audit(owner)).json()["events"]
        }


@pytest.mark.anyio
async def test_OPS_S26_the_time_zone_change_is_shown_first_and_confirmed_separately(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`OPS-S26`, `OPS-R33`: what moves is shown, and the change is saved only on confirmation."""
    async with api.signed_in(app) as (owner, owner_token):
        preview = await api.preview_time_zone_change(owner, time_zone=CHICAGO)

        assert preview.status_code == 200
        shown = preview.json()
        assert shown["from_zone"] == NEW_YORK
        assert shown["to_zone"] == CHICAGO
        rows = {row["label"]: row for row in shown["moves"]}
        assert set(rows) == {
            "A payment just after midnight lands in a different month",
            "The daily sync hour, in the household's own zone",
            "The backup hour, in the household's own zone",
            "Days left in the month",
        }

        # `SPD-R06`: 06:00 is the household's own hour, so it stays 06:00 while the instant moves,
        # and `today_at` resolves each zone's own offset — 11:00 UTC becomes 12:00 UTC.
        own_hour = rows["The daily sync hour, in the household's own zone"]
        assert own_hour["now"] == "06:00 EST · 11:00 UTC"
        assert own_hour["then"] == "06:00 CST · 12:00 UTC"
        # A month boundary is the household's own midnight, so one instant is two local moments.
        boundary = rows["A payment just after midnight lands in a different month"]
        assert boundary["now"] == "1 Nov 2026, 00:00"
        assert boundary["then"] == "31 Oct 2026, 23:00"

        # Looking changes nothing, and a move that is not confirmed is refused with nothing written.
        unconfirmed = await api.change_household(
            owner,
            name=str(api.SETUP_FIELDS["household_name"]),
            time_zone=CHICAGO,
            token=owner_token,
        )

        assert unconfirmed.status_code == 409
        assert unconfirmed.json()["error"]["code"] == "confirmation_required"
        assert unconfirmed.json()["error"]["field"] == "confirm_time_zone_change"
        assert (await api.read_household(owner)).json()["time_zone"] == NEW_YORK
        assert (await identity.the_household(database))["time_zone"] == NEW_YORK

        confirmed = await api.change_household(
            owner,
            name=str(api.SETUP_FIELDS["household_name"]),
            time_zone=CHICAGO,
            token=owner_token,
            confirm_time_zone_change=True,
        )

        assert confirmed.status_code == 200
        assert confirmed.json()["time_zone"] == CHICAGO
        assert (await identity.the_household(database))["time_zone"] == CHICAGO


@pytest.mark.anyio
async def test_OPS_S27_a_change_is_recorded_with_the_member_the_old_value_and_the_new_one(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`OPS-S27`, `OPS-R34`: one record names the member and both values; no change is no record."""
    async with api.signed_in(app) as (owner, owner_token):
        clock.advance(MINUTE)
        changed = await api.change_household(
            owner,
            name=str(api.SETUP_FIELDS["household_name"]),
            time_zone=NEW_YORK,
            token=owner_token,
            sync_hour=7,
        )

        assert changed.status_code == 200
        assert (await identity.the_household(database))["sync_hour"] == 7

        events = (await api.read_audit(owner)).json()["events"]
        recorded = [event for event in events if event["kind"] == SETTINGS_CHANGED_KIND]

        assert len(recorded) == 1, f"{len(recorded)} settings records, not one"
        assert recorded[0]["member"]["login_name"] == "sam"
        assert recorded[0]["at"] == (NOW + MINUTE).isoformat()
        assert recorded[0]["details"] == {"changes": [{"setting": "sync_hour", "from": 6, "to": 7}]}

        # `OPS-R34` is about changes: one that moves nothing is neither written nor recorded.
        clock.advance(MINUTE)
        nothing = await api.change_household(
            owner,
            name=str(api.SETUP_FIELDS["household_name"]),
            time_zone=NEW_YORK,
            token=owner_token,
            sync_hour=7,
        )

        assert nothing.status_code == 200
        assert len(await identity.audit_rows(database, SETTINGS_CHANGED_KIND)) == 1

        # Two settings in one submission are one act with two rows in it, in `OPS-R32`'s own order.
        clock.advance(MINUTE)
        both = await api.change_household(
            owner,
            name="The Smiths Abroad",
            time_zone=NEW_YORK,
            token=owner_token,
            backup_hour=4,
        )

        assert both.status_code == 200
        last = (await identity.audit_rows(database, SETTINGS_CHANGED_KIND))[-1]
        assert last["details"]["changes"] == [
            {"setting": "name", "from": "The Smiths", "to": "The Smiths Abroad"},
            {"setting": "backup_hour", "from": 3, "to": 4},
        ]


@pytest.mark.anyio
async def test_OPS_R32_the_fifth_setting_is_read_by_every_member_and_changed_only_by_an_owner(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`OPS-R32`, `OPS-R35`, `OPS-R38`: detailed logging is a setting like the other four."""
    async with api.signed_in(app) as (owner, owner_token):
        await add(database, "alex")
        before = (await api.read_household(owner)).json()
        assert before["detailed_logging"] is False

        turned_on = await api.change_household(
            owner,
            name=str(before["name"]),
            time_zone=str(before["time_zone"]),
            token=owner_token,
            detailed_logging=True,
        )

        assert turned_on.status_code == 200
        assert turned_on.json()["detailed_logging"] is True
        assert (await identity.the_household(database))["detailed_logging"] is True

        # `OPS-R35`: a Member sees that the switch is on, though only an Owner could have moved it.
        async with api.joined(app, login_name="alex") as (member, _token):
            read = await api.read_household(member)
            assert read.status_code == 200
            assert read.json()["detailed_logging"] is True

        recorded = await identity.audit_rows(database, SETTINGS_CHANGED_KIND)
        assert len(recorded) == 1
        assert recorded[0]["details"] == {
            "changes": [{"setting": "detailed_logging", "from": False, "to": True}]
        }
