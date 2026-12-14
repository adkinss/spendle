"""What a failed PayPal run leaves: `PPL-S19` to `PPL-S21` (slice 23.5).

A connection by sync is made, its USD balance is mapped, and a sync runs against the fake of
`specs/014-paypal.md` section 4 over a real socket — through the route, over the real schema. Every
assertion is a fact about a stored row, a connection's state, the sentence that state is shown with,
or a run's own record.

**The waits are recorded, not slept.** `SYN-R42` asks for three retries with increasing waits, so
the application is built with a sleeper that writes each wait down — the clock's sibling seam — and
a test proves the waits rather than spending them. That is also how "not retried" is proved: a
refused credential and a refused permission make *no* waits at all.

**The screen is 23.8's.** `PPL-S21` is the View page, and what a server can be held to now is the
half it owns: the sentence `SYN-R30` and `PPL-R19` ask a connection's state to be shown with, in the
response the page draws — the same half `test_SYN_S35` holds for SimpleFIN in
`tests/integration/sync/test_failures.py`.

**The sentences are written out here rather than read from the module under test**, so a sentence
that drifts fails rather than agreeing with itself. They are the words the approved pages draw
(`docs/mocks/phase-23-paypal/states.html` and `view-paypal.html`), and the third of them is
`SYN-R30`'s own sentence for `NEEDS_ATTENTION` with *PayPal* where it says *the bank*.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.paypal import a_paypal_connection, paypal_app
from tests.support.paypal_fake import FakePayPal

NOW = datetime(2026, 11, 8, 12, 0, tzinfo=UTC)
#: `PPL-R09`: the currency the fake reports a balance in and the household keeps its money in.
USD = "USD"
#: What one sync of the fake's default fixture stores, which every "nothing moved" check compares.
THE_ROWS_A_SYNC_STORES = 5
#: `PPL-R19`: the four sentences a PayPal connection can be left shown with.
THE_ACTIVE = "Everything is working. Spendle checks PayPal once a day."
THE_CREDENTIAL_REFUSED = (
    "PayPal refuses the client ID and secret that Spendle holds."
    " Paste a new client ID and secret on Edit."
)
THE_TRANSACTION_SEARCH_REFUSED = (
    "PayPal refuses Transaction search for this app."
    " Turn on Transaction search for the app in the PayPal developer dashboard."
)
THE_SOURCE_DID_NOT_ANSWER = (
    "PayPal didn't answer. Nothing was lost, and Spendle tries again at the next daily sync."
)


class RecordedWaits:
    """`SYN-R42`: the waits a retry made, in the order it made them, and no real sleeping."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def waits() -> RecordedWaits:
    """The sleeper every application in this file is built with (`SYN-R42`)."""
    return RecordedWaits()


async def a_mapped_connection(
    client: httpx.AsyncClient, *, token: str, name: str = "Shop PayPal"
) -> tuple[str, str]:
    """A connection by sync whose USD balance is mapped, and the account it feeds (`PPL-R09`).

    Two acts come first: the connection is made (`PPL-R02`) and the validation call of `SYN-R08` is
    what reads the balances, so the reported accounts exist before anything is mapped. A connection
    made by sync is stored *unchecked* and reports nothing until that read — which is why a test
    sets a failure knob *after* this helper rather than before it.

    The mapping names `WALLET` because that is the only type a balance at PayPal can be (`PPL-R04`
    as restated on 2026-12-14, `SYN-R15`), and the helper's own default is a bank account's type.
    """
    connection_id = await a_paypal_connection(client, token=token, name=name)
    answered = await sync.validate_connection(client, connection_id, token=token)
    assert answered.status_code == 200, answered.text
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    assert listed.status_code == 200, listed.text
    mapped = await sync.map_reported_account(
        client,
        connection_id,
        sync.reported_account_id_for(listed, USD),
        token=token,
        name="PayPal balance",
        type="WALLET",
    )
    assert mapped.status_code == 200, mapped.text
    return connection_id, str(mapped.json()["reported_account"]["spendle_account_id"])


async def one_sync(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None
) -> httpx.Response:
    """One sync through the route, whose answer is checked before its record is read."""
    ran = await sync.sync_connection(client, connection_id, token=token)
    assert ran.status_code == 200, ran.text
    return ran


async def the_failed_run(database: TestDatabase) -> dict[str, Any]:
    """The one failed run, read from the row (`SYN-R47`) rather than from the answer."""
    runs = await sync.run_rows(database)
    failed = [run for run in runs if run["outcome"] == "FAILED"]
    assert len(failed) == 1, f"{len(failed)} runs failed, and this test is about one"
    return failed[0]


def the_states(listed: httpx.Response) -> dict[str, tuple[str, str]]:
    """Each connection's state and its own sentence, keyed by the connection's id (`SYN-R30`)."""
    return {
        str(one["id"]): (str(one["state"]), str(one["state_text"]))
        for one in listed.json()["connections"]
    }


