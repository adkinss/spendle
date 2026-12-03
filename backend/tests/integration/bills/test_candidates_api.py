"""The findings a member reads, and the acts on one — slice 5.7's half of `BIL-S10` and `S11`.

Detection is a computation over stored transactions (`BIL-R07`) and it runs over the rows the
accounts area's own routes wrote, driven here through the acts the way slice 5.1's tests drive it.
What this file adds is what a *screen* can reach: the findings no bill has come from yet, the
confirm and the dismiss, the dismissals a member can read and restore, and the payments near a date
that did not pay it — which is `BIL-R22`'s six conditions answered one row at a time, and the read
`BIL-R34`'s "suggested match that the tolerance refused" is drawn from.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest

from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import bills as bills_api
from tests.support import identity
from tests.support.api import app_on, joined, signed_in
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
    description: str,
    excluded_from_reports: bool = False,
) -> str:
    """One row, entered the way a member enters one (`ACC-R19`)."""
    made = await accounts_api.create_transaction(
        client,
        token=token,
        account_id=account_id,
        posted_date=posted_date,
        amount=amount,
        description=description,
        excluded_from_reports=excluded_from_reports,
    )
    assert made.status_code == 201, made.text
    return str(made.json()["transaction"]["id"])


async def a_finding(
    database: TestDatabase, client: httpx.AsyncClient, *, token: str, account_id: str
) -> str:
    """The state `BIL-S01` leaves, reached the way a member reaches it: three rows, then a run.

    The rows are `BIL-S01`'s own — -1599 on the 5th of three months — and the run is the act of
    slice 5.1, driven over the same database the application is answering from, because a run is
    nobody's act and has no route of its own.
    """
    for month in (10, 11, 12):
        await a_transaction(
            client,
            token=token,
            account_id=account_id,
            posted_date=f"2026-{month:02d}-05",
            amount="-15.99",
            description="NETFLIX",
        )
    household = await identity.the_household(database)
    async with bills_api.acts_on(database) as acts:
        found = await acts.run_detection(household_id=str(household["id"]))
    assert len(found) == 1, "the three rows of BIL-S01 are one candidate"
    return found[0].id


@pytest.mark.anyio
async def test_BIL_S10_and_S11_the_findings_are_the_ones_no_bill_has_come_from(
    database: TestDatabase,
) -> None:
    """`BIL-R11`, `BIL-R14`: a member reads the proposals, confirms one, and it leaves the list.

    The confirm carries one correction — the description — because `BIL-R14` makes all four prefills
    editable, and the answer is the bill that correction made: the amount, the cadence and the
    account come from the group, the description from the member, and the bill names the candidate
    it came from (`BIL-R10`). A candidate a bill came from is not a proposal any more, so the list
    is empty afterwards and a second answer about it is refused rather than recorded twice.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        candidate_id = await a_finding(database, browser, token=token, account_id=account_id)

        found = (await bills_api.read_candidates(browser)).json()["candidates"]
        confirmed = await bills_api.confirm_candidate(
            browser, candidate_id, token=token, description="NETFLIX PREMIUM"
        )
        afterwards = (await bills_api.read_candidates(browser)).json()["candidates"]
        again = await bills_api.dismiss_candidate(browser, candidate_id, token=token)

    assert len(found) == 1
    assert found[0]["id"] == candidate_id
    assert found[0]["merchant"] == "NETFLIX"
    assert found[0]["account_id"] == account_id
    assert found[0]["cadence"] == "MONTHLY"
    assert found[0]["day"] == 5
    assert found[0]["expected_amount_minor"] == -1599
    assert found[0]["occurrences"] == 3

    assert confirmed.status_code == 201, confirmed.text
    bill = confirmed.json()["bill"]
    assert bill["description"] == "NETFLIX PREMIUM"
    assert bill["expected_amount_minor"] == -1599
    assert bill["cadence"] == "MONTHLY"
    assert bill["account_id"] == account_id
    assert bill["candidate_id"] == candidate_id
    assert bill["match_text"] == "NETFLIX"

    assert afterwards == []
    assert (again.status_code, again.json()["error"]["code"]) == (
        409,
        "candidate_is_already_a_bill",
    )


