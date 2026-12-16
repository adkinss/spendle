"""What a failed Plaid answer leaves, and what Disconnect does: `PLD-S22` to `PLD-S24` (slice 27.6).

A connection is made through the routes against the fake of `specs/016-plaid.md` section 4, its
checking account is mapped, and a sync runs over a real socket with one failure knob set. Every
assertion is a fact about a stored row, a connection's state, the sentence that state is shown
with, a run's record, or what the fake was sent.

**The waits are recorded, not slept** (`SYN-R42`), so "retried" is a list of waits and "not
retried" is an empty one. **The sentences are written out here** rather than read from the module
under test, so a sentence that drifts fails; they are the words of
`docs/mocks/phase-27-plaid/states.html`.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from spendle.accounts.adapters import tables as account_tables
from spendle.sync.adapters import tables
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.plaid import connect_a_bank, enter_plaid_keys, plaid_app, reconnect_with_plaid
from tests.support.plaid_fake import (
    ACCESS_TOKEN,
    ACCOUNTS_PATH,
    CHECKING,
    REMOVE_PATH,
    SYNC_PATH,
    FakePlaid,
)

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
#: What one sync of the fake's three pages stores (`TX-1` to `TX-4`).
THE_ROWS_A_SYNC_STORES = 4
THE_SIGN_IN = "Your bank needs you to sign in again. Press Reconnect with Plaid on Edit."
THE_KEYS = (
    "Plaid refuses the client ID and secret that Spendle holds."
    " Enter the keys again on the Plaid page."
)
THE_HISTORY = (
    "This bank has too much history for Plaid to send. Spendle cannot read this connection."
)
THE_WORKING = "Everything is working. Spendle checks Plaid once a day."
THE_SILENCE = (
    "Plaid didn't answer. Nothing was lost, and Spendle tries again at the next daily sync."
)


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
    """The sleeper every application in this file is built with."""
    return RecordedWaits()


async def a_mapped_bank(client: httpx.AsyncClient, *, token: str) -> str:
    """A connection made through Link's success, with the checking account mapped (`PLD-R12`)."""
    assert (await enter_plaid_keys(client, token=token)).status_code == 200
    made = await connect_a_bank(client, token=token)
    assert made.status_code == 201, made.text
    connection_id = str(made.json()["connection"]["id"])
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    done = await sync.map_reported_account(
        client,
        connection_id,
        sync.reported_account_id_for(listed, CHECKING),
        token=token,
        name="Checking",
        type="CHECKING",
    )
    assert done.status_code == 200, done.text
    return connection_id


async def a_good_sync(client: httpx.AsyncClient, connection_id: str, *, token: str) -> None:
    """One sync that works, so a later failure has rows to leave alone."""
    ran = await sync.sync_connection(client, connection_id, token=token)
    assert ran.status_code == 200, ran.text
    assert ran.json()["run"]["outcome"] == "SUCCEEDED", ran.text


async def the_next_sync(
    client: httpx.AsyncClient, connection_id: str, *, clock: FixedClock, token: str
) -> dict[str, Any]:
    """The run of a sync an hour after the last one (`SYN-R22`), whose answer is checked."""
    ran = await sync.sync_an_hour_later(client, connection_id, clock=clock, token=token)
    assert ran.status_code == 200, ran.text
    run: dict[str, Any] = ran.json()["run"]
    return run


async def the_state_of(client: httpx.AsyncClient, connection_id: str) -> tuple[str, str]:
    """One connection's state and the sentence it is shown with (`SYN-R30`, `PLD-R19`)."""
    listed = await sync.read_connections(client)
    held = [one for one in listed.json()["connections"] if one["id"] == connection_id]
    assert len(held) == 1
    return str(held[0]["state"]), str(held[0]["state_text"])


async def the_rows(database: TestDatabase) -> list[tuple[str, str]]:
    """Every stored transaction as its id and amount, which a failed run must leave as it was."""
    held = await accounts_api.transaction_rows(database)
    return sorted((str(row["source_id"]), str(row["amount_minor"])) for row in held)