@pytest.mark.anyio
async def test_PPL_S19_a_401_leaves_the_connection_needing_reattach_after_one_attempt(
    database: TestDatabase, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`PPL-S19`, `PPL-R18`: a refused credential is not called again, and nothing stored moved.

    PayPal answers the first read of the window with `401`, which is the credential refused: one
    request, no wait at all, and a state only a new client ID and secret ends (`PPL-R07`). Every row
    the earlier success stored is exactly as it was, because a failure never rewrites a transaction.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock, sleeper=waits)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token)
            good = await one_sync(sam, connection_id, token=sam_token)
            assert good.json()["run"]["added"] == THE_ROWS_A_SYNC_STORES
            stored = await accounts_api.transaction_rows(database, account_id=account_id)

            reached = len(paypal.transaction_requests)
            paypal.transactions_status = 401
            failed = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            listed = await sync.read_connections(sam)

        after = await accounts_api.transaction_rows(database, account_id=account_id)

    assert failed.status_code == 200, failed.text
    assert failed.json()["run"]["outcome"] == "FAILED"
    assert len(paypal.transaction_requests) == reached + 1, "a refused credential was called again"
    assert waits.waits == [], "a refused credential was waited on"
    assert the_states(listed)[connection_id] == ("NEEDS_REATTACH", THE_CREDENTIAL_REFUSED)
    assert after == stored, "a failed run moved a stored row"
    run = await the_failed_run(database)
    assert run["transactions_added"] == 0
    assert run["ended_at"] is not None


@pytest.mark.anyio
async def test_PPL_S19_a_403_not_authorized_leaves_needs_attention_after_one_attempt(
    database: TestDatabase, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`PPL-S19`, `PPL-R18`, `PPL-R19`: the app may not search, and the sentence says what to fix.

    A refused permission is not a refused credential: the two values Spendle holds are good, and
    what is missing is a switch in the PayPal developer dashboard. So the state is `NEEDS_ATTENTION`
    rather than `NEEDS_REATTACH`, no request is repeated, and the run's own record says the same
    words the state does — one failure, one sentence, wherever a member reads it.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock, sleeper=waits)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, _ = await a_mapped_connection(sam, token=sam_token)
            reached = len(paypal.transaction_requests)
            paypal.not_authorized = True
            failed = await sync.sync_connection(sam, connection_id, token=sam_token)
            listed = await sync.read_connections(sam)

    assert failed.status_code == 200, failed.text
    assert failed.json()["run"]["outcome"] == "FAILED"
    assert len(paypal.transaction_requests) == reached + 1, "a refused permission was called again"
    assert waits.waits == [], "a refused permission was waited on"
    assert the_states(listed)[connection_id] == (
        "NEEDS_ATTENTION",
        THE_TRANSACTION_SEARCH_REFUSED,
    )
    run = await the_failed_run(database)
    assert run["error_text"] == THE_TRANSACTION_SEARCH_REFUSED


