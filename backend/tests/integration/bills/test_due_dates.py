"""The dates a bill falls due on, and what a member does to them: slice 5.3 of `PLAN.md`.

`BIL-S15` to `S18` are held here, over the real schema: the clamp of a month that cannot hold the
day, the window a payment may fall in, a moved next due date that keeps what is already paid, and
a bill that is paused and resumed. `BIL-R16`, `R19`, `R20` and `R21` are here with them, each
named, and the readings this slice takes where the spec is silent are written where they are
decided — in `spendle.bills.domain.occurrences` — and named again in the test that would notice
one changing.

The acts are driven rather than a route (`005`'s routes arrive with the screens in slice 5.7), and
the rows a test starts from are written through the areas' own metadata. Two of these scenarios
end in a payment — `BIL-S16`'s and `BIL-S17`'s — and a payment is `BIL-R22`'s act: `BIL-S17`'s
docstring says which half it holds and writes the one column that half needs, and `BIL-S16`'s
`THEN` is held in `test_matching.py` now that slice 5.4 is here.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import pytest

from spendle.bills.domain.bills import BillChanges, BillState
from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.errors import BillAlreadyPaused, BillNotFound, BillNotPaused
from spendle.bills.domain.occurrences import is_in_the_past, the_window_of
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_api
from tests.support import bills as bills_api
from tests.support import categories as categories_api
from tests.support import identity
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


async def a_bill_of(
    database: TestDatabase,
    household: categories_api.Household,
    *,
    viewer: Viewer | None = None,
    description: str = "GYM",
    expected_amount_minor: int = -4999,
    cadence: Cadence | None = Cadence.MONTHLY,
    next_due_date: date = date(2027, 1, 31),
    account_id: str | None = None,
) -> str:
    """One bill added by hand, and the id it was given."""
    async with bills_api.acts_on(database) as acts:
        made = await acts.add(
            viewer=viewer or household.member,
            description=description,
            expected_amount_minor=expected_amount_minor,
            cadence=cadence,
            next_due_date=next_due_date,
            account_id=account_id,
        )
    return made.id


@pytest.mark.anyio
async def test_BIL_S15_a_monthly_bill_dated_the_31st_clamps_to_each_february_and_april(
    database: TestDatabase,
) -> None:
    """`BIL-S15`, `BIL-R17`: February is the 28th, a leap year's is the 29th, and April is the 30th.

    Two bills, because one schedule cannot hold both Februaries: the first is dated the 31st of
    January in an ordinary year, the second in a leap year. Each holds the twelve dates of
    `BIL-R16`, and the day is the 31st again in March — the clamp is that month's, not a step the
    schedule takes for ever after.
    """
    household = await categories_api.a_household_of_three(database)
    ordinary = await a_bill_of(database, household, next_due_date=date(2027, 1, 31))
    leap = await a_bill_of(database, household, next_due_date=date(2028, 1, 31))

    async with bills_api.acts_on(database) as acts:
        read_ordinary = await acts.read_occurrences(viewer=household.member, bill_id=ordinary)
        read_leap = await acts.read_occurrences(viewer=household.member, bill_id=leap)

    assert [one.due_date for one in read_ordinary] == await bills_api.due_dates(
        database, bill_id=ordinary
    ), "the read answers with the rows the table holds"
    assert [one.due_date for one in read_ordinary][:4] == [
        date(2027, 1, 31),
        date(2027, 2, 28),
        date(2027, 3, 31),
        date(2027, 4, 30),
    ]
    assert [one.due_date for one in read_leap][:4] == [
        date(2028, 1, 31),
        date(2028, 2, 29),
        date(2028, 3, 31),
        date(2028, 4, 30),
    ]
    assert (len(read_ordinary), len(read_leap)) == (12, 12)
    assert {one.expected_amount_minor for one in read_ordinary} == {-4999}


@pytest.mark.anyio
async def test_BIL_S16_a_payment_six_days_early_pays_the_monthly_bill_and_not_the_weekly_one(
    database: TestDatabase,
) -> None:
    """`BIL-S16`, `BIL-R18`: seven days either side for a monthly bill, two for a weekly one.

    The scenario's `THEN` is about a payment, and the payment half is `test_matching.py`'s now
    that slice 5.4 holds it; what is held here is the window the two occurrences give, read from
    the rows this slice writes and the cadence of the bill they belong to. The same day is inside
    one window and outside the other, so the two cadences do not differ only in a number this test
    chose.
    """
    household = await categories_api.a_household_of_three(database)
    monthly = await a_bill_of(
        database, household, description="RENT", next_due_date=date(2027, 1, 10)
    )
    weekly = await a_bill_of(
        database,
        household,
        description="MARKET",
        cadence=Cadence.WEEKLY,
        next_due_date=date(2027, 1, 10),
    )
    six_days_early = date(2027, 1, 4)

    async with bills_api.acts_on(database) as acts:
        held_monthly = await acts.read_occurrences(viewer=household.member, bill_id=monthly)
        held_weekly = await acts.read_occurrences(viewer=household.member, bill_id=weekly)

    first_monthly = held_monthly[0]
    first_weekly = held_weekly[0]
    assert the_window_of(first_monthly, cadence=Cadence.MONTHLY).holds(six_days_early)
    assert not the_window_of(first_weekly, cadence=Cadence.WEEKLY).holds(six_days_early)
    assert (first_monthly.due_date, first_weekly.due_date) == (date(2027, 1, 10), date(2027, 1, 10))
    assert first_weekly.expected_amount_minor == -4999


async def an_account_of(database: TestDatabase, household: categories_api.Household) -> str:
    """One shared account of the household, made by the accounts area's own support."""
    return await accounts_api.add_account(
        database,
        household_id=household.id,
        owner_member_id=household.owner.member_id,
        name="Everyday Checking",
    )