@pytest.mark.anyio
async def test_BIL_S11_a_dismissal_is_listed_with_its_window_and_can_be_restored(
    database: TestDatabase,
) -> None:
    """`BIL-R12`: the six months, the record, and the member's restore — which is one row, not two.

    A dismissal is read with the instant it stops keeping the group away, because that is what a
    member decides about; a restore ends the window by hand and leaves the record where it is, so
    the list holds one row either way and says which of the two happened. A second restore is
    refused.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        candidate_id = await a_finding(database, browser, token=token, account_id=account_id)

        dismissed = await bills_api.dismiss_candidate(browser, candidate_id, token=token)
        listed = (await bills_api.read_dismissals(browser)).json()["dismissals"]
        gone = (await bills_api.read_candidates(browser)).json()["candidates"]
        restored = await bills_api.restore_dismissal(browser, str(listed[0]["id"]), token=token)
        after = (await bills_api.read_dismissals(browser)).json()["dismissals"]
        twice = await bills_api.restore_dismissal(browser, str(listed[0]["id"]), token=token)

    assert dismissed.status_code == 201, dismissed.text
    assert gone == []
    assert len(listed) == 1
    assert listed[0]["merchant"] == "NETFLIX"
    assert listed[0]["cadence"] == "MONTHLY"
    assert listed[0]["in_force"] is True
    assert listed[0]["keeps_it_away_until"] == "2027-06-01T12:00:00+00:00"
    assert listed[0]["restored_at"] is None

    assert restored.status_code == 200, restored.text
    assert restored.json()["dismissal"]["in_force"] is False
    assert len(after) == 1
    assert after[0]["restored_at"] == "2026-12-01T12:00:00+00:00"
    assert (twice.status_code, twice.json()["error"]["code"]) == (
        409,
        "dismissal_already_restored",
    )


@pytest.mark.anyio
async def test_BIL_S13_a_viewer_reads_the_findings_and_answers_none_of_them(
    database: TestDatabase,
) -> None:
    """`BIL-R15`: a Viewer reads the proposals, and answering one is refused."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (owner, owner_token):
        account_id = await an_account(owner, token=owner_token)
        candidate_id = await a_finding(database, owner, token=owner_token, account_id=account_id)
    await identity.add_member(database, login_name="jordan", created_at=NOW, role=Role.VIEWER)

    async with joined(app, login_name="jordan") as (viewer, viewer_token):
        read = await bills_api.read_candidates(viewer)
        confirmed = await bills_api.confirm_candidate(viewer, candidate_id, token=viewer_token)
        dismissed = await bills_api.dismiss_candidate(viewer, candidate_id, token=viewer_token)
        dismissals = await bills_api.read_dismissals(viewer)

    assert read.status_code == 200
    assert len(read.json()["candidates"]) == 1
    assert [refused.status_code for refused in (confirmed, dismissed)] == [403, 403]
    assert dismissals.json()["dismissals"] == []


@pytest.mark.anyio
async def test_BIL_R22_and_R34_the_payments_near_a_date_are_named_with_what_each_failed(
    database: TestDatabase,
) -> None:
    """`BIL-R22`, `BIL-R34`: every row near a date that did not pay it, and the condition it failed.

    This is the read the approved `link.html` draws and `BIL-R34`'s second way into a price change
    is found by: the row whose only failure is the tolerance is the "suggested match that the
    tolerance refused", and the others say why they are not it. The rows are near the date — inside
    the window `BIL-R18` gives it — and every one of them fails something, which is why none of them
    paid it when it was written (`BIL-R25`).

    A date a member has already answered has no link to make: `BIL-R29` has one state per row and a
    payment and a skip are two of them, so the read is refused exactly as the act that would write
    one is.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        elsewhere = await an_account(browser, token=token, name="Savings")
        made = await bills_api.add_bill(
            browser,
            token=token,
            description="GYM",
            expected_amount="-15.99",
            cadence="MONTHLY",
            next_due_date="2026-12-05",
            account_id=account_id,
            match_text="GYM",
        )
        assert made.status_code == 201, made.text
        dates = (await bills_api.read_occurrences(browser, str(made.json()["bill"]["id"]))).json()
        occurrence_id = str(dates["occurrences"][0]["id"])

        too_much = await a_transaction(
            browser,
            token=token,
            account_id=account_id,
            posted_date="2026-12-06",
            amount="-18.00",
            description="GYM",
        )
        another_text = await a_transaction(
            browser,
            token=token,
            account_id=account_id,
            posted_date="2026-12-06",
            amount="-15.99",
            description="SWIMMING",
        )
        another_account = await a_transaction(
            browser,
            token=token,
            account_id=elsewhere,
            posted_date="2026-12-06",
            amount="-15.99",
            description="GYM",
        )
        left_out = await a_transaction(
            browser,
            token=token,
            account_id=account_id,
            posted_date="2026-12-06",
            amount="-15.99",
            description="GYM",
            excluded_from_reports=True,
        )

        near = (await bills_api.read_link_candidates(browser, occurrence_id)).json()["candidates"]
        still_open = await bills_api.read_occurrences(browser, str(made.json()["bill"]["id"]))
        skipped = await bills_api.skip_occurrence(browser, occurrence_id, token=token)
        settled = await bills_api.read_link_candidates(browser, occurrence_id)

    by_row = {one["transaction_id"]: one for one in near}
    assert set(by_row) == {too_much, another_text, another_account, left_out}
    assert by_row[too_much]["failed"] == ["WITHIN_TOLERANCE"]
    assert by_row[another_text]["failed"] == ["MATCH_TEXT"]
    assert by_row[another_account]["failed"] == ["SAME_ACCOUNT"]
    assert by_row[left_out]["failed"] == ["COUNTED_IN_REPORTS"]
    # Every row here is inside the date's window, which is why the window is not among the reasons:
    # the read looks where a payment could fall (`BIL-R18`), so what it has to say about a row is
    # one of the other conditions — the four the approved `link.html` draws.
    assert {one["posted_date"] for one in near} == {"2026-12-06"}
    assert by_row[too_much]["amount_minor"] == -1800
    assert by_row[too_much]["description"] == "GYM"
    assert by_row[too_much]["left_out_of_reports"] is False
    assert by_row[left_out]["left_out_of_reports"] is True
    # None of the four rows paid the date, which is the point of the read: they are the payments a
    # member might tie to it, and the rule refused every one of them for a reason of its own.
    assert "PAID" not in [one["state"] for one in still_open.json()["occurrences"]]
    assert skipped.status_code == 200, skipped.text
    assert (settled.status_code, settled.json()["error"]["code"]) == (
        409,
        "bill_occurrence_is_skipped",
    )
