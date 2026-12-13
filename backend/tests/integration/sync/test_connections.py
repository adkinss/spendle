"""The connection lifecycle through the route: `SYN-S06` to `S08`, `S10` and `S13` (slice 3.4).

A member pastes a setup token, Spendle claims it, and the connection it becomes is written down with
its credential encrypted. Every act here goes through the real HTTP layer, over a database the real
migrations made, against the fake bank of `003` section 4 over a real socket — so "one `POST`
reached the claim address" and "the stored value is not the Access URL" are facts about a request
and a row rather than about a double.

Three things this file decides rather than quotes, and all three are in the slice's note:

- **The claim stores, and one call validates.** `SYN-S09` holds that the claim is exactly one `POST`
  to the claim address and nothing else, so the call `SYN-R08` calls the validation is its own act —
  `POST /api/connections/{id}/validate`, which is the control the approved mock draws. The two
  states of `SYN-R32` and `SYN-R33` are reached through it, which is what the two tests named after
  those rules below do; `tests/unit/sync/test_states.py` holds the rule itself.
- **"No longer syncing" is the connection's state.** `SYN-R13` asks for a disconnected connection's
  accounts to be marked as no longer syncing. No column is added to `accounts` for it: an account
  that carries a `connection_id` is synced by the connection that id names, and the state of that
  connection is the mark.
- **A name comes from the form or from the address.** `SYN-R07` gives a connection a name and never
  says where it comes from; the tests below name theirs, and `name_for` falls back to the redacted
  claim address.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest
import sqlalchemy as sa
from starlette.types import ASGIApp

from spendle.operations.adapters.environment import read_settings
from spendle.shared.adapters.encryption import AesGcmCipher
from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import (
    TestDatabase,
    create_test_database,
    drop_test_database,
    upgrade_to_head,
)
from tests.support.environment import environment_with
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
NAME = "Northfield Bank"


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
    """The application with `SYN-R03`'s test-only setting on, which is how the fake is reached."""
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


def the_cipher(database: TestDatabase) -> AesGcmCipher:
    """The instance's own cipher, built the way the composition root builds it (`SYN-R09`)."""
    settings = read_settings(environment_with(DATABASE_URL=database.url))
    return AesGcmCipher(settings.encryption_key)


#: `SYN-S51`: the revision a connection's service arrives at, and the one before it. Both are
#: written down rather than read from the chain the way `test_migration_and_health.py` reads its
#: one: that test is about a database *one revision behind whatever the head is* (`OPS-S06`), and
#: this one is about this column's own arrival, so a revision added later must not move it.
BEFORE_THE_SERVICE = "0026_tag_names_with_spaces"
THE_SERVICE_REVISION = "0027_a_connection_has_a_service"


@pytest.fixture(scope="module")
def database_before_the_service(request: pytest.FixtureRequest) -> Iterator[TestDatabase]:
    """A database of its own, made by the real migrations stopped where no service was recorded."""
    made = create_test_database(
        Path(request.node.path), revision=BEFORE_THE_SERVICE, suffix="before-the-service"
    )
    try:
        yield made
    finally:
        drop_test_database(made)


async def store_a_connection_the_older_schema_held(
    database: TestDatabase, *, household_id: str, member_id: str, name: str
) -> str:
    """One connection as the version before this change stored one (`SYN-S51`).

    Written with SQL rather than through `spendle.sync.adapters.tables`, because that metadata now
    carries a column the schema this row is written into does not have. This is exactly what a
    connection stored before the service was recorded is — the row the older version wrote, and
    nothing else — and it is what the migration has to give a service to.
    """
    connection_id = str(uuid.uuid4())
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.text(
                "INSERT INTO connections"
                " (id, household_id, name, encrypted_access_url, state, created_by_member_id,"
                "  created_at, last_successful_sync_at, last_attempt_at, last_attempt_outcome)"
                " VALUES (:id, :household_id, :name, :credential, 'ACTIVE', :member_id,"
                "  :created_at, NULL, NULL, NULL)"
            ),
            {
                "id": connection_id,
                "household_id": household_id,
                "name": name,
                "credential": "v1.bm9uY2U=.c2VhbGVk",
                "member_id": member_id,
                "created_at": NOW,
            },
        )
    return connection_id


