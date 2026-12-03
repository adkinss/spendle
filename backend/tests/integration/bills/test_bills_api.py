"""The bills over real HTTP — slice 5.7's half of `BIL-S12` to `S18`, `S31` and `S35`.

The acts are slices 5.2 to 5.6's; what is new here is that a screen can reach them. The tests drive
the real application (`tests/support/api`, which is the entrypoint's own `build`) over a database
the migrations made and with the clock handed in, so a state that depends on "today" is a fact about
a request rather than about the day the suite ran. Everything behind the routes is real: the store,
the rules, the matching the accounts area's own acts run (`BIL-R25`) and the trail.

Three of these tests could not be written before the routes existed. `BIL-S13`'s Viewer is refused
by the *route* it asks, which is what makes `BIL-R15` a fact about a request; `BIL-S35`'s two
members read the same list through two signed-in browsers, which is the only way to say that what is
scoped is the request and not the answer; and `BIL-R29`'s next-date state is the read the approved
`bills.html` draws, which the list did not answer until this slice.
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
    client: httpx.AsyncClient,
    *,
    token: str,
    name: str = "Everyday Checking",
    visibility: str | None = None,
) -> str:
    """One account, made the way a member makes one (`ACC-R05`)."""
    made = await accounts_api.create_account(client, token=token, name=name, visibility=visibility)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def a_hand_made_bill(
    client: httpx.AsyncClient,
    *,
    token: str,
    account_id: str | None = None,
    description: str = "GYM",
    expected_amount: str = "-15.99",
    cadence: str | None = "MONTHLY",
    next_due_date: str = "2027-01-05",
) -> dict[str, object]:
    """One bill, added by the act `BIL-R13` gives a member."""
    made = await bills_api.add_bill(
        client,
        token=token,
        description=description,
        expected_amount=expected_amount,
        cadence=cadence,
        next_due_date=next_due_date,
        **({} if account_id is None else {"account_id": account_id}),
    )
    assert made.status_code == 201, made.text
    return dict(made.json()["bill"])


@pytest.mark.anyio
async def test_BIL_S12_a_member_adds_a_one_off_and_it_has_exactly_one_due_date(
    database: TestDatabase,
) -> None:
    """`BIL-R13`, `BIL-R16`: no cadence, one date, and the amount the member typed."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        bill = await a_hand_made_bill(
            browser,
            token=token,
            account_id=account_id,
            description="ZOO PASS",
            expected_amount="-45.00",
            cadence=None,
            next_due_date="2027-01-05",
        )
        dates = (await bills_api.read_occurrences(browser, str(bill["id"]))).json()["occurrences"]

    assert bill["cadence"] is None
    assert bill["expected_amount_minor"] == -4500
    assert (bill["kind"], bill["state"]) == ("BILL", "CONFIRMED")
    assert [one["due_date"] for one in dates] == ["2027-01-05"]
    assert [one["state"] for one in dates] == ["UPCOMING"]
    assert len(await identity.audit_rows(database, kind="bill_added")) == 1


@pytest.mark.anyio
async def test_BIL_S14_a_change_moves_the_facts_and_recomputes_the_dates(
    database: TestDatabase,
) -> None:
    """`BIL-R19`, `BIL-R20`: what a request names moves, and the schedule follows it."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        bill = await a_hand_made_bill(browser, token=token, account_id=account_id)
        changed = await bills_api.change_bill(
            browser,
            str(bill["id"]),
            token=token,
            cadence="QUARTERLY",
            expected_amount="-20.00",
        )
        dates = (await bills_api.read_occurrences(browser, str(bill["id"]))).json()["occurrences"]

    assert changed.status_code == 200, changed.text
    assert changed.json()["bill"]["cadence"] == "QUARTERLY"
    assert changed.json()["bill"]["expected_amount_minor"] == -2000
    assert [one["due_date"] for one in dates] == [
        "2027-01-05",
        "2027-04-05",
        "2027-07-05",
        "2027-10-05",
    ]
    assert {one["expected_amount_minor"] for one in dates} == {-2000}
    records = await identity.audit_rows(database, kind="bill_changed")
    assert len(records) == 1
    assert records[0]["details"]["to"] == {"cadence": "QUARTERLY", "expected_amount_minor": -2000}


@pytest.mark.anyio
async def test_BIL_S13_a_viewer_reads_the_list_and_is_refused_every_act(
    database: TestDatabase,
) -> None:
    """`BIL-R15`: the read is a Viewer's, and each attempt to write is refused by role."""
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (owner, owner_token):
        account_id = await an_account(owner, token=owner_token)
        bill = await a_hand_made_bill(owner, token=owner_token, account_id=account_id)
    await identity.add_member(database, login_name="jordan", created_at=NOW, role=Role.VIEWER)

    async with joined(app, login_name="jordan") as (viewer, viewer_token):
        read = await bills_api.read_bills(viewer)
        dates = (await bills_api.read_occurrences(viewer, str(bill["id"]))).json()["occurrences"]
        added = await bills_api.add_bill(
            viewer,
            token=viewer_token,
            description="AUDIT",
            expected_amount="-1.00",
            cadence="ANNUAL",
            next_due_date="2027-02-01",
        )
        paused = await bills_api.pause_bill(viewer, str(bill["id"]), token=viewer_token)
        changed = await bills_api.change_bill(
            viewer, str(bill["id"]), token=viewer_token, description="AUDIT"
        )
        skipped = await bills_api.skip_occurrence(viewer, str(dates[0]["id"]), token=viewer_token)
        afterwards = await bills_api.read_bill(viewer, str(bill["id"]))

    assert read.status_code == 200
    assert [one["bill"]["description"] for one in read.json()["bills"]] == ["GYM"]
    assert [refused.status_code for refused in (added, paused, changed, skipped)] == [
        403,
        403,
        403,
        403,
    ]
    assert added.json()["error"]["code"] == "forbidden"
    assert afterwards.json()["bill"]["state"] == "CONFIRMED"


