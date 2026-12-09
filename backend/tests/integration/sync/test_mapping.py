"""The mapping, through the route: `SYN-S14`, `S16`, `S17`, `S18` and the rules beside them (3.5). A
member claims a connection, the bank's own account list is written down as the source reported it,
and the Owner decides which of those accounts Spendle tracks and what each one becomes. Every act
here goes through the real HTTP layer, over a database the real migrations made, against the fake
bank of `003` section 4 over a real socket — so "the mapping created exactly one account" and "the
refused mapping stored nothing" are facts about a row rather than about a double. Three things this
file decides rather than quotes, and all three are in the slice's note: - **A successful call
records what it reported** (`SYN-R14`). The call is the validation call of `SYN-R08`, which is
already one call to the bank's account list; recording its answer there means no second request and
no second act. - **A source account another connection already maps is refused** (`SYN-R19`), rather
than mapped and left unsynced: the approved mock draws no mapping control on such a row, and an
account nothing feeds is a state the rest of the spec does not have a word for. - **Unmapping leaves
the linked account alone** (`SYN-R20`), which is the shape slice 3.4 chose for the disconnect: the
row keeps every transaction, and what makes it "no longer syncing" is that no mapping names it.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
LATER = NOW + timedelta(days=1)
NAME = "Northfield Bank"
CHECKING = ("1291-8823", "Everyday Checking", "USD")
TRAVEL = ("5510-2210", "Euro Travel", "EUR")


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


async def a_connection_the_bank_has_answered_for(
    client: httpx.AsyncClient, *, token: str, bank: FakeBank
) -> str:
    """A claimed connection whose reported accounts are written down (`SYN-S06`, `SYN-R14`). The
    claim and the validation are the two acts of slices 3.3 and 3.4; what this adds is the second of
    them, which is the call `SYN-R14` records the answer of, so every test below starts from what
    the bank reported rather than from rows a helper wrote by hand.
    """
    connection_id = await sync.a_claimed_connection(client, token=token, bank=bank, name=NAME)
    validated = await sync.validate_connection(client, connection_id, token=token)
    assert validated.status_code == 200, validated.text
    return connection_id


@pytest.mark.anyio
async def test_SYN_R14_a_successful_call_stores_the_accounts_the_source_reported(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-R14`: the four facts of each reported account, and a failed call that stores nothing.
    The call is the validation call of `SYN-R08`, so the answer is written down without a second
    request, and a read of what was reported makes no request at all. `SYN-R32`'s "SHALL NOT change
    any stored data" is the other half: a `402` leaves every row as it was.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_has_answered_for(
                sam, token=sam_token, bank=bank
            )
            reached = len(bank.requests)
            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            assert listed.status_code == 200, listed.text
            assert len(bank.requests) == reached, "reading what was reported called the bank"

            before = await sync.reported_account_rows(database)
            bank.accounts_status = 402
            lapsed = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert lapsed.status_code == 200, lapsed.text
            assert lapsed.json()["connection"]["state"] == "PAYMENT_DUE"

        assert await sync.reported_account_rows(database) == before
        assert [
            (row["source_account_id"], row["name"], row["currency"], row["conn_id"])
            for row in before
        ] == [
            ("1291-8823", "Everyday Checking", "USD", sync.CONN_ID),
            ("5510-2210", "Euro Travel", "EUR", sync.CONN_ID),
        ]
        assert {row["reported_at"] for row in before} == {NOW}
        assert {row["state"] for row in before} == {"UNMAPPED"}
        assert {row["spendle_account_id"] for row in before} == {None}


@pytest.mark.anyio
async def test_SYN_S14_mapping_one_account_and_ignoring_the_other(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S14`, `SYN-R14`, `R15`, `R16`: one linked account, one ignored row, nothing else. The
    mapping never calls the bank: what it needs was recorded by the call that succeeded, which is
    what makes "only reported accounts the Owner has mapped are synced" a decision rather than a
    second read.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_has_answered_for(
                sam, token=sam_token, bank=bank
            )
            sam_id = str((await identity.member_row(database, "sam"))["id"])
            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            assert listed.json()["reported_by"] == NAME
            assert listed.json()["counts"] == {
                "reported": 2,
                "mapped": 0,
                "ignored": 0,
                "not_tracked": 2,
                "duplicates": 0,
            }
            reached = len(bank.requests)

            mapped = await sync.map_reported_account(
                sam,
                connection_id,
                sync.reported_account_id_for(listed, CHECKING[0]),
                token=sam_token,
                name=CHECKING[1],
                type="CHECKING",
            )
            assert mapped.status_code == 200, mapped.text
            account_id = str(mapped.json()["reported_account"]["spendle_account_id"])
            ignored = await sync.ignore_reported_account(
                sam, connection_id, sync.reported_account_id_for(listed, TRAVEL[0]), token=sam_token
            )
            assert ignored.status_code == 200, ignored.text
            assert len(bank.requests) == reached, "a mapping called the bank"

            again = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            assert again.json()["counts"] == {
                "reported": 2,
                "mapped": 1,
                "ignored": 1,
                "not_tracked": 0,
                "duplicates": 0,
            }

        # `SYN-R15`: one linked account, remembering the bank's own id.
        assert await identity.count(database, "accounts") == 1
        made = await accounts_api.account_row(database, account_id)
        assert made is not None
        assert made["name"] == "Everyday Checking"
        assert made["type"] == "CHECKING"
        assert made["visibility"] == "SHARED"
        assert str(made["owner_member_id"]) == sam_id
        assert str(made["connection_id"]) == connection_id
        assert made["source_account_id"] == CHECKING[0]
        # `SYN-R14`, `R16`: the reported rows keep what the source said, and the ignored one fed
        # nothing at all.
        held = {row["source_account_id"]: row for row in await sync.reported_account_rows(database)}
        assert held[CHECKING[0]]["state"] == "MAPPED"
        assert str(held[CHECKING[0]]["spendle_account_id"]) == account_id
        assert held[CHECKING[0]]["currency"] == "USD"
        assert held[TRAVEL[0]]["state"] == "IGNORED"
        assert held[TRAVEL[0]]["spendle_account_id"] is None
        assert held[TRAVEL[0]]["currency"] == "EUR"


@pytest.mark.anyio
async def test_SYN_S16_a_reported_account_in_another_currency_is_refused_naming_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S16`, `SYN-R17`: the refusal names the currency, and no account is created. Nothing is
    converted and nothing is stored: amounts in one currency compared with amounts in another would
    be figures that are wrong rather than missing (`SPD-R07`).
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_has_answered_for(
                sam, token=sam_token, bank=bank
            )
            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            refused = await sync.map_reported_account(
                sam,
                connection_id,
                sync.reported_account_id_for(listed, TRAVEL[0]),
                token=sam_token,
                name=TRAVEL[1],
            )
            assert refused.status_code == 422, refused.text
            assert (
                refused.json()["error"]["code"] == "reported_account_currency_is_not_the_households"
            )
            assert TRAVEL[2] in refused.json()["error"]["message"]
            assert refused.json()["error"]["field"] == "currency"

        assert await identity.count(database, "accounts") == 0
        row = await sync.reported_account_row(
            database, sync.reported_account_id_for(listed, TRAVEL[0])
        )
        assert row is not None
        assert row["state"] == "UNMAPPED"
        assert row["spendle_account_id"] is None


@pytest.mark.anyio
async def test_SYN_S17_mapping_the_same_reported_account_twice_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S17`, `SYN-R18`: one reported account maps to exactly one Spendle account. The second
    attempt is refused, and the household is left holding one linkage: one reported row that is
    mapped, and one account behind it.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_has_answered_for(
                sam, token=sam_token, bank=bank
            )
            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            checking = sync.reported_account_id_for(listed, CHECKING[0])
            first = await sync.map_reported_account(
                sam, connection_id, checking, token=sam_token, name=CHECKING[1]
            )
            assert first.status_code == 200, first.text
            account_id = str(first.json()["reported_account"]["spendle_account_id"])

            refused = await sync.map_reported_account(
                sam, connection_id, checking, token=sam_token, name="Everyday Checking Again"
            )
            assert refused.status_code == 409, refused.text
            assert refused.json()["error"]["code"] == "reported_account_already_mapped"

        assert await identity.count(database, "accounts") == 1
        row = await sync.reported_account_row(database, checking)
        assert row is not None
        assert row["state"] == "MAPPED"
        assert str(row["spendle_account_id"]) == account_id
        # A refused mapping is not a second act: nothing beside it was written.
        assert [
            one["source_account_id"]
            for one in await sync.reported_account_rows(database)
            if one["state"] == "MAPPED"
        ] == [CHECKING[0]]


@pytest.mark.anyio
async def test_SYN_S18_a_source_account_two_connections_report_maps_once(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-S18`, `SYN-R19`: the second mapping is refused as a duplicate, and only the first syncs.
    Two connections of one household report the same source account id. The first mapping is the one
    that stands, the read of the second connection reports its row as a duplicate naming the first,
    and the refusal says which connection holds it — and unmapping the first frees the second, which
    is how the approved mock says an account moves between two connections.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            northfield = await a_connection_the_bank_has_answered_for(
                sam, token=sam_token, bank=bank
            )
            coastal = await a_connection_the_bank_has_answered_for(sam, token=sam_token, bank=bank)
            assert northfield != coastal
            listed = await sync.read_reported_accounts(sam, coastal, token=sam_token)
            shared = sync.reported_account_id_for(listed, CHECKING[0])

            first = await sync.map_reported_account(
                sam,
                northfield,
                sync.reported_account_id_for(
                    await sync.read_reported_accounts(sam, northfield, token=sam_token), CHECKING[0]
                ),
                token=sam_token,
                name=CHECKING[1],
            )
            assert first.status_code == 200, first.text

            # `SYN-R19`: the Owner is told, and the read says which connection already maps it.
            seen = await sync.read_reported_accounts(sam, coastal, token=sam_token)
            row = next(
                one for one in seen.json()["accounts"] if one["source_account_id"] == CHECKING[0]
            )
            assert row["duplicate_of_connection_id"] == northfield
            assert seen.json()["counts"]["duplicates"] == 1

            refused = await sync.map_reported_account(
                sam, coastal, shared, token=sam_token, name=CHECKING[1]
            )
            assert refused.status_code == 409, refused.text
            assert refused.json()["error"]["code"] == "duplicate_reported_account"
            assert "already mapped" in refused.json()["error"]["message"]

            # `SYN-R20` with `SYN-R19`: unmapping the first leaves the second free to be mapped. The
            # name is the second account's own, because `ACC-R03` keeps a household's active account
            # names unique: the first account is still there, keeping its history, under its name.
            freed = await sync.unmap_reported_account(
                sam,
                northfield,
                sync.reported_account_id_for(
                    await sync.read_reported_accounts(sam, northfield, token=sam_token), CHECKING[0]
                ),
                token=sam_token,
            )
            assert freed.status_code == 200, freed.text
            second = await sync.map_reported_account(
                sam, coastal, shared, token=sam_token, name=f"{CHECKING[1]} (Coastal)"
            )
            assert second.status_code == 200, second.text

        # Only one mapping of the household's source account stands at a time.
        mapped = [
            row
            for row in await sync.reported_account_rows(database)
            if row["state"] == "MAPPED" and row["source_account_id"] == CHECKING[0]
        ]
        assert len(mapped) == 1
        assert str(mapped[0]["connection_id"]) == coastal


@pytest.mark.anyio
async def test_SYN_R16_an_ignored_account_creates_nothing_and_can_be_mapped_later(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-R16`: ignoring is a decision and not a deletion, so the offer comes back. An ignored
    account changes nothing and creates nothing, and the same reported account can be mapped
    afterwards — which is the whole of "re-offerable later".
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_has_answered_for(
                sam, token=sam_token, bank=bank
            )
            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            savings = sync.reported_account_id_for(listed, CHECKING[0])

            ignored = await sync.ignore_reported_account(
                sam, connection_id, savings, token=sam_token
            )
            assert ignored.status_code == 200, ignored.text
            assert ignored.json()["reported_account"]["state"] == "IGNORED"
            assert ignored.json()["reported_account"]["spendle_account_id"] is None

            later = await sync.map_reported_account(
                sam, connection_id, savings, token=sam_token, name=CHECKING[1]
            )
            assert later.status_code == 200, later.text
            assert later.json()["reported_account"]["state"] == "MAPPED"

        assert await identity.count(database, "accounts") == 1
        row = await sync.reported_account_row(database, savings)
        assert row is not None
        assert row["state"] == "MAPPED"
        assert row["spendle_account_id"] is not None


@pytest.mark.anyio
async def test_SYN_R20_unmapping_stops_the_syncing_and_keeps_every_transaction(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-R20`, `SYN-R13`: the mapping goes, and the linked account is untouched. The account
    keeps its whole history because nothing about it is written: what makes it no longer syncing is
    that no mapping names it, which is the same shape slice 3.4 chose for a disconnect. The reported
    row is left `UNMAPPED`, so the source's own record of it survives and it can be mapped again.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_has_answered_for(
                sam, token=sam_token, bank=bank
            )
            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            checking = sync.reported_account_id_for(listed, CHECKING[0])
            mapped = await sync.map_reported_account(
                sam, connection_id, checking, token=sam_token, name=CHECKING[1]
            )
            account_id = str(mapped.json()["reported_account"]["spendle_account_id"])
            transaction_id = await accounts_api.add_transaction(
                database,
                account_id=account_id,
                amount_minor=-2500,
                description="Coffee",
                origin="SYNC",
                source_id="1291-8823-1",
            )
            before_account = await accounts_api.account_row(database, account_id)
            before_transaction = await accounts_api.transaction_row(database, transaction_id)

            unmapped = await sync.unmap_reported_account(
                sam, connection_id, checking, token=sam_token
            )
            assert unmapped.status_code == 200, unmapped.text
            assert unmapped.json()["reported_account"]["state"] == "UNMAPPED"
            assert unmapped.json()["reported_account"]["spendle_account_id"] is None

            # `SYN-R20`: unmapping twice has nothing to do, and says so rather than doing it twice.
            again = await sync.unmap_reported_account(sam, connection_id, checking, token=sam_token)
            assert again.status_code == 409, again.text
            assert again.json()["error"]["code"] == "reported_account_is_not_mapped"

        row = await sync.reported_account_row(database, checking)
        assert row is not None
        assert row["state"] == "UNMAPPED"
        assert row["spendle_account_id"] is None
        # `SYN-R13`: the account and its history are exactly as they were.
        assert await accounts_api.account_row(database, account_id) == before_account
        assert await accounts_api.transaction_row(database, transaction_id) == before_transaction


@pytest.mark.anyio
async def test_SYN_R45_an_account_a_later_answer_left_out_is_marked_and_kept(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`SYN-R45`, `SYN-R14`: a mapped account the source stops reporting is shown, not dropped. The
    bank reports two accounts, then one: the row it left out keeps its mapping and its whole record,
    and the read marks it because the source's last word on it is older than the last successful
    call. Nothing is deleted, and nothing is hidden.
    """
    with FakeBank(account_set=sync.an_account_set(CHECKING, TRAVEL)) as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_has_answered_for(
                sam, token=sam_token, bank=bank
            )
            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            assert listed.json()["counts"]["reported"] == 2
            assert not any(row["no_longer_reported"] for row in listed.json()["accounts"])

            # The bank's next answer leaves one account out, and time has moved on.
            bank.account_set = sync.an_account_set(CHECKING)
            clock.set(LATER)
            again = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert again.status_code == 200, again.text

            seen = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            rows = {row["source_account_id"]: row for row in seen.json()["accounts"]}
            assert rows[TRAVEL[0]]["no_longer_reported"] is True
            assert rows[CHECKING[0]]["no_longer_reported"] is False
            assert seen.json()["counts"]["reported"] == 2, "a row the source left out was dropped"

        kept = {row["source_account_id"]: row for row in await sync.reported_account_rows(database)}
        assert kept[TRAVEL[0]]["reported_at"] == NOW
        assert kept[CHECKING[0]]["reported_at"] == LATER
        assert kept[TRAVEL[0]]["name"] == TRAVEL[1]
        assert kept[TRAVEL[0]]["currency"] == TRAVEL[2]