@pytest.mark.anyio
async def test_BIL_S17_moving_the_next_due_date_keeps_the_paid_occurrence_and_recomputes_the_rest(
    database: TestDatabase,
) -> None:
    """`BIL-S17`, `BIL-R20`: one paid occurrence and three open ones, and a moved next due date.

    The paying link is written through this area's own metadata, because matching is `BIL-R22`'s
    act and arrives in slice 5.4; everything else — the bill, the schedule, the change and the
    rows it rewrites — is real. The paid occurrence is the row it was, id and all, and the three
    open ones are gone: the twelve dates of the moved bill are what is left beside it.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account_of(database, household)
    bill_id = await a_bill_of(
        database, household, account_id=account_id, next_due_date=date(2027, 1, 5)
    )
    settled = date(2027, 1, 5)
    open_ones = [date(2027, 2, 5), date(2027, 3, 5), date(2027, 4, 5)]
    await bills_api.keep_only_the_occurrences(
        database, bill_id=bill_id, due_dates=[settled, *open_ones]
    )
    transaction_id = await accounts_api.add_transaction(
        database,
        account_id=account_id,
        amount_minor=-4999,
        description="GYM",
        posted_date=settled,
    )
    paid_row = next(
        row
        for row in await bills_api.occurrence_rows(database, bill_id=bill_id)
        if row["due_date"] == settled
    )
    await bills_api.mark_paid(
        database, occurrence_id=str(paid_row["id"]), transaction_id=transaction_id
    )

    async with bills_api.acts_on(database) as acts:
        moved = await acts.change(
            viewer=household.member,
            bill_id=bill_id,
            changes=BillChanges(sent=frozenset({"next_due_date"}), next_due_date=date(2027, 2, 10)),
        )

    assert moved.next_due_date == date(2027, 2, 10)
    held = await bills_api.occurrence_rows(database, bill_id=bill_id)
    unchanged = next(row for row in held if row["due_date"] == settled)
    assert str(unchanged["id"]) == str(paid_row["id"]), "the paid occurrence is the row it was"
    assert (
        unchanged["expected_amount_minor"],
        str(unchanged["paid_transaction_id"]),
    ) == (-4999, transaction_id)
    assert not {row["due_date"] for row in held} & set(open_ones), "the open ones are recomputed"
    fresh = [row["due_date"] for row in held][1:]
    assert (len(held), len(fresh)) == (13, 12), "the paid one, and the twelve of the moved bill"
    assert (fresh[0], fresh[-1]) == (date(2027, 2, 10), date(2028, 1, 10))
    assert [one.day for one in fresh] == [10] * 12, "the day is the date the member gave"


@pytest.mark.anyio
async def test_BIL_S18_pausing_keeps_the_history_and_resuming_counts_it_again(
    database: TestDatabase,
) -> None:
    """`BIL-S18`, `BIL-R21`: the occurrences stay readable, and the bill stops being committed.

    Pausing writes the bill's state and nothing else: the rows the bill holds are the rows it
    held, id for id, and `FCT-R08`'s committed figure reads `counts_as_committed`, which a paused
    bill answers false to (`BIL-R32` reads the same state). Resuming answers true again and moves
    no date. Each act is one record in the trail with the member who made it (`BIL-R38`).
    """
    household = await categories_api.a_household_of_three(database)
    bill_id = await a_bill_of(database, household)
    async with bills_api.acts_on(database) as acts:
        before = await acts.read_occurrences(viewer=household.member, bill_id=bill_id)
    assert len(before) == 12

    async with bills_api.acts_on(database) as acts:
        stopped = await acts.pause(viewer=household.member, bill_id=bill_id)
        after_pause = await acts.read_occurrences(viewer=household.owner, bill_id=bill_id)
        back = await acts.resume(viewer=household.member, bill_id=bill_id)
        after_resume = await acts.read_occurrences(viewer=household.owner, bill_id=bill_id)

    assert stopped.state is BillState.PAUSED
    assert not stopped.counts_as_committed
    assert back.state is BillState.CONFIRMED
    assert back.counts_as_committed
    assert stopped.next_due_date == back.next_due_date == date(2027, 1, 31), "no date moved"
    assert after_pause == before, "its history is still readable while it is paused"
    assert after_resume == before, "resuming moves no date"
    held = await bills_api.bill_row(database, bill_id)
    assert held is not None
    assert held["state"] == "CONFIRMED"
    assert await bills_api.count_of(database, "bill_occurrences") == 12

    trail = {
        str(row["kind"]): str(row["acting_member_id"])
        for row in await identity.audit_rows(database)
        if str(row["kind"]).startswith("bill_")
    }
    assert trail == {
        "bill_added": household.member.member_id,
        "bill_paused": household.member.member_id,
        "bill_resumed": household.member.member_id,
    }


@pytest.mark.anyio
async def test_BIL_R16_a_bill_holds_twelve_months_of_dates_and_the_past_ones_are_marked(
    database: TestDatabase,
) -> None:
    """`BIL-R16`: twelve months of dates, and the ones already past are told from the rest.

    The bill starts in the past, which is what a member entering one late does: the dates behind
    the day it is read are still there and are marked as past, because `FCT-R11` counts an overdue
    occurrence until it is paid and `BIL-R29` derives `OVERDUE` from that date — nothing trims
    them.
    """
    household = await categories_api.a_household_of_three(database)
    bill_id = await a_bill_of(database, household, next_due_date=date(2026, 10, 5))

    async with bills_api.acts_on(database) as acts:
        held = await acts.read_occurrences(viewer=household.member, bill_id=bill_id)

    assert [one.due_date for one in held][:3] == [
        date(2026, 10, 5),
        date(2026, 11, 5),
        date(2026, 12, 5),
    ]
    assert len(held) == 12
    assert [is_in_the_past(one, on=NOW.date()) for one in held][:3] == [True, True, False]
    assert await bills_api.count_of(database, "bill_occurrences") == 12


@pytest.mark.anyio
async def test_BIL_R17_a_bill_confirmed_from_a_31st_group_keeps_the_31st(
    database: TestDatabase,
) -> None:
    """`BIL-R17` with `BIL-R16`: the day a confirmed bill keeps is its group's, not a date's clamp.

    The group's own rows are the 31st, the 28th and the 31st (`BIL-R02` allows three days of
    drift), so the day the family keeps is the 31st — and the next date after the group's last row
    is the 30th of April, a month that cannot hold it. A schedule read from that date alone would
    keep the 30th for every later month; the group's day is what makes May the 31st again.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account_of(database, household)
    await bills_api.a_group_of(
        database,
        account_id=account_id,
        description="GYM",
        amount_minor=-4999,
        dates=[date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)],
    )

    async with bills_api.acts_on(database) as acts:
        found = await acts.run_detection(household_id=household.id)
        assert len(found) == 1, "the three rows are one monthly candidate"
        assert found[0].day == 31
        bill = await acts.confirm(viewer=household.member, candidate_id=found[0].id)
        held = await acts.read_occurrences(viewer=household.member, bill_id=bill.id)

    assert bill.next_due_date == date(2026, 4, 30), "the next date the cadence expects"
    assert [one.due_date for one in held][:3] == [
        date(2026, 4, 30),
        date(2026, 5, 31),
        date(2026, 6, 30),
    ]
    assert [one.due_date for one in held][:3] != [
        date(2026, 4, 30),
        date(2026, 5, 30),
        date(2026, 6, 30),
    ], "the day is the group's 31st, not the clamped date's 30th"