# --- the table of `PLD-R18` (`PLD-S22`) --------------------------------------------------------


@pytest.mark.anyio
async def test_PLD_S22_a_login_that_needs_the_member_is_one_request_and_needs_reattach(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-S22`, `PLD-R18`: `ITEM_LOGIN_REQUIRED` once, no retry, no stored row changed."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        await a_good_sync(sam, connection_id, token=token)
        held = await the_rows(database)
        assert len(held) == THE_ROWS_A_SYNC_STORES
        reached = len(plaid.requests_to(ACCOUNTS_PATH))
        plaid.errors[ACCOUNTS_PATH] = [(400, "ITEM_LOGIN_REQUIRED")]

        run = await the_next_sync(sam, connection_id, clock=clock, token=token)

        assert run["outcome"] == "FAILED", run
        assert len(plaid.requests_to(ACCOUNTS_PATH)) == reached + 1, "more than one request"
        assert waits.waits == [], "a login that needs the member was retried"
        assert await the_rows(database) == held
        assert await the_state_of(sam, connection_id) == ("NEEDS_REATTACH", THE_SIGN_IN)


@pytest.mark.anyio
@pytest.mark.parametrize("code", ["ACCESS_NOT_GRANTED", "ITEM_NOT_FOUND", "INVALID_ACCESS_TOKEN"])
async def test_PLD_S22_the_other_three_codes_of_the_same_kind_are_read_the_same_way(
    database: TestDatabase,
    clock: FixedClock,
    plaid: FakePlaid,
    waits: RecordedWaits,
    code: str,
) -> None:
    """`PLD-R18`: four codes, one state, and none is retried."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        plaid.errors[ACCOUNTS_PATH] = [(400, code)]
        run = await the_next_sync(sam, connection_id, clock=clock, token=token)
        assert run["outcome"] == "FAILED", run
        assert waits.waits == []
        assert await the_state_of(sam, connection_id) == ("NEEDS_REATTACH", THE_SIGN_IN)


@pytest.mark.anyio
async def test_PLD_S22_only_reconnect_with_plaid_returns_the_connection_to_active(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-R18`, `SYN-R33`: a later sync is refused and asks nothing of Plaid; Reconnect works."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        plaid.errors[ACCOUNTS_PATH] = [(400, "ITEM_LOGIN_REQUIRED")]
        await the_next_sync(sam, connection_id, clock=clock, token=token)
        reached = len(plaid.requests)

        refused = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=token)
        assert refused.status_code == 409, refused.text
        assert len(plaid.requests) == reached, "a connection that waits was called"

        back = await reconnect_with_plaid(sam, connection_id, token=token)
        assert back.status_code == 200, back.text
        assert (await the_state_of(sam, connection_id))[0] == "ACTIVE"


