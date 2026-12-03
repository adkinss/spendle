"""The state of a date over the real schema, and the skip a member makes: slice 5.5 of `PLAN.md`.

`BIL-S27` to `S32` are held here, with `BIL-R29` to `R33` named where a rule is what an assertion is
really about, and the readings this slice takes are named again in the test that would notice one
changing.

Two things are driven. **The acts on a bill's dates** are `tests/support/bills.acts_on`'s, because
their routes arrive with the screens in slice 5.7. **A payment** in `BIL-S28` goes through the real
HTTP layer, because that scenario turns on a payment arriving inside a window that has closed for
the state and not for the rule, and only the wiring runs matching (`BIL-R25`) — while `BIL-S32`
writes the one column a payment is through `tests/support/bills.mark_paid`, because that scenario is
about the text a state is read as and not about how a payment is found.

The day a state is read against is the member's own (`SPD-R06`, `IDN-R13`): the viewer carries the
zone, as it does in `accounts/application/listing.py`, and the fixed clock is midday UTC on
1 December 2026 — 07:00 in New York, so the day the household reads is the clock's.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.errors import (
    BillNotFound,
    OccurrenceAlreadyPaid,
    OccurrenceAlreadySkipped,
    OccurrenceNotFound,
)
from spendle.bills.domain.states import ShownOccurrence, State, counted_as_committed
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_api
from tests.support import api, identity
from tests.support import bills as bills_api
from tests.support import categories as categories_api
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
CHECKING = "Everyday Checking"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application as the entrypoint builds it, for the one test that arrives over HTTP."""
    return api.app_on(database, clock=clock)


async def the_founder(database: TestDatabase) -> Viewer:
    """The owner setup made, as a request carries them (`SPD-R10`, `IDN-R48`).

    The acts on a bill are driven directly, so the viewer a route would resolve has to be built
    here: the same household and the same member a session belongs to, which is what makes an act
    driven this way the act a request would have made (`test_matching.py` builds the same one).
    """
    household = await identity.the_household(database)
    member = await identity.member_row(database, "sam")
    return Viewer(
        household_id=str(household["id"]),
        member_id=str(member["id"]),
        role=Role.OWNER,
        time_zone="America/New_York",
    )


async def an_account(client: httpx.AsyncClient, token: str) -> str:
    """A manual account made through the route, by its id (`ACC-R05`)."""
    made = await accounts_api.create_account(client, token=token, name=CHECKING)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


def the_transaction_of(answer: httpx.Response) -> str:
    """The id of the transaction a route's own answer carries (`ACC-R19`)."""
    assert answer.status_code == 201, answer.text
    return str(answer.json()["transaction"]["id"])


async def an_account_of(database: TestDatabase, household: categories_api.Household) -> str:
    """One shared account of the household, written through the accounts area's own support."""
    return await accounts_api.add_account(
        database,
        household_id=household.id,
        owner_member_id=household.owner.member_id,
        name=CHECKING,
    )


async def a_bill_of(
    database: TestDatabase,
    *,
    viewer: Viewer,
    description: str = "GYM",
    expected_amount_minor: int = -4999,
    cadence: Cadence | None = Cadence.MONTHLY,
    next_due_date: date = date(2026, 12, 4),
    account_id: str | None = None,
    match_text: str | None = None,
) -> str:
    """One bill added by hand, and the id it was given (`BIL-R13`)."""
    async with bills_api.acts_on(database) as acts:
        made = await acts.add(
            viewer=viewer,
            description=description,
            expected_amount_minor=expected_amount_minor,
            cadence=cadence,
            next_due_date=next_due_date,
            account_id=account_id,
            match_text=match_text,
        )
    return made.id


async def the_states_of(
    database: TestDatabase, *, viewer: Viewer, bill_id: str
) -> list[ShownOccurrence]:
    """One bill's dates, each with the state it is in today (`BIL-R29`)."""
    async with bills_api.acts_on(database) as acts:
        return await acts.read_states(viewer=viewer, bill_id=bill_id)