@pytest.mark.anyio
async def test_BIL_R19_a_change_recomputes_the_occurrences_from_it(database: TestDatabase) -> None:
    """`BIL-R19`: "its occurrences SHALL be recomputed from that change".

    A cadence change moves the dates and an amount change moves what they expect; a change that
    touches neither — a description — leaves the same dates behind, which is what "recomputed"
    means for a fact the occurrences do not depend on.
    """
    household = await categories_api.a_household_of_three(database)
    bill_id = await a_bill_of(database, household, next_due_date=date(2027, 1, 5))

    async with bills_api.acts_on(database) as acts:
        quarterly = await acts.change(
            viewer=household.member,
            bill_id=bill_id,
            changes=BillChanges(
                sent=frozenset({"cadence", "expected_amount_minor"}),
                cadence=Cadence.QUARTERLY,
                expected_amount_minor=-5500,
            ),
        )
        renamed = await acts.change(
            viewer=household.member,
            bill_id=bill_id,
            changes=BillChanges(sent=frozenset({"description"}), description="The gym"),
        )

    assert (quarterly.cadence, quarterly.expected_amount_minor) == (Cadence.QUARTERLY, -5500)
    held = await bills_api.occurrence_rows(database, bill_id=bill_id)
    assert [row["due_date"] for row in held] == [
        date(2027, 1, 5),
        date(2027, 4, 5),
        date(2027, 7, 5),
        date(2027, 10, 5),
    ]
    assert {row["expected_amount_minor"] for row in held} == {-5500}
    assert renamed.description == "The gym"
    assert [row["due_date"] for row in held] == await bills_api.due_dates(
        database, bill_id=bill_id
    ), "a change of description moves no date"


