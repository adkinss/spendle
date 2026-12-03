"""The acts on one of a bill's dates, over real HTTP — slice 5.7's `BIL-S24`, `S28` to `S34`.
A date is where a member's hand meets the rule: a payment may arrive and pay it (`BIL-R25`), a
member may tie one to it (`BIL-R26`), take one off it, skip it (`BIL-R30`) or accept the price it
carried (`BIL-R35`). Every one of those is one transaction of writes behind the route, and each test
reads the date, the transaction and the trail back afterwards — because what a member decided is the
row, not the answer.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from tests.support import accounts as accounts_api
from tests.support import bills as bills_api
from tests.support import identity
from tests.support.api import app_on, signed_in
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


async def an_account(
    client: httpx.AsyncClient, *, token: str, name: str = "Everyday Checking"
) -> str:
    """One account, made the way a member makes one (`ACC-R05`)."""
    made = await accounts_api.create_account(client, token=token, name=name)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def a_transaction(
    client: httpx.AsyncClient,
    *,
    token: str,
    account_id: str,
    posted_date: str,
    amount: str,
    description: str = "GYM",
    payee: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    """One row, entered the way a member enters one (`ACC-R19`)."""
    made = await accounts_api.create_transaction(
        client,
        token=token,
        account_id=account_id,
        posted_date=posted_date,
        amount=amount,
        description=description,
        payee=payee,
        note=note,
    )
    assert made.status_code == 201, made.text
    return dict(made.json()["transaction"])


async def a_gym_bill(
    client: httpx.AsyncClient,
    *,
    token: str,
    account_id: str,
    next_due_date: str = "2026-12-05",
    expected_amount: str = "-15.99",
    cadence: str = "MONTHLY",
) -> dict[str, object]:
    """One bill, added by hand with the text a payment is looked for by (`BIL-R22`)."""
    made = await bills_api.add_bill(
        client,
        token=token,
        description="GYM",
        expected_amount=expected_amount,
        cadence=cadence,
        next_due_date=next_due_date,
        account_id=account_id,
        match_text="GYM",
    )
    assert made.status_code == 201, made.text
    return dict(made.json()["bill"])


async def the_dates(client: httpx.AsyncClient, bill_id: str) -> list[dict[str, Any]]:
    """One bill's dates with their states, in date order (`BIL-R29`)."""
    read = await bills_api.read_occurrences(client, bill_id)
    assert read.status_code == 200, read.text
    return list(read.json()["occurrences"])


@pytest.mark.anyio
async def test_BIL_S28_a_payment_inside_the_window_pays_the_date_when_the_row_arrives(
    database: TestDatabase,
) -> None:
    """`BIL-R22`, `BIL-R25`, `BIL-R28`: the rule runs at the accounts area's own act.

    The row is entered through `POST /api/transactions`, which is the route a member uses — and the
    matching that pays the date is the same act, inside the same transaction, because `BIL-R25` says
    so. What the row holds afterwards is `BIL-R28`: matching wrote one column of the *date* and
    touched nothing about the transaction, which this reads back field by field.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        bill = await a_gym_bill(browser, token=token, account_id=account_id)
        row = await a_transaction(
            browser,
            token=token,
            account_id=account_id,
            posted_date="2026-12-06",
            amount="-16.00",
            payee="The Gym",
            note="December",
        )
        dates = await the_dates(browser, str(bill["id"]))
        unchanged = (await browser.get(f"/api/transactions/{row['id']}")).json()["transaction"]

    assert next(one["state"] for one in dates) == "PAID"
    assert dates[0]["paid_transaction_id"] == row["id"]
    assert [one["state"] for one in dates][1:] == ["UPCOMING"] * 11
    assert unchanged == row
    assert (unchanged["amount_minor"], unchanged["description"]) == (-1600, "GYM")
    assert (unchanged["payee"], unchanged["note"]) == ("The Gym", "December")
    assert unchanged["category_id"] is None


@pytest.mark.anyio
async def test_BIL_S24_an_unlink_opens_the_date_and_leaves_the_transaction_alone(
    database: TestDatabase,
) -> None:
    """`BIL-R26`: the date opens, the row is untouched, and the act is in the trail.

    A date no transaction has paid has nothing to unlink, which is the act's own refusal.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        bill = await a_gym_bill(browser, token=token, account_id=account_id)
        dates = await the_dates(browser, str(bill["id"]))
        occurrence_id = str(dates[0]["id"])
        nothing_to_unlink = await bills_api.unlink_occurrence(browser, occurrence_id, token=token)

        row = await a_transaction(
            browser,
            token=token,
            account_id=account_id,
            posted_date="2026-12-06",
            amount="-16.00",
        )
        opened = await bills_api.unlink_occurrence(browser, occurrence_id, token=token)
        afterwards = await the_dates(browser, str(bill["id"]))
        still_there = (await browser.get(f"/api/transactions/{row['id']}")).json()["transaction"]

    assert (nothing_to_unlink.status_code, nothing_to_unlink.json()["error"]["code"]) == (
        409,
        "bill_occurrence_not_paid",
    )
    assert opened.status_code == 200, opened.text
    assert opened.json()["occurrence"]["paid_transaction_id"] is None
    assert afterwards[0]["state"] == "DUE_SOON"
    assert still_there == row
    assert len(await identity.audit_rows(database, kind="bill_occurrence_unlinked")) == 1