@pytest.mark.anyio
async def test_SYN_R01_a_member_and_a_viewer_may_neither_read_nor_decide_a_mapping(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SYN-R01`, `IDN-R11`: the reported accounts are an Owner's, and nothing is created."""
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_has_answered_for(
                sam, token=sam_token, bank=bank
            )
            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            checking = sync.reported_account_id_for(listed, CHECKING[0])
            await identity.add_member(database, login_name="alex", created_at=NOW)
            await identity.add_member(database, login_name="pat", created_at=NOW, role=Role.VIEWER)

        for login_name, role in (("alex", Role.MEMBER), ("pat", Role.VIEWER)):
            async with api.joined(app, login_name=login_name) as (client, their_token):
                refused = [
                    await sync.read_reported_accounts(client, connection_id, token=their_token),
                    await sync.map_reported_account(
                        client, connection_id, checking, token=their_token, name=CHECKING[1]
                    ),
                    await sync.ignore_reported_account(
                        client, connection_id, checking, token=their_token
                    ),
                    await sync.unmap_reported_account(
                        client, connection_id, checking, token=their_token
                    ),
                ]
            for answer in refused:
                assert answer.status_code == 403, answer.text
                assert answer.json()["error"]["code"] == "forbidden"
                assert "Only an Owner" in answer.json()["error"]["message"]
                assert role.value not in answer.json()["error"]["message"]

        assert await identity.count(database, "accounts") == 0