@pytest.mark.anyio
async def test_BIL_R20_a_skipped_occurrence_is_left_where_it_is(database: TestDatabase) -> None:
    """`BIL-R20` read with `BIL-R30`: a skip is a member's own fact, like a payment.

    The requirement names the paid half — "SHALL keep the occurrences that are already paid" — and
    a skipped occurrence is the other settled state of `BIL-R29`: a member has dealt with that
    date, so a recomputation leaves it alone rather than quietly undoing what they said. That is
    this slice's reading, and it is written where it is decided
    (`spendle.bills.domain.occurrences`).
    """
    household = await categories_api.a_household_of_three(database)
    bill_id = await a_bill_of(database, household, next_due_date=date(2027, 1, 5))
    skipped = date(2027, 2, 5)
    skipped_row = next(
        row
        for row in await bills_api.occurrence_rows(database, bill_id=bill_id)
        if row["due_date"] == skipped
    )
    await bills_api.mark_skipped(
        database,
        occurrence_id=str(skipped_row["id"]),
        member_id=household.member.member_id,
        at=NOW,
    )

    async with bills_api.acts_on(database) as acts:
        await acts.change(
            viewer=household.member,
            bill_id=bill_id,
            changes=BillChanges(sent=frozenset({"next_due_date"}), next_due_date=date(2027, 3, 5)),
        )

    held = await bills_api.occurrence_rows(database, bill_id=bill_id)
    still = next(row for row in held if row["due_date"] == skipped)
    assert str(still["id"]) == str(skipped_row["id"]), "the member's skip is the row it was"
    assert str(still["skipped_by_member_id"]) == household.member.member_id
    assert [row["due_date"] for row in held][1:] == [
        *[date(2027, month, 5) for month in range(3, 13)],
        date(2028, 1, 5),
        date(2028, 2, 5),
    ]