@pytest.mark.anyio
async def test_BIL_S29_a_skip_settles_a_date_and_leaves_the_link_nothing_to_pay(
    database: TestDatabase,
) -> None:
    """`BIL-R30`: one act, one record, and the date out of the upcoming list.

    `BIL-R30`'s other half — that the amount stops being counted as committed — is the forecast's
    figure (`FCT-R08`, phase 6); what this reads is what this area holds: the state, the list, the
    trail, and the two refusals a second skip and a link to a skipped date meet.

    The bill is weekly so that the thirty days `BIL-R33` covers hold more than the date that is
    skipped: with a monthly one the list would be empty either way and the assertion would say
    nothing about what a skip took out of it.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        bill = await a_gym_bill(browser, token=token, account_id=account_id, cadence="WEEKLY")
        dates = await the_dates(browser, str(bill["id"]))
        occurrence_id = str(dates[0]["id"])
        row = await a_transaction(
            browser,
            token=token,
            account_id=account_id,
            posted_date="2026-12-06",
            amount="-18.00",
        )

        skipped = await bills_api.skip_occurrence(browser, occurrence_id, token=token)
        afterwards = await the_dates(browser, str(bill["id"]))
        upcoming = (await bills_api.read_upcoming(browser)).json()["entries"]
        twice = await bills_api.skip_occurrence(browser, occurrence_id, token=token)
        linked = await bills_api.link_occurrence(
            browser, occurrence_id, token=token, transaction_id=str(row["id"])
        )

    assert skipped.status_code == 200, skipped.text
    assert skipped.json()["occurrence"]["skipped_at"] == "2026-12-01T12:00:00+00:00"
    assert afterwards[0]["state"] == "SKIPPED"
    assert afterwards[0]["text"] == "Skipped"
    assert [entry["occurrence"]["due_date"] for entry in upcoming] == [
        "2026-12-12",
        "2026-12-19",
        "2026-12-26",
    ]
    assert (twice.status_code, twice.json()["error"]["code"]) == (
        409,
        "bill_occurrence_already_skipped",
    )
    assert (linked.status_code, linked.json()["error"]["code"]) == (
        409,
        "bill_occurrence_is_skipped",
    )
    assert len(await identity.audit_rows(database, kind="bill_occurrence_skipped")) == 1


@pytest.mark.anyio
async def test_BIL_S30_a_paused_bills_past_date_is_shown_as_paused_and_never_overdue(
    database: TestDatabase,
) -> None:
    """`BIL-R32`: the sixth state, and the one thing it is not.

    The date is behind the fixed clock's day with its window closed, so it is overdue while the bill
    is confirmed — and the same date, of the same bill, is shown as paused once the bill is. Nothing
    about the date itself moved: the state is derived (`BIL-R29`), and a pause is the state it is
    derived through.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        bill = await a_gym_bill(
            browser, token=token, account_id=account_id, next_due_date="2026-11-21"
        )
        before = await the_dates(browser, str(bill["id"]))
        paused = await bills_api.pause_bill(browser, str(bill["id"]), token=token)
        after = await the_dates(browser, str(bill["id"]))

    assert paused.status_code == 200, paused.text
    assert before[0]["state"] == "OVERDUE"
    assert after[0]["state"] == "PAUSED"
    assert after[0]["text"] == "Paused"
    derived = ("state", "text")
    assert {key: value for key, value in after[0].items() if key not in derived} == {
        key: value for key, value in before[0].items() if key not in derived
    }