async def a_real_transaction(
    database: TestDatabase, household: categories_api.Household, *, on: date
) -> str:
    """One transaction row, written through the accounts area's own support (`ACC-R19`).

    A paying column is a key to a transaction (`BIL-R22`), so a test that needs a paid date to start
    from writes the row and then the column (`tests/support/bills.mark_paid`). Neither is how a
    payment is *found*: that is the wiring's (`BIL-R25`), and it is driven over the real route in
    `BIL-S28`.
    """
    account_id = await an_account_of(database, household)
    return await accounts_api.add_transaction(
        database, account_id=account_id, amount_minor=-4999, description="GYM", posted_date=on
    )


@pytest.mark.anyio
async def test_BIL_S27_a_date_in_three_days_is_due_soon_and_one_in_twenty_is_upcoming(
    database: TestDatabase,
) -> None:
    """`BIL-S27`, `BIL-R29`: seven days ahead is the boundary, and three and twenty sit either side.

    Two bills of one household, and the first date of each is what the scenario names. The later
    dates of the due-soon bill are asserted too: the state is each date's own, so one bill holds
    both answers at once.
    """
    household = await categories_api.a_household_of_three(database)
    soon = await a_bill_of(database, viewer=household.member, next_due_date=date(2026, 12, 4))
    later = await a_bill_of(
        database,
        viewer=household.member,
        description="ZOO",
        expected_amount_minor=-2500,
        next_due_date=date(2026, 12, 21),
    )

    sooner = await the_states_of(database, viewer=household.member, bill_id=soon)
    further = await the_states_of(database, viewer=household.member, bill_id=later)

    assert (sooner[0].due_date, sooner[0].state) == (date(2026, 12, 4), State.DUE_SOON)
    assert sooner[0].text == "Due in 3 days"
    assert {one.state for one in sooner[1:]} == {State.UPCOMING}
    assert (further[0].due_date, further[0].state) == (date(2026, 12, 21), State.UPCOMING)
    assert further[0].text == "Upcoming"