@pytest.mark.anyio
async def test_BIL_R21_pausing_a_paused_bill_and_resuming_a_confirmed_one_are_refused(
    database: TestDatabase,
) -> None:
    """`BIL-R21`: each of the two acts is named once, so a second attempt is a refusal with a code.

    The refusals are this slice's own, in the shape phase 4 settled for an application undone
    twice (`CAT-R21`), and they keep a trail that says what happened from holding two records of
    one act.
    """
    household = await categories_api.a_household_of_three(database)
    bill_id = await a_bill_of(database, household)

    async with bills_api.acts_on(database) as acts:
        with pytest.raises(BillNotPaused) as still_confirmed:
            await acts.resume(viewer=household.member, bill_id=bill_id)
        await acts.pause(viewer=household.member, bill_id=bill_id)
        with pytest.raises(BillAlreadyPaused) as twice:
            await acts.pause(viewer=household.member, bill_id=bill_id)
        await acts.resume(viewer=household.member, bill_id=bill_id)
        with pytest.raises(BillNotPaused) as again:
            await acts.resume(viewer=household.member, bill_id=bill_id)

    assert still_confirmed.value.code == "bill_not_paused"
    assert twice.value.code == "bill_already_paused"
    assert again.value.code == "bill_not_paused"
    record = [
        str(row["kind"])
        for row in await identity.audit_rows(database)
        if str(row["kind"]) in {"bill_paused", "bill_resumed"}
    ]
    # Two acts of one instant, so the trail's order between them is its own; what this slice's
    # refusals are about is that there are two records and not four.
    assert sorted(record) == ["bill_paused", "bill_resumed"]


@pytest.mark.anyio
async def test_BIL_R15_a_viewer_reads_the_dates_and_stops_nothing(database: TestDatabase) -> None:
    """`BIL-R15`, `BIL-R36`: a Viewer reads bills and their occurrences and writes neither.

    The role is refused before anything is read (`IDN-R50`), and a bill id that names nothing is
    refused with a code as every other act of this area refuses one (`SPD-R27`).
    """
    household = await categories_api.a_household_of_three(database)
    bill_id = await a_bill_of(database, household)

    async with bills_api.acts_on(database) as acts:
        read = await acts.read_occurrences(viewer=household.viewer, bill_id=bill_id)
        with pytest.raises(Forbidden) as pausing:
            await acts.pause(viewer=household.viewer, bill_id=bill_id)
        with pytest.raises(Forbidden) as resuming:
            await acts.resume(viewer=household.viewer, bill_id=bill_id)
        with pytest.raises(BillNotFound) as missing:
            await acts.read_occurrences(viewer=household.viewer, bill_id=bills_api.new_id())

    assert len(read) == 12
    assert {(one.code, one.role) for one in (pausing.value, resuming.value)} == {
        ("forbidden", Role.VIEWER)
    }
    assert missing.value.code == "bill_not_found"
    held = await bills_api.bill_row(database, bill_id)
    assert held is not None
    assert held["state"] == "CONFIRMED", "nothing the Viewer tried was written"
    assert await bills_api.count_of(database, "bill_occurrences") == 12
