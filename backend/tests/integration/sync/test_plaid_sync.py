"""What a Plaid sync reads and stores: `PLD-S11` to `PLD-S21`, with the halves of `PLD-S02`,
`PLD-S03` and `ACC-S85` that a sync proves (slice 27.5).

A connection is made through the routes against the fake of `specs/016-plaid.md` section 4, the
reported accounts it lists are mapped by an Owner, and one sync runs over a real socket. Every
assertion is a fact about a stored row, a run's record or what the fake was sent, never about a
double: the fake's own three pages are the fixture (`TX-1` to `TX-4` on the checking account).
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
import sqlalchemy as sa

from spendle.accounts.adapters import tables as account_tables
from spendle.sync.adapters import tables
from spendle.sync.domain.schedule import MANUAL_LIMIT
from tests.support import accounts as accounts_api
from tests.support import api, categories, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.plaid import connect_a_bank, enter_plaid_keys, plaid_app
from tests.support.plaid_fake import (
    ACCESS_TOKEN,
    ACCOUNTS_PATH,
    CHECKING,
    CLIENT_ID,
    CREDIT_CARD,
    INSTITUTION_NAME,
    INVESTMENT,
    SECRET,
    SYNC_PATH,
    FakePlaid,
    page,
    transaction,
)

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
#: What one sync of the default three pages stores: `TX-1` to `TX-4`, all on the checking account.
THE_FOUR_ROWS = {"TX-1", "TX-2", "TX-3", "TX-4"}


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def plaid() -> Iterator[FakePlaid]:
    """The fake of `specs/016-plaid.md` section 4, started for one test and stopped after it."""
    with FakePlaid() as running:
        yield running


class RecordedWaits:
    """`SYN-R42`: the waits a retry made, and no real sleeping."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


@pytest.fixture
def waits() -> RecordedWaits:
    """The sleeper a test that meets a failure builds its application with (`SYN-R42`)."""
    return RecordedWaits()


async def a_mapped_bank(
    client: httpx.AsyncClient, *, token: str, card: bool = False
) -> tuple[str, dict[str, str]]:
    """A connection made through Link's success, with the checking account mapped (`PLD-R12`).

    Keys are entered first (`PLD-R04`). The credit card is mapped as well when the test asks, as
    `CREDIT_CARD` (`ACC-R02`). The accounts that come back are keyed by Plaid's own account id.
    """
    assert (await enter_plaid_keys(client, token=token)).status_code == 200
    made = await connect_a_bank(client, token=token)
    assert made.status_code == 201, made.text
    connection_id = str(made.json()["connection"]["id"])
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    assert listed.status_code == 200, listed.text
    wanted = [(CHECKING, "Checking", "CHECKING")]
    if card:
        wanted.append((CREDIT_CARD, "Card", "CREDIT_CARD"))
    mapped: dict[str, str] = {}
    for source_id, name, kind in wanted:
        done = await sync.map_reported_account(
            client,
            connection_id,
            sync.reported_account_id_for(listed, source_id),
            token=token,
            name=name,
            type=kind,
        )
        assert done.status_code == 200, done.text
        mapped[source_id] = str(done.json()["reported_account"]["spendle_account_id"])
    return connection_id, mapped


async def one_sync(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None
) -> dict[str, Any]:
    """One sync through the route, whose answer is checked; the run it made is returned."""
    ran = await sync.sync_connection(client, connection_id, token=token)
    assert ran.status_code == 200, ran.text
    run: dict[str, Any] = ran.json()["run"]
    return run


async def stored_rows(database: TestDatabase, account_id: str) -> dict[str, dict[str, Any]]:
    """Every stored row of one account, keyed by the source id it was stored under (`ACC-R25`)."""
    return {
        str(row["source_id"]): row
        for row in await accounts_api.transaction_rows(database, account_id=account_id)
    }