@pytest.mark.anyio
async def test_PLD_S22_refused_keys_stop_every_plaid_connection_and_new_keys_let_the_next_run_go(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-S22`, `PLD-R18`: the keys are the household's, so one refusal stops all of them."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        first = await a_mapped_bank(sam, token=token)
        second_made = await connect_a_bank(sam, token=token)
        assert second_made.status_code == 201, second_made.text
        second = str(second_made.json()["connection"]["id"])
        plaid.errors[ACCOUNTS_PATH] = [(401, "INVALID_API_KEYS")]

        run = await the_next_sync(sam, first, clock=clock, token=token)

        assert run["outcome"] == "FAILED", run
        assert waits.waits == [], "refused keys were retried"
        assert await the_state_of(sam, first) == ("NEEDS_ATTENTION", THE_KEYS)
        assert await the_state_of(sam, second) == ("NEEDS_ATTENTION", THE_KEYS)

        # Keys that `PLD-R01` accepts let the next run proceed, and a success is the proof.
        assert (await enter_plaid_keys(sam, token=token)).status_code == 200
        again = await the_next_sync(sam, first, clock=clock, token=token)
        assert again["outcome"] == "SUCCEEDED", again
        assert (await the_state_of(sam, first))[0] == "ACTIVE"
        recovered = await the_next_sync(sam, second, clock=clock, token=token)
        assert recovered["outcome"] == "SUCCEEDED", recovered
        assert (await the_state_of(sam, second))[0] == "ACTIVE"


@pytest.mark.anyio
async def test_PLD_S22_a_disconnected_connection_is_left_disconnected_by_refused_keys(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-R18`, `SYN-R12`: a removed connection holds no credential and no state moves it."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        first = await a_mapped_bank(sam, token=token)
        second_made = await connect_a_bank(sam, token=token)
        second = str(second_made.json()["connection"]["id"])
        gone = await sync.disconnect_connection(sam, second, token=token)
        assert gone.status_code == 200, gone.text
        plaid.errors[ACCOUNTS_PATH] = [(401, "INVALID_API_KEYS")]
        await the_next_sync(sam, first, clock=clock, token=token)
        assert (await the_state_of(sam, second))[0] == "DISCONNECTED"
        assert (await the_state_of(sam, first))[0] == "NEEDS_ATTENTION"


@pytest.mark.anyio
async def test_PLD_S22_a_product_not_ready_answer_succeeds_with_nothing_stored_and_no_new_cursor(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-S22`, `PLD-R18`: the first pull is not finished, which is no failure."""
    plaid.errors[SYNC_PATH] = [(400, "PRODUCT_NOT_READY")]
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        ran = await sync.sync_connection(sam, connection_id, token=token)
        assert ran.status_code == 200, ran.text
        run = ran.json()["run"]
        assert run["outcome"] == "SUCCEEDED", run
        assert (run["added"], run["snapshots"]) == (0, 0)
        assert "still preparing" in str(run["error_text"]), run
        assert waits.waits == []
        assert await the_rows(database) == []
        assert await sync.rows(database, account_tables.balance_snapshots) == []
        items = await sync.rows(database, tables.plaid_items)
        assert items[0]["cursor"] is None, "the cursor moved"
        assert await the_state_of(sam, connection_id) == ("ACTIVE", THE_WORKING)

        # The accounts stay listed and are not read as dropped by the bank (`SYN-R45`).
        listed = await sync.read_reported_accounts(sam, connection_id, token=token)
        assert not any(one["no_longer_reported"] for one in listed.json()["accounts"])

        later = await the_next_sync(sam, connection_id, clock=clock, token=token)
        assert later["added"] == THE_ROWS_A_SYNC_STORES, "the next run reads from the start"


@pytest.mark.anyio
async def test_PLD_S22_an_institution_that_is_down_twice_then_answers_succeeds_after_the_retries(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-S22`, `PLD-R18`, `SYN-R42`: two waits, then the page."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        plaid.errors[SYNC_PATH] = [(400, "INSTITUTION_DOWN"), (400, "INSTITUTION_DOWN")]
        ran = await sync.sync_connection(sam, connection_id, token=token)
        run = ran.json()["run"]
        assert run["outcome"] == "SUCCEEDED", run
        assert waits.waits == [1.0, 2.0]
        assert len(await the_rows(database)) == THE_ROWS_A_SYNC_STORES
        assert (await the_state_of(sam, connection_id))[0] == "ACTIVE"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("status", "code"),
    [(429, "RATE_LIMIT_EXCEEDED"), (400, "INSTITUTION_NOT_RESPONDING")],
)
async def test_PLD_S22_a_source_that_never_answers_ends_needs_attention_after_three_waits(
    database: TestDatabase,
    clock: FixedClock,
    plaid: FakePlaid,
    waits: RecordedWaits,
    status: int,
    code: str,
) -> None:
    """`PLD-R18`, `SYN-R42`: three retries, then `NEEDS_ATTENTION` in Plaid's words."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        plaid.always[SYNC_PATH] = (status, code)
        run = (await sync.sync_connection(sam, connection_id, token=token)).json()["run"]
        assert run["outcome"] == "FAILED", run
        assert waits.waits == [1.0, 2.0, 4.0]
        assert await the_rows(database) == []
        assert await the_state_of(sam, connection_id) == ("NEEDS_ATTENTION", THE_SILENCE)


@pytest.mark.anyio
async def test_PLD_S22_too_much_history_is_needs_attention_and_is_not_retried(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-S22`, `PLD-S23`, `PLD-R18`: Plaid's own limit, in the sentence of `PLD-R19`."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        plaid.errors[SYNC_PATH] = [(400, "TRANSACTIONS_SYNC_ITEM_LIMIT_EXCEEDED")]
        run = (await sync.sync_connection(sam, connection_id, token=token)).json()["run"]
        assert run["outcome"] == "FAILED", run
        assert waits.waits == []
        assert len(plaid.requests_to(SYNC_PATH)) == 1
        assert await the_state_of(sam, connection_id) == ("NEEDS_ATTENTION", THE_HISTORY)


@pytest.mark.anyio
async def test_PLD_S22_a_code_the_table_does_not_name_is_needs_attention_and_not_payment_due(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-S22`, `PLD-R18`: no answer sets `PAYMENT_DUE`, even one that says it is owed."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        plaid.always[SYNC_PATH] = (402, "PAYMENT_REQUIRED")
        run = (await sync.sync_connection(sam, connection_id, token=token)).json()["run"]
        assert run["outcome"] == "FAILED", run
        assert waits.waits == []
        assert await the_state_of(sam, connection_id) == ("NEEDS_ATTENTION", THE_SILENCE)


@pytest.mark.anyio
async def test_PLD_S22_an_answer_that_cannot_be_read_changes_nothing(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-R18`, `SYN-R43`: a body that is not JSON stores nothing and keeps the cursor."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        await a_good_sync(sam, connection_id, token=token)
        held = await the_rows(database)
        kept = (await sync.rows(database, tables.plaid_items))[0]["cursor"]
        plaid.malformed = True
        run = await the_next_sync(sam, connection_id, clock=clock, token=token)
        assert run["outcome"] == "FAILED", run
        assert await the_rows(database) == held
        assert (await sync.rows(database, tables.plaid_items))[0]["cursor"] == kept
        assert (await the_state_of(sam, connection_id))[0] == "NEEDS_ATTENTION"


# --- the sentences of `PLD-R19` (`PLD-S23`) ----------------------------------------------------


@pytest.mark.anyio
async def test_PLD_S23_a_later_success_replaces_the_failure_sentence_with_the_working_one(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-S23`, `SYN-R30`: the sentence follows the outcome, so a success is `ACTIVE`'s words."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        plaid.errors[SYNC_PATH] = [(400, "TRANSACTIONS_SYNC_ITEM_LIMIT_EXCEEDED")]
        await the_next_sync(sam, connection_id, clock=clock, token=token)
        assert await the_state_of(sam, connection_id) == ("NEEDS_ATTENTION", THE_HISTORY)
        await the_next_sync(sam, connection_id, clock=clock, token=token)
        assert await the_state_of(sam, connection_id) == ("ACTIVE", THE_WORKING)


@pytest.mark.anyio
async def test_PLD_S23_the_validation_call_leaves_the_same_state_and_words_as_a_sync(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-R18`, `SYN-R08`: the one table reads both the validation and the sync."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        plaid.errors[ACCOUNTS_PATH] = [(400, "ITEM_LOGIN_REQUIRED")]
        validated = await sync.validate_connection(sam, connection_id, token=token)
        assert validated.status_code == 200, validated.text
        assert await the_state_of(sam, connection_id) == ("NEEDS_REATTACH", THE_SIGN_IN)


# --- Disconnect (`PLD-R20`, `PLD-S24`) ---------------------------------------------------------


@pytest.mark.anyio
async def test_PLD_S24_disconnect_removes_the_item_once_before_the_token_is_deleted(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-S24`, `PLD-R20`: `/item/remove` carries the token the row held, then the row loses
    it.
    """
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        await a_good_sync(sam, connection_id, token=token)
        held = await the_rows(database)

        gone = await sync.disconnect_connection(sam, connection_id, token=token)

        assert gone.status_code == 200, gone.text
        assert gone.json()["connection"]["state"] == "DISCONNECTED"
        assert gone.json()["item_removal"] == "REMOVED"
        removals = plaid.requests_to(REMOVE_PATH)
        assert len(removals) == 1, "/item/remove was not called exactly once"
        assert removals[0].body.get("access_token") == ACCESS_TOKEN
        row = await sync.connection_row(database, connection_id)
        assert row is not None
        assert row["encrypted_access_url"] is None
        assert row["state"] == "DISCONNECTED"
        assert await the_rows(database) == held, "a disconnect changed a stored transaction"


@pytest.mark.anyio
async def test_PLD_S24_a_failed_item_remove_does_not_stop_the_disconnect_and_the_page_says_so(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-S24`, `PLD-R20`: the token is gone, and the Item can still show in Plaid's Dashboard."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        plaid.remove_status = 500

        gone = await sync.disconnect_connection(sam, connection_id, token=token)

        assert gone.status_code == 200, gone.text
        assert gone.json()["connection"]["state"] == "DISCONNECTED"
        assert gone.json()["item_removal"] == "NOT_REMOVED"
        row = await sync.connection_row(database, connection_id)
        assert row is not None
        assert row["encrypted_access_url"] is None
        events = await identity.audit_rows(database, "connection_disconnected")
        assert len(events) == 1


@pytest.mark.anyio
async def test_PLD_S24_an_item_plaid_does_not_know_is_still_a_disconnect_that_says_so(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-R20`: a refusal, a refused token or a dropped connection are each a failed remove."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        plaid.errors[REMOVE_PATH] = [(400, "ITEM_NOT_FOUND")]
        gone = await sync.disconnect_connection(sam, connection_id, token=token)
        assert gone.status_code == 200, gone.text
        assert gone.json()["item_removal"] == "NOT_REMOVED"
        assert (await the_state_of(sam, connection_id))[0] == "DISCONNECTED"


@pytest.mark.anyio
async def test_PLD_S24_a_second_disconnect_is_refused_and_asks_plaid_nothing(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`SYN-R12`: a connection with no token has no Item to remove."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        connection_id = await a_mapped_bank(sam, token=token)
        first = await sync.disconnect_connection(sam, connection_id, token=token)
        assert first.status_code == 200, first.text
        again = await sync.disconnect_connection(sam, connection_id, token=token)
        assert again.status_code == 409, again.text
        assert len(plaid.requests_to(REMOVE_PATH)) == 1


@pytest.mark.anyio
async def test_PLD_S24_a_connection_that_never_checked_its_item_is_removed_the_same_way(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-R20`, `SYN-R52`: a connection with no mapped account is abandoned, and Plaid is told."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        assert (await enter_plaid_keys(sam, token=token)).status_code == 200
        made = await connect_a_bank(sam, token=token)
        connection_id = str(made.json()["connection"]["id"])

        gone = await sync.abandon_connection(sam, connection_id, token=token)

        assert gone.status_code == 200, gone.text
        assert gone.json()["item_removal"] == "REMOVED"
        removals = plaid.requests_to(REMOVE_PATH)
        assert len(removals) == 1
        assert removals[0].body.get("access_token") == ACCESS_TOKEN
        assert await sync.connection_row(database, connection_id) is None
        assert await sync.rows(database, tables.plaid_items) == []


@pytest.mark.anyio
async def test_PLD_S24_a_failed_remove_of_an_unchecked_connection_still_abandons_it(
    database: TestDatabase, clock: FixedClock, plaid: FakePlaid, waits: RecordedWaits
) -> None:
    """`PLD-R20`: the failed `/item/remove` does not stop the removal here either."""
    app = plaid_app(database, plaid=plaid, clock=clock, sleeper=waits)
    async with api.signed_in(app) as (sam, token):
        assert (await enter_plaid_keys(sam, token=token)).status_code == 200
        made = await connect_a_bank(sam, token=token)
        connection_id = str(made.json()["connection"]["id"])
        plaid.remove_status = 500
        gone = await sync.abandon_connection(sam, connection_id, token=token)
        assert gone.status_code == 200, gone.text
        assert gone.json()["item_removal"] == "NOT_REMOVED"
        assert await sync.connection_row(database, connection_id) is None
