"""The narration settings, as a client lives them: `LLM-S01`, `S02`, `S04`, `S05`, `S06` (slice
10.2).

The routes are called, the stored row is read straight out of the table, and the provider a test
points the environment at is the local fake of `LLM-R27` — so "no request has been made" is a fact
about a real server rather than about a function nobody called (`PLAN.md` section 4).

**Two things this file deliberately does not hold.** `LLM-S04`'s other half — turning narration on,
carrying the fingerprint of the payload the Owner was shown — belongs to slice 10.3, because `D34`'s
check builds the payload again and the payload is that slice's work; what is held here is that an
Owner cannot turn it on *before* the preview. `LLM-S07`'s page half needs a narration to request
(10.4) and a card to fail inside (10.6). And `LLM-S03`'s refusal has no route yet: the narration a
limit is reached by is asked for in slice 10.4, so the rule is driven through its own use case over
the real database, which is the same arrangement slice 9.3's job machinery had until 9.4 wired the
jobs to it.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from starlette.types import ASGIApp

from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.identity.adapters.households import SqlHouseholds
from spendle.identity.domain.members import Status
from spendle.narration.adapters.database import create_database as create_narration_database
from spendle.narration.application.settings import RequireRoomForANarration
from spendle.narration.domain.errors import DailyLimitReached
from spendle.narration.domain.settings import SETTINGS_CHANGED_KIND
from spendle.shared.adapters.encryption import AesGcmCipher
from spendle.shared.domain.viewer import Role
from tests.support import api, identity, narration
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.llm_fake import FakeModel
from tests.support.llm_fake.server import MODEL_NAME

#: 29 Nov 2026, 12:00 UTC — 07:00 in New York, so the household's own day is well under way and the
#: limit of `LLM-R10` counts this day rather than UTC's.
NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
MINUTE = timedelta(minutes=1)
#: `SPD-R06`: 30 Nov 2026, 00:00 in New York, which is 05:00 UTC — when today's limit resets.
THE_RESET = datetime(2026, 11, 30, 5, 0, tzinfo=UTC)
#: A key of the shape an OpenAI-style service issues, which is not one and is not used anywhere.
THE_KEY = "sk-not-a-real-key-1a2b3c"
NEW_YORK = str(api.SETUP_FIELDS["time_zone"])


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database, clock=clock)


async def add(database: TestDatabase, login_name: str, *, role: Role = Role.MEMBER) -> str:
    """A member written straight to the schema, for the roles `LLM-R02` is about."""
    return await identity.add_member(
        database, login_name=login_name, role=role, status=Status.ACTIVE, created_at=NOW
    )


def the_limit_check(database: TestDatabase, *, clock: FixedClock) -> RequireRoomForANarration:
    """`LLM-R10`'s rule over this file's database, built the way the composition root builds it.

    The same adapters the application is assembled with — the area's own database, the cipher, the
    resolver of `LLM-R07` and the identity area's reader of the household's zone — so what is held
    here is the rule as a request will meet it in slice 10.4 rather than a second arrangement of it.
    """
    return RequireRoomForANarration(
        database=create_narration_database(
            database.url,
            trail=SqlAuditTrail,
            cipher=AesGcmCipher(api.settings_for(database).encryption_key),
            households=SqlHouseholds,
        ),
        clock=clock,
    )


@pytest.mark.anyio
async def test_LLM_S01_narration_is_off_in_a_new_install_and_no_request_is_made(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`LLM-S01`, `LLM-R01`, `LLM-R03`: off, the environment's own defaults, and nothing sent.

    The base URL the environment seeds is the fake provider's own address, so "no outbound request
    has been made" is read off a real server that would have answered one: the switch, and not the
    environment, is what decides whether Spendle calls anything (`D31`).
    """
    with FakeModel() as provider:
        app = api.app_on(
            database,
            clock=clock,
            LLM_BASE_URL=provider.base_url,
            LLM_MODEL=MODEL_NAME,
            LLM_DAILY_LIMIT="7",
        )
        async with api.signed_in(app) as (owner, _token):
            read = await api.read_narration_settings(owner)

            assert read.status_code == 200, "the settings could not be read on a new install"
            shown = read.json()
            assert shown["enabled"] is False
            assert shown["base_url"] == provider.base_url
            assert shown["model"] == MODEL_NAME
            assert shown["daily_limit"] == 7
            assert shown["api_key_saved"] is False

        assert provider.requests == (), "a request reached the provider while narration is off"

    assert await narration.settings_row(database) is None, "a new install wrote a settings row"