async def the_cursor(database: TestDatabase) -> str | None:
    """The one Item's stored cursor (`PLD-R09`)."""
    items = await sync.rows(database, tables.plaid_items)
    assert len(items) == 1
    held = items[0]["cursor"]
    return None if held is None else str(held)


async def forget_the_cursor(database: TestDatabase) -> None:
    """State a test starts from: the cursor is gone, so the fake answers from its first page."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(sa.update(tables.plaid_items).values(cursor=None))


def the_cursors_asked(plaid: FakePlaid) -> list[str]:
    """The cursor each `/transactions/sync` request carried, empty for the first page."""
    return [str(one.body.get("cursor") or "") for one in plaid.requests_to(SYNC_PATH)]


async def snapshots(database: TestDatabase, account_id: str) -> list[int]:
    """The balances written for one account, in minor units (`SYN-R39`)."""
    held = await sync.rows(database, account_tables.balance_snapshots)
    return [int(row["balance_minor"]) for row in held if str(row["account_id"]) == account_id]


# --- reading (`PLD-R09` to `PLD-R12`) ---------------------------------------------------------


@pytest.mark.anyio
async def test_PLD_S11_the_pages_are_followed_by_cursor_and_the_last_cursor_is_kept(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S11`, `PLD-R09`: three pages, three requests, and the next sync resumes there."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, token):
        connection_id, mapped = await a_mapped_bank(sam, token=token)
        run = await one_sync(sam, connection_id, token=token)
        assert run["outcome"] == "SUCCEEDED", run
        assert run["added"] == len(THE_FOUR_ROWS)
        assert the_cursors_asked(plaid) == ["", "cursor-1", "cursor-2"]
        assert await the_cursor(database) == "cursor-3"
        assert set(await stored_rows(database, mapped[CHECKING])) == THE_FOUR_ROWS

        second = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=token)
        assert second.status_code == 200, second.text
    assert the_cursors_asked(plaid)[3] == "cursor-3", "the next sync's first request"


@pytest.mark.anyio
async def test_PLD_S12_a_page_that_fails_leaves_no_row_no_snapshot_and_no_cursor(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-S12`, `PLD-R09`: nothing is stored until the last page is read."""
    plaid.fail_page = 2
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id, mapped = await a_mapped_bank(sam, token=token)
        run = await one_sync(sam, connection_id, token=token)
    assert run["outcome"] == "FAILED", run
    assert "cursor-2" in the_cursors_asked(plaid), "the read got as far as the failing page"
    assert await accounts_api.transaction_rows(database) == []
    assert await snapshots(database, mapped[CHECKING]) == []
    assert await the_cursor(database) is None
    held = await sync.run_rows(database)
    assert [row["outcome"] for row in held] == ["FAILED"]