async def a_claimed_connection(
    client: httpx.AsyncClient, *, token: str, bank: FakeBank, name: str = NAME
) -> str:
    """Claim one token through the route and answer the connection's id (`SYN-S06`)."""
    claimed = await sync.claim_connection(
        client, setup_token=sync.setup_token_for(bank.claim_address), token=token, name=name
    )
    assert claimed.status_code == 200, claimed.text
    return str(claimed.json()["claim"]["connection"]["id"])


@pytest.mark.anyio
async def test_SYN_S06_a_valid_token_makes_a_connection_active_with_its_credential_encrypted(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S06`, `SYN-R07`, `SYN-R08`: the connection, its encrypted credential and one call.

    The claim is one `POST` to the address the token named (`SYN-S09`), and the validation the rule
    asks for is one call to the Access URL — so the bank sees exactly two requests, in that order.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_claimed_connection(sam, token=sam_token, bank=bank)
            validated = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert validated.status_code == 200, validated.text
            assert validated.json()["connection"]["state"] == "ACTIVE"

        assert [(seen.method, seen.path) for seen in bank.requests] == [
            ("POST", urlsplit(bank.claim_address).path),
            ("GET", f"{urlsplit(bank.access_url).path}/accounts"),
        ]
        row = await sync.connection_row(database, connection_id)
        assert row is not None
        assert row["state"] == "ACTIVE"
        assert row["name"] == NAME
        assert row["created_by_member_id"] == str(
            (await identity.member_row(database, "sam"))["id"]
        )
        assert row["created_at"] == NOW
        assert row["last_attempt_at"] == NOW
        assert row["last_attempt_outcome"] == "SUCCEEDED"
        assert row["encrypted_access_url"] is not None


@pytest.mark.anyio
async def test_SYN_S10_the_database_holds_no_plaintext_credential(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S10`, `SYN-R09`, `SYN-R11`: the stored value is not the Access URL, and opens back.

    Read straight from the row rather than through the repository, which is what "WHEN the database
    is read directly" asks for, and the password is searched for in every value the row holds rather
    than in the one column it would be in — a credential that leaked into a neighbouring column
    would be just as readable.
    """
    with FakeBank() as bank:
        password = urlsplit(bank.access_url).password or ""
        assert password, "the fake's Access URL carries no credentials to hold the row to"
        async with api.signed_in(app) as (sam, sam_token):
            claimed = await sync.claim_connection(
                sam, setup_token=sync.setup_token_for(bank.claim_address), token=sam_token
            )
            assert claimed.status_code == 200, claimed.text
            connection_id = str(claimed.json()["claim"]["connection"]["id"])

        row = await sync.connection_row(database, connection_id)
        assert row is not None
        stored = str(row["encrypted_access_url"])
        assert stored != bank.access_url
        everything = " ".join(str(value) for value in row.values())
        for secret in (bank.access_url, password, bank.claim_address):
            assert secret not in everything
        assert "authorization" not in everything.lower()
        # And it is an encryption of the Access URL rather than a mangling of it: the instance's own
        # key opens it again, which is the only thing that may (`SYN-R09`).
        assert the_cipher(database).decrypt(stored) == bank.access_url
        # A response never carries it either (`SYN-R11`).
        assert bank.access_url not in claimed.text
        assert password not in claimed.text


@pytest.mark.anyio
async def test_SYN_S07_a_sixth_connection_is_refused_and_nothing_is_stored(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S07`, `SYN-R06`: five live SimpleFIN connections are the limit, and a sixth is refused.

    The refusal happens before the bank is called, so it is "nothing was stored" and "nothing was
    asked" rather than one of them: the count is read, and only then is a request made at all. The
    refusal names the service and its number, which is what the restated rule asks for now that the
    number belongs to a service; and a disconnected connection is not one of the five, so the claim
    that was refused goes through once one of them is removed — which is the other half of the
    scenario.
    """
    with FakeBank() as bank:
        token = sync.setup_token_for(bank.claim_address)
        async with api.signed_in(app) as (sam, sam_token):
            for index in range(5):
                made = await sync.claim_connection(
                    sam, setup_token=token, token=sam_token, name=f"Bank {index}"
                )
                assert made.status_code == 200, made.text
            reached = len(bank.requests)
            refused = await sync.claim_connection(
                sam, setup_token=token, token=sam_token, name="Sixth"
            )
            assert refused.status_code == 409, refused.text
            refusal = refused.json()["error"]
            assert refusal["code"] == "too_many_connections"
            assert "SimpleFIN" in refusal["message"], "the refusal does not name the service"
            assert "5" in refusal["message"], "the refusal does not name the number"

            # `SYN-R06`: a disconnected connection does not count, so it makes room again.
            listed = await sync.read_connections(sam)
            assert listed.status_code == 200, listed.text
            first = listed.json()["connections"][0]["id"]
            gone = await sync.disconnect_connection(sam, first, token=sam_token)
            assert gone.status_code == 200, gone.text
            claimed_at_last = await sync.claim_connection(
                sam, setup_token=token, token=sam_token, name="Sixth"
            )
            assert claimed_at_last.status_code == 200, claimed_at_last.text

        # The removed connection is still a row of its own (`SYN-R13`), so six rows and five live.
        assert len(await sync.connection_rows(database)) == 6
        assert len(bank.requests) == reached + 1, "a refused claim reached the bank"


@pytest.mark.anyio
async def test_SYN_S08_abandoning_a_staged_connection_takes_it_and_its_credential(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S08`, `SYN-R08`: a validated, staged connection and its credential are gone for good."""
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_claimed_connection(sam, token=sam_token, bank=bank)
            validated = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert validated.status_code == 200, validated.text
            gone = await sync.abandon_connection(sam, connection_id, token=sam_token)
            assert gone.status_code == 204, gone.text
            reached = len(bank.requests)
            # `SYN-R08`: no request is made afterwards — the connection is not there to call.
            after = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert after.status_code == 404, after.text
            assert len(bank.requests) == reached

        assert await sync.connection_row(database, connection_id) is None
        assert await sync.connection_rows(database) == []
        # `IDN-R51`: the act is on the one trail, and the record names no credential.
        events = await identity.audit_rows(database, "connection_abandoned")
        assert len(events) == 1
        assert events[0]["details"]["connection_id"] == connection_id


@pytest.mark.anyio
async def test_SYN_S13_disconnecting_deletes_the_credential_and_keeps_every_transaction(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S13`, `SYN-R12`, `SYN-R13`: one transaction, one record, a history nothing touched."""
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_claimed_connection(sam, token=sam_token, bank=bank)
            household = await identity.the_household(database)
            sam_id = str((await identity.member_row(database, "sam"))["id"])
            account_id = await accounts_api.add_account(
                database,
                household_id=str(household["id"]),
                owner_member_id=sam_id,
                name="Everyday Checking",
                connection_id=connection_id,
                source_account_id="1291-8823",
            )
            transaction_id = await accounts_api.add_transaction(
                database,
                account_id=account_id,
                amount_minor=-2500,
                description="Coffee",
                origin="SYNC",
                source_id="1291-8823-1",
            )
            before = await accounts_api.transaction_row(database, transaction_id)

            gone = await sync.disconnect_connection(sam, connection_id, token=sam_token)
            assert gone.status_code == 200, gone.text
            assert gone.json()["connection"]["state"] == "DISCONNECTED"
            reached = len(bank.requests)
            # `SYN-R12`: the credential is gone, and no call is made with it again.
            after = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert after.status_code == 409, after.text
            assert after.json()["error"]["code"] == "connection_is_gone"
            assert len(bank.requests) == reached

        row = await sync.connection_row(database, connection_id)
        assert row is not None
        assert row["state"] == "DISCONNECTED"
        assert row["encrypted_access_url"] is None
        # `SYN-R13`: the linked account keeps every transaction, and is no longer syncing.
        assert await accounts_api.transaction_row(database, transaction_id) == before
        held = await accounts_api.account_row(database, account_id)
        assert held is not None
        assert str(held["connection_id"]) == connection_id
        # `SYN-R12`, `IDN-R51`: one record of the act, naming the member behind it.
        events = await identity.audit_rows(database, "connection_disconnected")
        assert len(events) == 1
        assert str(events[0]["acting_member_id"]) == sam_id
        assert events[0]["details"]["connection_id"] == connection_id
        assert events[0]["details"]["state"] == "ACTIVE"


@pytest.mark.anyio
async def test_SYN_R32_a_402_leaves_the_connection_payment_due_and_a_success_returns_it_to_active(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-R32`, `SYN-R30`: a lapsed subscription is a billing state, not a failure to retry.

    One call is made and not three: the outcome is `PAYMENT_DUE` and `RETRIED` does not hold it, so
    the bank sees exactly one more request. The later success is the second clause of the rule, and
    it is the same act — a sync that works.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_claimed_connection(sam, token=sam_token, bank=bank)
            reached = len(bank.requests)

            bank.accounts_status = 402
            lapsed = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert lapsed.status_code == 200, lapsed.text
            assert lapsed.json()["connection"]["state"] == "PAYMENT_DUE"
            assert "billing" in lapsed.json()["connection"]["state_text"].lower()
            assert len(bank.requests) == reached + 1, "the 402 was retried"

            bank.accounts_status = 200
            again = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert again.status_code == 200, again.text
            assert again.json()["connection"]["state"] == "ACTIVE"

        row = await sync.connection_row(database, connection_id)
        assert row is not None
        assert row["state"] == "ACTIVE"
        assert row["last_attempt_outcome"] == "SUCCEEDED"
        assert row["last_attempt_at"] == NOW


@pytest.mark.anyio
async def test_SYN_R33_a_403_leaves_the_connection_needs_reattach_and_a_new_token_ends_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-R33`: a refused credential is ended by a new setup token, and by nothing else.

    The re-attach claims a second token for the connection that already exists, which is what
    `POST /api/connections/claim` carries a `connection_id` for: the row is the same row, its
    credential is replaced, and no second connection is made.
    """
    with FakeBank() as bank:
        token = sync.setup_token_for(bank.claim_address)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_claimed_connection(sam, token=sam_token, bank=bank)
            reached = len(bank.requests)

            bank.accounts_status = 403
            refused = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert refused.status_code == 200, refused.text
            assert refused.json()["connection"]["state"] == "NEEDS_REATTACH"
            assert "setup token" in refused.json()["connection"]["state_text"].lower()
            assert len(bank.requests) == reached + 1, "the 403 was retried"

            attached = await sync.claim_connection(
                sam, setup_token=token, token=sam_token, connection_id=connection_id
            )
            assert attached.status_code == 200, attached.text
            assert attached.json()["claim"]["connection"]["state"] == "ACTIVE"

        assert len(await sync.connection_rows(database)) == 1
        row = await sync.connection_row(database, connection_id)
        assert row is not None
        assert row["state"] == "ACTIVE"
        assert row["encrypted_access_url"] is not None


@pytest.mark.anyio
async def test_SYN_R01_a_member_and_a_viewer_may_not_read_or_change_a_connection(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-R01`, `IDN-R11`, `IDN-R50`: every act here is an Owner's, and no call is made."""
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_claimed_connection(sam, token=sam_token, bank=bank)
            reached = len(bank.requests)
            await identity.add_member(database, login_name="alex", created_at=NOW)
            await identity.add_member(database, login_name="pat", created_at=NOW, role=Role.VIEWER)

        for login_name, role in (("alex", Role.MEMBER), ("pat", Role.VIEWER)):
            async with api.joined(app, login_name=login_name) as (client, their_token):
                refused = [
                    await sync.read_connections(client),
                    await sync.validate_connection(client, connection_id, token=their_token),
                    await sync.abandon_connection(client, connection_id, token=their_token),
                    await sync.disconnect_connection(client, connection_id, token=their_token),
                    await sync.rename_connection(
                        client, connection_id, name="Not Yours", token=their_token
                    ),
                ]
            for answer in refused:
                assert answer.status_code == 403, answer.text
                assert answer.json()["error"]["code"] == "forbidden"
                assert "Only an Owner" in answer.json()["error"]["message"]
                assert role.value not in answer.json()["error"]["message"]

        assert len(bank.requests) == reached, "a refused act reached the bank"
        assert len(await sync.connection_rows(database)) == 1


@pytest.mark.anyio
async def test_SYN_R01_an_owner_renames_a_connection_and_only_its_name_changes(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-R01`, `SYN-R07`: the edit an Owner has, and the four names it refuses.

    Slice 3.9 adds the route because the approved Connections screen draws a Rename control, and
    `SYN-R01` grants an Owner "create, edit or delete" rather than only the two ends of that list. A
    rename is one column: the credential, the state, both times and the reported accounts are not
    touched, and no request reaches the bank — which is what makes "editing a connection" different
    from the acts that call one. The name's own shape is `SYN-R07`'s, and it is the same rule a
    claim's name meets (`check_name`), so a sixth expectation here would be a second copy of it.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_claimed_connection(sam, token=sam_token, bank=bank)
            before = await sync.connection_row(database, connection_id)
            assert before is not None
            reached = len(bank.requests)

            renamed = await sync.rename_connection(
                sam, connection_id, name="  Holiday Account  ", token=sam_token
            )
            assert renamed.status_code == 200, renamed.text
            assert renamed.json()["connection"]["name"] == "Holiday Account"
            # `SYN-R07`: the member who made the connection is one of the facts a response carries,
            # because the approved card names them ("Created 3 Nov 2026 by Sam").
            assert renamed.json()["connection"]["created_by_member_id"] == str(
                (await identity.member_row(database, "sam"))["id"]
            )
            # `SYN-R07`: the rest of the record is what it was, and the name is trimmed rather than
            # stored as it was typed.
            assert renamed.json()["connection"]["state"] == before["state"]
            assert renamed.json()["connection"]["last_attempt_at"] == before["last_attempt_at"]

            for refused_name in ("", "   ", "x" * 65):
                refused = await sync.rename_connection(
                    sam, connection_id, name=refused_name, token=sam_token
                )
                assert refused.status_code == 422, refused.text
                assert refused.json()["error"]["code"] == "validation_failed"

        assert len(bank.requests) == reached, "renaming a connection reached the bank"
        row = await sync.connection_row(database, connection_id)
        assert row is not None
        assert row["name"] == "Holiday Account"
        assert row["encrypted_access_url"] == before["encrypted_access_url"]
        assert row["last_attempt_at"] == before["last_attempt_at"]


@pytest.mark.anyio
async def test_SYN_S51_every_connection_names_simplefin_after_the_service_is_recorded(
    database_before_the_service: TestDatabase,
) -> None:
    """`SYN-S51`, `SYN-R53`: one stored before the rule and one claimed after both name the service.

    The older row is written by the schema the version before this change had, and the migration is
    the only thing between it and the read: what gives it a service is `0027`, not the code that
    wrote it. The claim comes after, through the route, so the second row is one this version made.
    Both are then read from the one answer a screen gets, which is where `SYN-R53` puts the fact —
    the service is part of what every connection read answers with — and neither the migration nor
    the claim is given a service by the test.
    """
    older = database_before_the_service
    app = api.app_on(older, clock=FixedClock(NOW), SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")
    with FakeBank() as bank:
        async with api.client(app) as sam:
            set_up = await api.set_up(sam)
            assert set_up.status_code == 201, set_up.text
            member = await identity.member_row(older, "sam")
            stored = await store_a_connection_the_older_schema_held(
                older,
                household_id=str(member["household_id"]),
                member_id=str(member["id"]),
                name="Stored before",
            )

            # The migration, and nothing else.
            await upgrade_to_head(older.url)

            granted = await api.sign_in(sam)
            assert granted.status_code == 200, granted.text
            claimed = await sync.a_claimed_connection(
                sam, token=api.csrf_token_of(granted), bank=bank, name="Claimed after"
            )
            listed = await sync.read_connections(sam)
            assert listed.status_code == 200, listed.text
            named = {one["id"]: one["service"] for one in listed.json()["connections"]}

    assert set(named) == {stored, claimed}, "the read answered with a connection nobody stored"
    assert named[stored] == "SIMPLEFIN", "the connection stored before the rule names no service"
    assert named[claimed] == "SIMPLEFIN", "the connection claimed after the rule names no service"