@pytest.mark.anyio
async def test_BIL_S18_a_pause_and_a_resume_move_the_state_and_no_date(
    database: TestDatabase,
) -> None:
    """`BIL-R21`: pausing keeps every date, and resuming brings the bill back counted.

    The three facts the requirement's two acts are about are read over HTTP: the state moves, the
    dates stay exactly as they were — a pause recomputes nothing — and the trail holds one record of
    each act with the member behind it (`BIL-R38`).
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        bill = await a_hand_made_bill(browser, token=token, account_id=account_id)
        before = (await bills_api.read_occurrences(browser, str(bill["id"]))).json()["occurrences"]
        paused = await bills_api.pause_bill(browser, str(bill["id"]), token=token)
        while_paused = (await bills_api.read_occurrences(browser, str(bill["id"]))).json()[
            "occurrences"
        ]
        resumed = await bills_api.resume_bill(browser, str(bill["id"]), token=token)

    derived = ("state", "text")
    without_the_state = [
        {key: value for key, value in one.items() if key not in derived} for one in while_paused
    ]
    assert paused.status_code == 200, paused.text
    assert paused.json()["bill"]["state"] == "PAUSED"
    assert resumed.json()["bill"]["state"] == "CONFIRMED"
    assert without_the_state == [
        {key: value for key, value in one.items() if key not in derived} for one in before
    ]
    assert {one["state"] for one in while_paused} == {"PAUSED"}
    assert paused.json()["bill"]["next_due_date"] == bill["next_due_date"]
    assert len(await identity.audit_rows(database, kind="bill_paused")) == 1
    assert len(await identity.audit_rows(database, kind="bill_resumed")) == 1


@pytest.mark.anyio
async def test_BIL_R29_and_R33_the_list_carries_each_bills_next_date_and_the_thirty_days(
    database: TestDatabase,
) -> None:
    """`BIL-R29`, `BIL-R31`, `BIL-R33`: the list's own read, and the next thirty days.

    The day is the fixed clock's — the first of December, read in the household's own zone — so the
    bill due on the fifth is due soon with the days named, the one due in March is upcoming, and the
    upcoming list holds the first and not the second. What the list answers per bill is the state of
    that bill's *next* date, which is the figure the approved `bills.html` draws and no read
    answered before this slice.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        account_id = await an_account(browser, token=token)
        await a_hand_made_bill(
            browser,
            token=token,
            account_id=account_id,
            description="NETFLIX",
            expected_amount="-15.99",
            next_due_date="2026-12-05",
        )
        await a_hand_made_bill(
            browser,
            token=token,
            account_id=account_id,
            description="CAR INSURANCE",
            expected_amount="-120.00",
            next_due_date="2027-03-05",
        )
        listed = (await bills_api.read_bills(browser)).json()["bills"]
        upcoming = (await bills_api.read_upcoming(browser)).json()["entries"]

    assert [one["bill"]["description"] for one in listed] == ["NETFLIX", "CAR INSURANCE"]
    assert listed[0]["next"]["state"] == "DUE_SOON"
    assert listed[0]["next"]["text"] == "Due in 4 days"
    assert listed[0]["next"]["due_date"] == "2026-12-05"
    assert listed[0]["next"]["expected_amount_minor"] == -1599
    assert listed[1]["next"]["state"] == "UPCOMING"

    assert len(upcoming) == 1
    assert upcoming[0]["bill"]["description"] == "NETFLIX"
    assert upcoming[0]["bill"]["account_id"] == account_id
    assert upcoming[0]["occurrence"]["due_date"] == "2026-12-05"
    assert upcoming[0]["occurrence"]["state"] == "DUE_SOON"
    assert upcoming[0]["occurrence"]["text"] == "Due in 4 days"