@pytest.mark.anyio
async def test_LLM_S02_a_member_and_a_viewer_are_refused_and_nothing_changes(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-S02`, `LLM-R02`: both are refused by role, for the switch and for a setting alike.

    Reading is not refused: the approved settings screen draws the same page for a Member, and what
    `LLM-R02` reserves to an Owner is turning it on or off and changing a setting.
    """
    async with api.signed_in(app) as (owner, _owner_token):
        await add(database, "alex")
        await add(database, "rowan", role=Role.VIEWER)
        before = (await api.read_narration_settings(owner)).json()

        for login_name, role in (("alex", "MEMBER"), ("rowan", "VIEWER")):
            async with api.joined(app, login_name=login_name) as (browser, token):
                read = await api.read_narration_settings(browser)

                assert read.status_code == 200, f"{login_name} could not read the settings"
                assert read.json() == before

                for attempt in (
                    api.change_narration_settings(
                        browser, token=token, base_url="https://api.example.com/v1"
                    ),
                    api.change_narration_settings(browser, token=token, enabled=True),
                    api.change_narration_settings(browser, token=token, daily_limit=100),
                ):
                    refused = await attempt

                    # `LLM-R02`, `IDN-R50`: the refusal names the role that may not change one.
                    assert refused.status_code == 403
                    assert refused.json()["error"]["code"] == "forbidden"
                    assert role in refused.json()["error"]["message"]

        assert (await api.read_narration_settings(owner)).json() == before
        assert await narration.settings_row(database) is None, "a refused change was written"
        assert await identity.audit_rows(database, SETTINGS_CHANGED_KIND) == []


@pytest.mark.anyio
async def test_LLM_S04_an_owner_cannot_turn_narration_on_before_the_preview(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-S04`, `LLM-R04`: the switch is not the way in, and a refusal writes nothing.

    The other half of this scenario — turning it on with the fingerprint of the payload the Owner
    was shown — arrives with the preview itself in slice 10.3, because `D34` has the server build
    the body again to check the fingerprint against, and building the body is that slice's work.
    """
    async with api.signed_in(app) as (owner, owner_token):
        refused = await api.change_narration_settings(owner, token=owner_token, enabled=True)

        assert refused.status_code == 409
        assert refused.json()["error"]["code"] == "payload_preview_not_confirmed"
        assert refused.json()["error"]["field"] == "enabled"
        assert "preview" in refused.json()["error"]["message"]
        assert (await api.read_narration_settings(owner)).json()["enabled"] is False
        assert await narration.settings_row(database) is None
        assert await identity.audit_rows(database, SETTINGS_CHANGED_KIND) == []


@pytest.mark.anyio
async def test_LLM_S05_the_key_is_stored_encrypted_never_returned_and_recorded_without_it(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`LLM-S05`, `LLM-R05`, `LLM-R08`: no route answers with it, the row is ciphertext, the trail
    says a key was saved and never what it is.

    The stored column is read straight out of the table and opened with the instance's own cipher,
    which is the only thing that can read it (`SYN-R09`): "it is encrypted" is shown by decrypting
    it back to the key that was typed, not by a prefix on a string.
    """
    async with api.signed_in(app) as (owner, owner_token):
        clock.advance(MINUTE)
        saved = await api.change_narration_settings(
            owner,
            token=owner_token,
            base_url="https://api.example.com/v1",
            model="example-small",
            api_key=THE_KEY,
            daily_limit=10,
        )

        assert saved.status_code == 200
        assert saved.json()["api_key_saved"] is True
        assert THE_KEY not in saved.text, "the route that saved the key answered with it"
        assert THE_KEY not in (await api.read_narration_settings(owner)).text
        assert THE_KEY not in (await api.read_audit(owner)).text

        stored = await narration.settings_row(database)
        assert stored is not None
        assert stored["api_key_encrypted"] != THE_KEY
        assert stored["api_key_encrypted"].startswith("v1.")
        assert THE_KEY not in stored["api_key_encrypted"]
        cipher = AesGcmCipher(api.settings_for(database).encryption_key)
        assert cipher.decrypt(stored["api_key_encrypted"]) == THE_KEY

        recorded = await identity.audit_rows(database, SETTINGS_CHANGED_KIND)
        assert len(recorded) == 1, f"{len(recorded)} records for one act"
        assert recorded[0]["details"] == {
            "changes": [
                {"setting": "base_url", "from": "", "to": "https://api.example.com/v1"},
                {"setting": "model", "from": "", "to": "example-small"},
                {"setting": "api_key", "from": False, "to": True},
                {"setting": "daily_limit", "from": 20, "to": 10},
            ]
        }
        assert THE_KEY not in str(recorded[0]["details"])


@pytest.mark.anyio
async def test_LLM_S06_the_address_rule_is_applied_when_a_setting_is_saved(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`LLM-S06`, `LLM-R07`: https is accepted, a public `http` address is refused, a local one is
    accepted — and a refused address leaves the setting as it was.

    The addresses are literals, so the rule is met without a name to resolve: what a name resolves
    to is the resolver's answer, and the rule about the answers is held in
    `tests/unit/narration/test_settings.py`.
    """
    async with api.signed_in(app) as (owner, owner_token):
        accepted = await api.change_narration_settings(
            owner, token=owner_token, base_url="https://api.example.com/v1"
        )

        assert accepted.status_code == 200
        assert accepted.json()["base_url"] == "https://api.example.com/v1"

        refused = await api.change_narration_settings(
            owner, token=owner_token, base_url="http://8.8.8.8/v1"
        )

        assert refused.status_code == 422
        assert refused.json()["error"]["code"] == "base_url_not_allowed"
        assert refused.json()["error"]["field"] == "base_url"
        assert "8.8.8.8" in refused.json()["error"]["message"]
        assert "https" in refused.json()["error"]["message"]

        still = (await api.read_narration_settings(owner)).json()
        assert still["base_url"] == "https://api.example.com/v1", "a refused address was saved"

        for local in ("http://192.168.1.50:11434/v1", "http://127.0.0.1:11434/v1"):
            kept = await api.change_narration_settings(owner, token=owner_token, base_url=local)

            assert kept.status_code == 200, f"{local} is a local address and was refused"
            assert kept.json()["base_url"] == local

        # `LLM-R05`: one record per change, and the refused address left none.
        assert len(await identity.audit_rows(database, SETTINGS_CHANGED_KIND)) == 3


@pytest.mark.anyio
async def test_LLM_S03_the_twenty_first_narration_of_the_day_is_refused_with_when_it_resets(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`LLM-S03`, `LLM-R10`: twenty a day, the twenty-first refused, and the day is the household's.

    The rows are written straight into the table, because the act that writes one is a narration
    being asked for, which is slice 10.4's: what is held here is the rule those rows are counted by.
    Yesterday's calls are the previous day's, which is the whole point of `SPD-R06` here — at 07:00
    in New York, UTC's day is the household's day, so a count taken over UTC's day would refuse the
    household one call too early.
    """
    async with api.signed_in(app) as (_owner, _token):
        household = str((await identity.the_household(database))["id"])
        member_id = str((await identity.member_row(database, "sam"))["id"])
        await narration.add_settings(
            database,
            household_id=household,
            enabled=True,
            base_url="http://127.0.0.1:11434/v1",
            model=MODEL_NAME,
            daily_limit=20,
        )
        for _ in range(19):
            await narration.add_call(database, household_id=household, member_id=member_id, at=NOW)
        await narration.add_call(
            database, household_id=household, member_id=member_id, at=NOW - timedelta(days=1)
        )

        limit = the_limit_check(database, clock=clock)
        await limit(household_id=household)

        await narration.add_call(database, household_id=household, member_id=member_id, at=NOW)

        with pytest.raises(DailyLimitReached) as refused:
            await limit(household_id=household)

        assert "20" in str(refused.value), "the refusal does not name the limit"
        assert "30 Nov 2026, 00:00" in str(refused.value), "the refusal does not name the reset"
        assert refused.value.details() == {"resets_at": THE_RESET.isoformat()}
        assert str(api.SETUP_FIELDS["time_zone"]) == NEW_YORK, "the zone these tests assume moved"