@pytest.mark.anyio
async def test_BIL_S33_and_S34_a_link_records_a_price_and_accepting_it_moves_the_amount(
    database: TestDatabase,
) -> None:
    """`BIL-R34`, `BIL-R35`: the entry a link records, and the act that makes it the bill's price.

    The row is outside the tolerance, so it pays nothing on its own (`BIL-R22`); a member ties it to
    the date by hand, which is the link and the price entry at once (`BIL-R34`) — and the bill's own
    expectation does not move, because `R34` says Spendle never changes it on its own. Accepting is
    the act that moves it: the entry keeps the member and the moment, the bill expects the new
    amount, the dates nobody has settled expect it too, and the date that was paid keeps what was
    expected of it (`R35`, `BIL-S34`'s own "the occurrence that was paid is unchanged").
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        bill = await a_gym_bill(browser, token=token, account_id=account_id)
        dates = await the_dates(browser, str(bill["id"]))
        occurrence_id = str(dates[0]["id"])
        row = await a_transaction(
            browser,
            token=token,
            account_id=account_id,
            posted_date="2026-12-06",
            amount="-18.00",
        )

        paid_nothing = await the_dates(browser, str(bill["id"]))
        linked = await bills_api.link_occurrence(
            browser, occurrence_id, token=token, transaction_id=str(row["id"])
        )
        history = (await bills_api.read_prices(browser, str(bill["id"]))).json()["prices"]
        unchanged_bill = (await bills_api.read_bill(browser, str(bill["id"]))).json()["bill"]
        accepted = await bills_api.accept_price(browser, str(history[0]["id"]), token=token)
        twice = await bills_api.accept_price(browser, str(history[0]["id"]), token=token)
        afterwards = await the_dates(browser, str(bill["id"]))
        history_after = (await bills_api.read_prices(browser, str(bill["id"]))).json()["prices"]

    assert paid_nothing[0]["state"] == "DUE_SOON"
    assert linked.status_code == 200, linked.text
    assert linked.json()["occurrence"]["paid_transaction_id"] == row["id"]

    assert len(history) == 1
    assert history[0]["previous_amount_minor"] == -1599
    assert history[0]["new_amount_minor"] == -1800
    assert history[0]["changed_on"] == "2026-12-06"
    assert history[0]["transaction_id"] == row["id"]
    assert (history[0]["accepted_at"], history[0]["accepted_by_member_id"]) == (None, None)
    assert unchanged_bill["expected_amount_minor"] == -1599

    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["bill"]["expected_amount_minor"] == -1800
    assert (twice.status_code, twice.json()["error"]["code"]) == (
        409,
        "bill_price_already_accepted",
    )
    assert history_after[0]["accepted_at"] == "2026-12-01T12:00:00+00:00"
    assert afterwards[0]["expected_amount_minor"] == -1599
    assert afterwards[0]["state"] == "PAID"
    assert {one["expected_amount_minor"] for one in afterwards[1:]} == {-1800}
    assert len(await identity.audit_rows(database, kind="bill_occurrence_linked")) == 1
    assert len(await identity.audit_rows(database, kind="bill_price_accepted")) == 1