@pytest.mark.anyio
async def test_PLD_S13_a_mutation_restarts_the_read_from_the_first_cursor(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S13`, `PLD-R10`: once is survived, and every row is stored once."""
    plaid.mutation_on_page = 1
    plaid.mutations = 1
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, token):
        connection_id, _ = await a_mapped_bank(sam, token=token)
        run = await one_sync(sam, connection_id, token=token)
    assert run["outcome"] == "SUCCEEDED", run
    assert (run["added"], run["duplicates"]) == (len(THE_FOUR_ROWS), 0)
    assert the_cursors_asked(plaid) == ["", "cursor-1", "", "cursor-1", "cursor-2"]
    assert len(await accounts_api.transaction_rows(database)) == len(THE_FOUR_ROWS)


@pytest.mark.anyio
async def test_PLD_S13_a_fourth_mutation_fails_the_run_with_the_sentence_about_the_data(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S13`, `PLD-R10`: three restarts at most, and then a failed run that says why."""
    plaid.mutation_on_page = 1
    plaid.mutations = 4
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, token):
        connection_id, _ = await a_mapped_bank(sam, token=token)
        run = await one_sync(sam, connection_id, token=token)
    assert run["outcome"] == "FAILED", run
    assert "kept changing" in str(run["error_text"]), run
    assert len(the_cursors_asked(plaid)) == 8, "four reads of two pages each"
    assert await accounts_api.transaction_rows(database) == []
    assert await the_cursor(database) is None


@pytest.mark.anyio
async def test_PLD_S14_one_accounts_read_and_one_snapshot_for_each_mapped_account(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S14`, `PLD-R11`: `/accounts/get` once, and no refresh and no balance call."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, token):
        connection_id, mapped = await a_mapped_bank(sam, token=token, card=True)
        before = len(plaid.requests)
        run = await one_sync(sam, connection_id, token=token)
        after = plaid.requests[before:]
    assert run["snapshots"] == 2, run
    assert [one.path for one in after].count(ACCOUNTS_PATH) == 1
    assert {one.path for one in after} == {ACCOUNTS_PATH, SYNC_PATH}, "no other call is made"
    assert len(await snapshots(database, mapped[CHECKING])) == 1
    assert len(await snapshots(database, mapped[CREDIT_CARD])) == 1


@pytest.mark.anyio
async def test_PLD_S15_a_reported_account_carries_its_facts_and_an_investment_cannot_be_mapped(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S15`, `PLD-R12`: institution, mask, type and subtype; the investment says why not."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, token):
        connection_id, _ = await a_mapped_bank(sam, token=token)
        listed = await sync.read_reported_accounts(sam, connection_id, token=token)
        held = {str(one["source_account_id"]): one for one in listed.json()["accounts"]}
        assert held[CHECKING]["institution"] == INSTITUTION_NAME
        assert held[CHECKING]["mask"] == "4821"
        assert held[CHECKING]["kind"] == "depository"
        assert held[CHECKING]["subtype"] == "checking"
        assert held[CHECKING]["not_mappable_because"] is None
        why = str(held[INVESTMENT]["not_mappable_because"])
        assert "does not read investment accounts" in why
        refused = await sync.map_reported_account(
            sam, connection_id, str(held[INVESTMENT]["id"]), token=token, name="IRA"
        )
        assert refused.status_code == 422, refused.text
        assert "investment" in refused.json()["error"]["message"]
        await one_sync(sam, connection_id, token=token)
        again = await sync.read_reported_accounts(sam, connection_id, token=token)
        kept = {str(one["source_account_id"]): one for one in again.json()["accounts"]}
        assert kept[CHECKING]["institution"] == INSTITUTION_NAME, "a sync keeps the facts"
        assert kept[CHECKING]["mask"] == "4821"
    mapped = [row for row in await sync.reported_account_rows(database) if row["state"] == "MAPPED"]
    assert [str(row["source_account_id"]) for row in mapped] == [CHECKING]


# --- storing (`PLD-R13` to `PLD-R17`) ---------------------------------------------------------


@pytest.mark.anyio
async def test_PLD_S16_only_a_posted_row_is_stored_and_a_pending_one_is_not_counted(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S16`, `PLD-R13`: a pending row and the removal of one are neither stored nor counted."""
    plaid.pages = [
        page(
            added=[
                transaction("POSTED", amount=4.00),
                transaction("PENDING", amount=9.00, pending=True),
            ],
            removed=["PENDING"],
        )
    ]
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, token):
        connection_id, mapped = await a_mapped_bank(sam, token=token)
        run = await one_sync(sam, connection_id, token=token)
    assert set(await stored_rows(database, mapped[CHECKING])) == {"POSTED"}
    assert (run["added"], run["rejected"]) == (1, 0)
    assert (run["changed_at_bank"], run["withdrawn_at_bank"]) == (0, 0)