@pytest.mark.anyio
async def test_BIL_S28_a_closed_window_is_overdue_and_a_payment_inside_it_makes_it_paid(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`BIL-S28`, `BIL-R29`: ten days past is overdue; that date paid inside its window is paid.

    The bill fell due on 21 November, so its window closed on the 28th and the state read before
    anything arrives is `OVERDUE`. The payment is one a member made by hand through the real route,
    dated the 23rd — inside the window `BIL-R18` gives a monthly bill, and inside no other date's —
    and the state follows the payment rather than the day. Which date a payment pays is slice 5.4's
    (`BIL-S19`); what is held here is that a paid date is never the overdue one.
    """
    async with api.signed_in(app) as (sam, sam_token):
        viewer = await the_founder(database)
        account_id = await an_account(sam, sam_token)
        bill_id = await a_bill_of(
            database,
            viewer=viewer,
            account_id=account_id,
            next_due_date=date(2026, 11, 21),
            match_text="GYM",
        )

        before = await the_states_of(database, viewer=viewer, bill_id=bill_id)
        assert (before[0].due_date, before[0].state) == (date(2026, 11, 21), State.OVERDUE)
        assert before[0].text == "Overdue"

        arriving = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            posted_date="2026-11-23",
            amount="-49.99",
            description="GYM",
        )
        assert the_transaction_of(arriving)

    after = await the_states_of(database, viewer=viewer, bill_id=bill_id)
    assert (after[0].due_date, after[0].state) == (date(2026, 11, 21), State.PAID)
    assert after[0].text == "Paid"
    assert {one.state for one in after} == {State.PAID, State.UPCOMING}


@pytest.mark.anyio
async def test_BIL_S29_a_skipped_date_is_skipped_and_its_amount_is_not_counted(
    database: TestDatabase,
) -> None:
    """`BIL-S29`, `BIL-R30`: the skip is a fact on the row, and the forecast leaves the amount out.

    The member skips the date the bill falls due on, through the act itself, and the bill is read
    afterwards: the date answers `SKIPPED`, the row keeps who skipped it and when, and the amount
    is not counted as committed. The figure itself is phase 6's (`FCT-R08`), and
    `counted_as_committed` is what it reads. The rest of the schedule is the same twelve rows it
    was, id for id: a skip settles one date rather than recomputing anything (`BIL-R20`).
    """
    household = await categories_api.a_household_of_three(database)
    bill_id = await a_bill_of(database, viewer=household.member, next_due_date=date(2026, 12, 4))
    held = await bills_api.occurrence_rows(database, bill_id=bill_id)

    async with bills_api.acts_on(database) as acts:
        skipped = await acts.skip(viewer=household.member, occurrence_id=str(held[0]["id"]))
        read = await acts.read_bills(viewer=household.member)
        states = await acts.read_states(viewer=household.member, bill_id=bill_id)

    assert skipped.skipped_at is not None
    assert skipped.skipped_by_member_id == household.member.member_id
    assert states[0].state is State.SKIPPED
    assert states[0].text == "Skipped"
    assert {one.state for one in states[1:]} == {State.UPCOMING}
    bill = next(one for one in read if one.id == bill_id)
    assert counted_as_committed(states[0].occurrence, bill=bill) is False
    assert counted_as_committed(states[1].occurrence, bill=bill) is True
    assert [row["id"] for row in await bills_api.occurrence_rows(database, bill_id=bill_id)] == [
        row["id"] for row in held
    ], "the skip settles one date and rewrites nothing"


@pytest.mark.anyio
async def test_BIL_S30_a_paused_bills_past_date_is_shown_as_paused_and_not_overdue(
    database: TestDatabase,
) -> None:
    """`BIL-S30`, `BIL-R32`: a date ten days behind a paused bill is `PAUSED`, not `OVERDUE`.

    The bill is paused and resumed around the same read, so the two answers are read from the same
    rows: what moves the state is the bill's own state and nothing about the date, and the schedule
    is id for id what it was (`BIL-R21`).
    """
    household = await categories_api.a_household_of_three(database)
    bill_id = await a_bill_of(database, viewer=household.member, next_due_date=date(2026, 11, 21))

    async with bills_api.acts_on(database) as acts:
        overdue = await acts.read_states(viewer=household.member, bill_id=bill_id)
        await acts.pause(viewer=household.owner, bill_id=bill_id)
        stopped = await acts.read_states(viewer=household.member, bill_id=bill_id)
        await acts.resume(viewer=household.owner, bill_id=bill_id)
        counting_again = await acts.read_states(viewer=household.member, bill_id=bill_id)

    assert (overdue[0].due_date, overdue[0].state) == (date(2026, 11, 21), State.OVERDUE)
    assert (stopped[0].due_date, stopped[0].state) == (date(2026, 11, 21), State.PAUSED)
    assert stopped[0].text == "Paused"
    assert [one.occurrence.id for one in stopped] == [one.occurrence.id for one in overdue]
    assert [one.state for one in counting_again] == [one.state for one in overdue]


@pytest.mark.anyio
async def test_BIL_S31_the_upcoming_list_holds_the_next_thirty_days_and_leaves_the_rest_out(
    database: TestDatabase,
) -> None:
    """`BIL-S31`, `BIL-R33`: thirty days in date order, each entry naming the five facts.

    Three bills on one account, written out of order: due in five days, in twenty, and in
    forty-five — which is outside the thirty the list covers. Every entry names the bill, the
    amount the date expects, the date, the state and the account, and the state's own text comes
    with them.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account_of(database, household)
    soon = await a_bill_of(
        database, viewer=household.member, account_id=account_id, next_due_date=date(2026, 12, 6)
    )
    later = await a_bill_of(
        database,
        viewer=household.member,
        account_id=account_id,
        description="ZOO",
        expected_amount_minor=-2500,
        next_due_date=date(2026, 12, 21),
    )
    beyond = await a_bill_of(
        database,
        viewer=household.member,
        account_id=account_id,
        description="CLOUD",
        expected_amount_minor=-999,
        next_due_date=date(2027, 1, 15),
    )

    async with bills_api.acts_on(database) as acts:
        listed = await acts.read_upcoming(viewer=household.member)

    assert [entry.bill.id for entry in listed] == [soon, later]
    assert [entry.due_date for entry in listed] == [date(2026, 12, 6), date(2026, 12, 21)]
    assert [entry.state for entry in listed] == [State.DUE_SOON, State.UPCOMING]
    assert [entry.text for entry in listed] == ["Due in 5 days", "Upcoming"]
    assert [entry.amount_minor for entry in listed] == [-4999, -2500]
    assert {entry.account_id for entry in listed} == {account_id}
    assert all(entry.due_date <= date(2026, 12, 31) for entry in listed)
    assert beyond not in {entry.bill.id for entry in listed}


@pytest.mark.anyio
async def test_BIL_S32_every_state_is_readable_as_text_and_the_due_soon_one_names_the_days(
    database: TestDatabase,
) -> None:
    """`BIL-S32`, `BIL-R31`, `SPD-R34`: five states, five texts, one of them a number of days.

    Three bills arrange the five: a date in three days is due soon and the later dates of that bill
    are upcoming, a date ten days behind another bill is overdue, one of that bill's later dates a
    member skipped is skipped, and a paid date is arranged as a transaction row with the column that
    names it — how a payment is *found* is slice 5.4's, and this scenario is about what a state is
    read as. No two of the five texts are alike, which is what "not by color alone" asks for, and
    the due-soon one names the days remaining.
    """
    household = await categories_api.a_household_of_three(database)
    soon = await a_bill_of(database, viewer=household.member, next_due_date=date(2026, 12, 4))
    behind = await a_bill_of(
        database,
        viewer=household.member,
        description="ZOO",
        expected_amount_minor=-2500,
        next_due_date=date(2026, 11, 21),
    )
    paid = await a_bill_of(
        database,
        viewer=household.member,
        description="CLOUD",
        expected_amount_minor=-999,
        next_due_date=date(2026, 12, 6),
    )
    to_skip = str((await bills_api.occurrence_rows(database, bill_id=behind))[1]["id"])
    to_pay = str((await bills_api.occurrence_rows(database, bill_id=paid))[0]["id"])
    paying = await a_real_transaction(database, household, on=date(2026, 12, 6))
    await bills_api.mark_paid(database, occurrence_id=to_pay, transaction_id=paying)

    async with bills_api.acts_on(database) as acts:
        await acts.skip(viewer=household.member, occurrence_id=to_skip)
        shown = [
            one
            for bill_id in (soon, behind, paid)
            for one in await acts.read_states(viewer=household.member, bill_id=bill_id)
        ]

    five = (State.DUE_SOON, State.UPCOMING, State.PAID, State.OVERDUE, State.SKIPPED)
    said = {one.state: one.text for one in shown}
    assert set(said) >= set(five)
    assert len({said[state] for state in five}) == len(five), said
    assert said[State.DUE_SOON] == "Due in 3 days"
    assert said[State.PAID] == "Paid"
    assert said[State.OVERDUE] == "Overdue"
    assert said[State.SKIPPED] == "Skipped"
    assert said[State.UPCOMING] == "Upcoming"


@pytest.mark.anyio
async def test_BIL_R30_a_skip_is_written_on_the_date_and_recorded_in_the_trail(
    database: TestDatabase,
) -> None:
    """`BIL-R30`, `IDN-R51`: the row keeps the member and the instant, and the act is recorded.

    The skip lives on the date itself — that is the fact the derivation reads — and it is recorded
    in the trail like every other act of this area, under its own name, with the date and the bill
    in its details. `BIL-R38`'s list names the acts on a *bill*, and this one is an act on a date;
    the trail is where this area keeps its acts (`IDN-R51`), so it is kept there.
    """
    household = await categories_api.a_household_of_three(database)
    bill_id = await a_bill_of(database, viewer=household.member, next_due_date=date(2026, 12, 4))
    occurrence_id = str((await bills_api.occurrence_rows(database, bill_id=bill_id))[0]["id"])

    async with bills_api.acts_on(database) as acts:
        await acts.skip(viewer=household.member, occurrence_id=occurrence_id)

    row = (await bills_api.occurrence_rows(database, bill_id=bill_id))[0]
    assert row["skipped_at"] is not None
    assert str(row["skipped_by_member_id"]) == household.member.member_id
    recorded = await identity.audit_rows(database, kind="bill_occurrence_skipped")
    assert len(recorded) == 1
    assert str(recorded[0]["acting_member_id"]) == household.member.member_id
    assert recorded[0]["details"] == {
        "occurrence_id": occurrence_id,
        "bill_id": bill_id,
        "due_date": "2026-12-04",
    }


@pytest.mark.anyio
async def test_BIL_R30_a_paid_date_and_an_already_skipped_one_may_not_be_skipped(
    database: TestDatabase,
) -> None:
    """`BIL-R30`: the two acts a skip cannot mean, each refused with its own sentence (`SPD-R27`).

    A paid date is a fact a member gave through a payment, and `BIL-R26`'s unlink is the way back
    from it; a date already skipped says nothing new. Neither is a failure of the schema — which is
    what an act's own refusal is for — and neither moves a row or adds a record to the trail.
    """
    household = await categories_api.a_household_of_three(database)
    bill_id = await a_bill_of(database, viewer=household.member, next_due_date=date(2026, 12, 4))
    held = await bills_api.occurrence_rows(database, bill_id=bill_id)
    paid_id, open_id = str(held[0]["id"]), str(held[1]["id"])
    paying = await a_real_transaction(database, household, on=date(2026, 12, 4))
    await bills_api.mark_paid(database, occurrence_id=paid_id, transaction_id=paying)

    async with bills_api.acts_on(database) as acts:
        with pytest.raises(OccurrenceAlreadyPaid):
            await acts.skip(viewer=household.member, occurrence_id=paid_id)
        await acts.skip(viewer=household.member, occurrence_id=open_id)
        with pytest.raises(OccurrenceAlreadySkipped):
            await acts.skip(viewer=household.member, occurrence_id=open_id)
        with pytest.raises(OccurrenceNotFound):
            await acts.skip(viewer=household.member, occurrence_id=bills_api.new_id())

    held_now = await bills_api.occurrence_rows(database, bill_id=bill_id)
    assert [str(row["id"]) for row in held_now if row["skipped_at"] is not None] == [open_id]
    assert len(await identity.audit_rows(database, kind="bill_occurrence_skipped")) == 1


@pytest.mark.anyio
async def test_BIL_R37_a_viewer_reads_the_states_and_may_not_skip_a_date(
    database: TestDatabase,
) -> None:
    """`BIL-R37`, `BIL-R15`: a Viewer reads what a state is and changes nothing.

    The read answers the Viewer as it answers a Member, and the skip is refused by role before
    anything is read (`IDN-R50`) — the row afterwards is the row it was, so the refusal is a
    refusal rather than a rollback.
    """
    household = await categories_api.a_household_of_three(database)
    bill_id = await a_bill_of(database, viewer=household.member, next_due_date=date(2026, 12, 4))
    held = await bills_api.occurrence_rows(database, bill_id=bill_id)

    async with bills_api.acts_on(database) as acts:
        read = await acts.read_states(viewer=household.viewer, bill_id=bill_id)
        with pytest.raises(Forbidden):
            await acts.skip(viewer=household.viewer, occurrence_id=str(held[0]["id"]))

    assert len(read) == 12
    assert (await bills_api.occurrence_rows(database, bill_id=bill_id))[0]["skipped_at"] is None


@pytest.mark.anyio
async def test_BIL_R29_the_states_of_a_bill_that_is_not_there_are_refused(
    database: TestDatabase,
) -> None:
    """`BIL-R29`, `IDN-R49`: an id that names nothing is refused like another household's bill."""
    household = await categories_api.a_household_of_three(database)

    async with bills_api.acts_on(database) as acts:
        with pytest.raises(BillNotFound):
            await acts.read_states(viewer=household.member, bill_id=bills_api.new_id())