@pytest.mark.anyio
async def test_PPL_S20_a_429_twice_then_the_page_is_retried_into_one_success(
    database: TestDatabase, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`PPL-S20`, `PPL-R18`, `SYN-R42`: a source asking Spendle to slow down is waited on and read.

    Two `429` answers and then the page: the run tries again after a wait, then after a longer one,
    and the third attempt reads the window — one run, one success, and every row stored once. The
    waits are the rule's and they increase, so a source having a moment is not hammered.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock, sleeper=waits)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token)
            reached = len(paypal.transaction_requests)
            paypal.transactions_statuses = [429, 429]
            synced = await one_sync(sam, connection_id, token=sam_token)
            listed = await sync.read_connections(sam)

        stored = await accounts_api.transaction_rows(database, account_id=account_id)

    assert synced.json()["run"]["outcome"] == "SUCCEEDED"
    assert synced.json()["run"]["added"] == THE_ROWS_A_SYNC_STORES
    assert len(paypal.transaction_requests) > reached + 2, (
        "the refused attempts are not in the count"
    )
    assert len(waits.waits) == 2, "two refusals and two waits"
    assert waits.waits[0] < waits.waits[1], "the waits increase"
    assert the_states(listed)[connection_id] == ("ACTIVE", THE_ACTIVE)
    assert len(stored) == THE_ROWS_A_SYNC_STORES


@pytest.mark.anyio
async def test_PPL_S20_an_answer_that_cannot_be_read_changes_nothing_but_the_failure(
    database: TestDatabase, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`PPL-S20`, `PPL-R18`, `SYN-R43`: an answer that arrived is an answer, and it is not retried.

    The fake answers a page that is not JSON: nothing is stored, every row the earlier success wrote
    is where it was, no request is repeated, and the run is recorded with the failure's own sentence
    — which says what could not be read. The state is the one `SYN-R30` gives a failed attempt, and
    the sentence is PayPal's own form of it.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock, sleeper=waits)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token)
            good = await one_sync(sam, connection_id, token=sam_token)
            assert good.json()["run"]["added"] == THE_ROWS_A_SYNC_STORES
            stored = await accounts_api.transaction_rows(database, account_id=account_id)

            reached = len(paypal.transaction_requests)
            paypal.malformed = True
            failed = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            listed = await sync.read_connections(sam)

        after = await accounts_api.transaction_rows(database, account_id=account_id)

    assert failed.status_code == 200, failed.text
    assert failed.json()["run"]["outcome"] == "FAILED"
    assert len(paypal.transaction_requests) == reached + 1, "an answer that arrived was retried"
    assert waits.waits == [], "an unreadable answer was waited on"
    assert the_states(listed)[connection_id] == ("NEEDS_ATTENTION", THE_SOURCE_DID_NOT_ANSWER)
    assert after == stored, "an unreadable answer moved a stored row"
    run = await the_failed_run(database)
    sentence = str(run["error_text"])
    assert sentence, "the run recorded a failure with no sentence at all"
    assert "could not be read" in sentence, f"the sentence does not say what happened: {sentence}"


@pytest.mark.anyio
async def test_PPL_S20_no_paypal_answer_leaves_the_connection_payment_due(
    database: TestDatabase, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`PPL-S20`, `PPL-R18`: a `402` is no billing state of PayPal's, and a `5xx` is not one either.

    `PAYMENT_DUE` is the SimpleFIN Bridge's lapsed subscription, so a `402` — the number that means
    exactly that to the Bridge — leaves a PayPal connection needing attention like any other status
    Spendle cannot use, and a `5xx` leaves it the same. Neither is retried into a fourth call here:
    a refused status is an answer.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock, sleeper=waits)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, _ = await a_mapped_connection(sam, token=sam_token)
            paypal.transactions_status = 402
            failed = await sync.sync_connection(sam, connection_id, token=sam_token)
            listed = await sync.read_connections(sam)

    assert failed.status_code == 200, failed.text
    assert failed.json()["run"]["outcome"] == "FAILED"
    state, sentence = the_states(listed)[connection_id]
    assert state != "PAYMENT_DUE", "a PayPal answer set SimpleFIN's billing state"
    assert (state, sentence) == ("NEEDS_ATTENTION", THE_SOURCE_DID_NOT_ANSWER)
    assert waits.waits == [], "a refused status was retried"


@pytest.mark.anyio
async def test_PPL_S21_each_state_a_paypal_answer_leaves_is_said_in_paypals_own_words(
    database: TestDatabase, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`PPL-S21`, `PPL-R19`: four connections, four sentences, each naming PayPal and what to do.

    The two `NEEDS_ATTENTION` rows are the rule's own point: a refused permission and a source that
    did not answer are *one* state and *two* sentences, and which one is shown is the last attempt's
    own outcome rather than a second state. No PayPal answer leaves `PAYMENT_DUE`, so the four
    sentences here are every one a PayPal connection can be shown with.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock, sleeper=waits)
        async with api.signed_in(app) as (sam, sam_token):
            # None of the four is mapped, and none needs to be: what this test reads is the state a
            # run leaves, which is recorded whether or not the connection feeds an account. One
            # reported account can be mapped by one connection only (`SYN-R19`), and PayPal's own
            # accounts are keyed by their currency, so four mapped connections of one household is a
            # thing this rule makes impossible rather than a thing this test avoids.
            working = await a_paypal_connection(sam, token=sam_token, name="Working")
            answered = await one_sync(sam, working, token=sam_token)
            assert answered.json()["run"]["outcome"] == "SUCCEEDED"

            refused = await a_paypal_connection(sam, token=sam_token, name="Refused")
            paypal.transactions_status = 401
            assert (await one_sync(sam, refused, token=sam_token)).json()["run"]["outcome"] == (
                "FAILED"
            )

            forbidden = await a_paypal_connection(sam, token=sam_token, name="Not allowed")
            paypal.transactions_status = 200
            paypal.not_authorized = True
            assert (await one_sync(sam, forbidden, token=sam_token)).json()["run"]["outcome"] == (
                "FAILED"
            )

            quiet = await a_paypal_connection(sam, token=sam_token, name="Quiet")
            paypal.not_authorized = False
            paypal.transactions_status = 500
            assert (await one_sync(sam, quiet, token=sam_token)).json()["run"]["outcome"] == (
                "FAILED"
            )

            listed = await sync.read_connections(sam)

        states = the_states(listed)

    assert states[working] == ("ACTIVE", THE_ACTIVE)
    assert states[refused] == ("NEEDS_REATTACH", THE_CREDENTIAL_REFUSED)
    assert states[forbidden] == ("NEEDS_ATTENTION", THE_TRANSACTION_SEARCH_REFUSED)
    assert states[quiet] == ("NEEDS_ATTENTION", THE_SOURCE_DID_NOT_ANSWER)
    assert set(states.values()) == {
        ("ACTIVE", THE_ACTIVE),
        ("NEEDS_REATTACH", THE_CREDENTIAL_REFUSED),
        ("NEEDS_ATTENTION", THE_TRANSACTION_SEARCH_REFUSED),
        ("NEEDS_ATTENTION", THE_SOURCE_DID_NOT_ANSWER),
    }
    for state, sentence in states.values():
        assert "PayPal" in sentence, f"the sentence of {state} does not name PayPal: {sentence}"