@pytest.mark.anyio
async def test_PLD_S17_the_amount_is_negated_and_the_date_and_texts_are_as_plaid_wrote_them(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S17`, `PLD-R14`: money out is negative, money in is positive, and nothing is shifted."""
    plaid.pages = [
        page(
            added=[
                transaction("OUT", amount=12.34, date="2026-11-05"),
                transaction("IN", amount=-500.00, date="2026-11-30", merchant_name=None),
            ]
        )
    ]
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, token):
        connection_id, mapped = await a_mapped_bank(sam, token=token)
        await one_sync(sam, connection_id, token=token)
    held = await stored_rows(database, mapped[CHECKING])
    assert held["OUT"]["amount_minor"] == -1234
    assert held["OUT"]["posted_date"] == date(2026, 11, 5)
    assert held["OUT"]["description"] == "SQ *COFFEE CO 1234"
    assert held["OUT"]["payee"] == "Coffee Co"
    assert held["OUT"]["origin"] == "SYNC"
    assert held["IN"]["amount_minor"] == 50000
    assert held["IN"]["posted_date"] == date(2026, 11, 30)
    assert held["IN"]["payee"] is None


@pytest.mark.anyio
async def test_PLD_S18_the_same_rows_again_are_counted_as_duplicates_and_added_never(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S18`, `PLD-R14`, `SYN-R38`: an older cursor answers rows the account already holds."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, token):
        connection_id, mapped = await a_mapped_bank(sam, token=token)
        first = await one_sync(sam, connection_id, token=token)
        await forget_the_cursor(database)
        clock.advance(MANUAL_LIMIT)
        second = await one_sync(sam, connection_id, token=token)
    assert (first["added"], first["duplicates"]) == (4, 0)
    assert (second["added"], second["duplicates"]) == (0, 4)
    assert len(await stored_rows(database, mapped[CHECKING])) == 4


@pytest.mark.anyio
async def test_PLD_S19_a_foreign_or_unofficial_currency_is_rejected_and_named(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S19`, `PLD-R15`: neither row is stored, and the run counts 2 and names each currency."""
    plaid.pages = [
        page(
            added=[
                transaction("USD", amount=1.00),
                transaction("CAD", amount=2.00, currency="CAD"),
                transaction("COIN", amount=3.00, currency=None, unofficial_currency="BTC"),
            ]
        )
    ]
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, token):
        connection_id, mapped = await a_mapped_bank(sam, token=token)
        run = await one_sync(sam, connection_id, token=token)
    assert set(await stored_rows(database, mapped[CHECKING])) == {"USD"}
    assert (run["added"], run["rejected"]) == (1, 2)
    assert "CAD" in str(run["error_text"])
    assert "BTC" in str(run["error_text"])


@pytest.mark.anyio
async def test_PLD_S21_a_balance_is_signed_by_the_accounts_type(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S21`, `PLD-R17`: a card's 250.00 is owed, and a checking account's 1000.00 is held."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, token):
        connection_id, mapped = await a_mapped_bank(sam, token=token, card=True)
        await one_sync(sam, connection_id, token=token)
    assert await snapshots(database, mapped[CREDIT_CARD]) == [-25000]
    assert await snapshots(database, mapped[CHECKING]) == [100000]


# --- what the bank says later (`PLD-R16`, `ACC-R80`) -----------------------------------------


@pytest.mark.anyio
async def test_PLD_S20_a_modified_and_a_removed_entry_are_counted_and_the_row_is_never_changed(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S20`, `ACC-S85`, `PLD-R16`, `ACC-R80`: counted, marked, and nothing else moves."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, token):
        connection_id, mapped = await a_mapped_bank(sam, token=token)
        await one_sync(sam, connection_id, token=token)
        row = (await stored_rows(database, mapped[CHECKING]))["TX-1"]
        before = dict(row)
        household = await identity.the_household(database)
        category = await categories.add_category(
            database, household_id=str(household["id"]), name="Coffee"
        )
        edited = await accounts_api.edit_transaction(
            sam, str(row["id"]), token=token, category_id=category, payee="Mine", note="Kept"
        )
        assert edited.status_code == 200, edited.text
        the_row = await accounts_api.read_transaction(sam, str(row["id"]))
        assert the_row.json()["transaction"]["bank_mark"] is None

        plaid.pages = [page(modified=[transaction("TX-1", amount=99.99)], removed=["NEVER-STORED"])]
        await forget_the_cursor(database)
        clock.advance(MANUAL_LIMIT)
        changed = await one_sync(sam, connection_id, token=token)
        marked = (await accounts_api.read_transaction(sam, str(row["id"]))).json()["transaction"]
        assert marked["bank_mark"] == "CHANGED"
        assert marked["bank_marked_at"] is not None

        plaid.pages = [page(removed=["TX-1"])]
        await forget_the_cursor(database)
        clock.advance(MANUAL_LIMIT)
        withdrawn = await one_sync(sam, connection_id, token=token)
        gone = (await accounts_api.read_transaction(sam, str(row["id"]))).json()["transaction"]
        assert gone["bank_mark"] == "WITHDRAWN"
        at = gone["bank_marked_at"]

        plaid.pages = [page(modified=[transaction("TX-1", amount=5.00)])]
        await forget_the_cursor(database)
        clock.advance(MANUAL_LIMIT)
        again = await one_sync(sam, connection_id, token=token)
        last = (await accounts_api.read_transaction(sam, str(row["id"]))).json()["transaction"]

        refused = await accounts_api.edit_transaction(
            sam, str(row["id"]), token=token, bank_mark="CHANGED"
        )
        assert refused.status_code == 422, refused.text
    assert (changed["changed_at_bank"], changed["withdrawn_at_bank"]) == (1, 0)
    assert (withdrawn["changed_at_bank"], withdrawn["withdrawn_at_bank"]) == (0, 1)
    assert (again["changed_at_bank"], again["withdrawn_at_bank"]) == (1, 0)
    assert last["bank_mark"] == "WITHDRAWN", "a withdrawn row does not go back to changed"
    assert last["bank_marked_at"] == at, "a second word keeps the first time"
    after = (await stored_rows(database, mapped[CHECKING]))["TX-1"]
    for kept in ("amount_minor", "posted_date", "description", "deleted_at"):
        assert after[kept] == before[kept], kept
    assert (after["category_id"], after["payee"], after["note"]) == (category, "Mine", "Kept")
    assert len(await accounts_api.transaction_rows(database)) == 4, "no row was deleted"


# --- the halves of `PLD-S02` and `PLD-S03` a sync proves ---------------------------------------


@pytest.mark.anyio
async def test_PLD_S02_replacing_the_keys_keeps_the_connections_cursor(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid
) -> None:
    """`PLD-S02`, `PLD-R01`: the cursor is the connection's, and the keys are the household's."""
    app = plaid_app(database, plaid=plaid, clock=clock)
    async with api.signed_in(app) as (sam, token):
        connection_id, _ = await a_mapped_bank(sam, token=token)
        await one_sync(sam, connection_id, token=token)
        assert (await enter_plaid_keys(sam, token=token)).status_code == 200
    assert await the_cursor(database) == "cursor-3"
    kept = await sync.connection_row(database, connection_id)
    assert kept is not None
    assert kept["state"] == "ACTIVE"


@pytest.mark.anyio
async def test_PLD_S03_no_run_record_holds_a_key_or_a_token(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-S03`, `PLD-R02`: a failed run and a succeeded one say none of the three secrets."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id, _ = await a_mapped_bank(sam, token=token)
        await one_sync(sam, connection_id, token=token)
        await forget_the_cursor(database)
        plaid.fail_page = 0
        clock.advance(MANUAL_LIMIT)
        failed = await one_sync(sam, connection_id, token=token)
        history = await sync.read_runs(sam, connection_id, token=token)
    assert failed["outcome"] == "FAILED"
    assert plaid.requests_to(SYNC_PATH), "the sync reached Plaid"
    held = f"{await sync.run_rows(database)} {history.text}"
    for secret in (SECRET, ACCESS_TOKEN, CLIENT_ID):
        assert secret not in held, "a run record holds a secret"