@pytest.mark.anyio
async def test_BIL_S35_a_private_bills_account_is_hidden_until_its_owner_grants_access(
    database: TestDatabase,
) -> None:
    """`BIL-R36`, `BIL-R37`: another member's private account hides the bill, and a grant shows it.

    The same member reads the same three routes twice, and the only thing that changes between the
    two readings is the grant — which is what makes this a fact about the request's scope rather
    than about an answer (`ACC-R09`, `ACC-R11`). A bill on a private account is *absent* from both
    lists rather than marked as withheld (`SPD-R12`), and one named by id is refused as an id that
    names nothing.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (owner, owner_token):
        private = await an_account(owner, token=owner_token, name="Sam's Own", visibility="PRIVATE")
        bill = await a_hand_made_bill(
            owner, token=owner_token, account_id=private, next_due_date="2026-12-05"
        )
        alex = await identity.add_member(
            database, login_name="alex", created_at=NOW, role=Role.MEMBER
        )

        async with joined(app, login_name="alex") as (member, _member_token):
            hidden = await bills_api.read_bills(member)
            hidden_upcoming = await bills_api.read_upcoming(member)
            refused = await bills_api.read_bill(member, str(bill["id"]))

        granted = await accounts_api.grant_access(owner, private, member_id=alex, token=owner_token)
        assert granted.status_code == 201, granted.text

        async with joined(app, login_name="alex") as (member, _member_token):
            shown = await bills_api.read_bills(member)
            shown_upcoming = await bills_api.read_upcoming(member)

    assert hidden.json()["bills"] == []
    assert hidden_upcoming.json()["entries"] == []
    assert refused.status_code == 404
    assert refused.json()["error"]["code"] == "bill_not_found"
    assert [one["bill"]["description"] for one in shown.json()["bills"]] == ["GYM"]
    assert len(shown_upcoming.json()["entries"]) == 1


@pytest.mark.anyio
async def test_BIL_R10_every_refusal_a_bill_can_meet_arrives_as_a_code_a_form_can_mark(
    database: TestDatabase,
) -> None:
    """`BIL-R10`, `BIL-R23`, `SPD-R27`: one shape for every refusal, and the field it is about.

    Five of the facts a bill holds are a member's to get wrong, and each is refused with the code
    the form branches on and the field it marks — which is a fact about a *response* and could not
    be written before the route existed. The amount is the one that names the domain's own field
    (`expected_amount_minor`): a bill's amount is stored in minor units, the request carries the
    amount as the member typed it, and the refusal belongs to the value rather than to the text.
    """
    app = app_on(database, clock=FixedClock(NOW))
    async with signed_in(app) as (browser, token):
        made = await bills_api.add_bill(
            browser,
            token=token,
            description="   ",
            expected_amount="-15.99",
            cadence="MONTHLY",
            next_due_date="2027-01-05",
        )
        nought = await bills_api.add_bill(
            browser,
            token=token,
            description="GYM",
            expected_amount="0.00",
            cadence="MONTHLY",
            next_due_date="2027-01-05",
        )
        not_money = await bills_api.add_bill(
            browser,
            token=token,
            description="GYM",
            expected_amount="a lot",
            cadence="MONTHLY",
            next_due_date="2027-01-05",
        )
        not_a_date = await bills_api.add_bill(
            browser,
            token=token,
            description="GYM",
            expected_amount="-15.99",
            cadence="MONTHLY",
            next_due_date="the fifth of January",
        )
        not_a_cadence = await bills_api.add_bill(
            browser,
            token=token,
            description="GYM",
            expected_amount="-15.99",
            cadence="SOMETIMES",
            next_due_date="2027-01-05",
        )
        a_tolerance_of_nothing = await bills_api.add_bill(
            browser,
            token=token,
            description="GYM",
            expected_amount="-15.99",
            cadence="MONTHLY",
            next_due_date="2027-01-05",
            amount_tolerance_percent=200,
        )
        held = await bills_api.read_bills(browser)

    assert (made.status_code, made.json()["error"]["code"]) == (
        422,
        "invalid_bill_description",
    )
    assert made.json()["error"]["field"] == "description"
    assert (nought.status_code, nought.json()["error"]["code"]) == (422, "invalid_bill_amount")
    assert nought.json()["error"]["field"] == "expected_amount_minor"
    assert (not_money.status_code, not_money.json()["error"]["code"]) == (422, "invalid_money")
    assert (not_a_date.status_code, not_a_date.json()["error"]["code"]) == (422, "invalid_date")
    assert (not_a_cadence.status_code, not_a_cadence.json()["error"]["code"]) == (
        422,
        "unknown_bill_cadence",
    )
    assert not_a_cadence.json()["error"]["field"] == "cadence"
    assert (
        a_tolerance_of_nothing.status_code,
        a_tolerance_of_nothing.json()["error"]["code"],
    ) == (422, "invalid_amount_tolerance")
    assert held.json()["bills"] == []
