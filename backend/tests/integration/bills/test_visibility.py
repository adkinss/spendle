"""Which bills a member may read, over the real schema: slice 5.6 of `PLAN.md`.

`BIL-S35` to `S37` are held here, with `BIL-R15`, `R36`, `R37` and `R38` named where a rule is what
an assertion is really about, and the readings this slice takes are held in the tests that would
notice one changing.

**The rule behind `BIL-R36` is the accounts area's, not this area's.** Who may read an account is
`ACC-R09` with `ACC-R11` (`spendle.accounts.domain.visibility`), answered for a member through the
port `spendle.bills.application.ports.ReadableAccounts` and by that area's own adapter — so the
grant a test writes through `tests.support.accounts` is the same row the application reads, and
nothing here decides who may see what. What is this area's is the one line: a bill whose account is
not among them is a bill the member may not read, and an id they may not read is refused exactly as
an id that names nothing (`IDN-R49`, `ACC-R12`).

Three members are needed, and they are `tests.support.categories.a_household_of_three`'s: an Owner,
a Member and a Viewer, the last being `BIL-R15`'s subject in `BIL-S36`. The acts are driven
directly, because their routes arrive with the screens in slice 5.7.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import Any

import pytest

from spendle.accounts.domain.accounts import Visibility
from spendle.bills.domain.bills import BillChanges
from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.errors import BillNotFound, OccurrenceNotFound
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Viewer
from tests.support import accounts as accounts_api
from tests.support import bills as bills_api
from tests.support import categories as categories_api
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
CHECKING = "Everyday Checking"
SAMS_OWN = "Sam's Own"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


async def an_account_of(
    database: TestDatabase,
    household: categories_api.Household,
    *,
    name: str = CHECKING,
    owner_member_id: str | None = None,
    visibility: Visibility = Visibility.SHARED,
) -> str:
    """One account of the household, the way a member makes one (`ACC-R05`)."""
    return await accounts_api.add_account(
        database,
        household_id=household.id,
        owner_member_id=owner_member_id or household.owner.member_id,
        name=name,
        visibility=visibility,
    )


async def a_bill_of(
    database: TestDatabase,
    *,
    viewer: Viewer,
    account_id: str | None,
    next_due_date: date = date(2026, 12, 5),
) -> str:
    """One bill added by hand, falling due inside the thirty days `BIL-R33` covers (`BIL-R13`)."""
    async with bills_api.acts_on(database) as acts:
        made = await acts.add(
            viewer=viewer,
            description="GYM",
            expected_amount_minor=-1599,
            cadence=Cadence.MONTHLY,
            next_due_date=next_due_date,
            account_id=account_id,
            match_text="GYM",
        )
    return made.id


async def the_rows_of(database: TestDatabase, *, bill_id: str) -> list[dict[str, Any]]:
    """One bill's occurrence rows, by date, each as the database holds it (`BIL-R16`)."""
    return await bills_api.occurrence_rows(database, bill_id=bill_id)


def the_id_in(row: dict[str, Any]) -> str:
    """The id of a row the database hands back, as the string every act is given."""
    return str(row["id"])


def a_change_of_the_description(*, description: str = "THEIR GYM") -> BillChanges:
    """A change that names one field, which is what `BIL-R19`'s act carries (`ACC-R21`'s shape)."""
    return BillChanges(sent=frozenset({"description"}), description=description)


@pytest.mark.anyio
async def test_BIL_S35_a_private_accounts_bill_is_read_only_by_the_members_who_may_read_it(
    database: TestDatabase,
) -> None:
    """`BIL-S35`, `BIL-R36`: absent from both lists, and present in both once a grant is there.

    The bill sits on Sam's private account and falls due inside the thirty days `BIL-R33` covers, so
    both lists would hold it — and neither does, for the Member or the Viewer, while Sam reads it in
    both (`ACC-R09`). The grant is written through the accounts area's own support, which is the
    row `ACC-R10` writes, and the same two reads then hold it: nothing else about the bill moved, so
    what changed is the scope and not the bill.
    """
    household = await categories_api.a_household_of_three(database)
    sams_own = await an_account_of(
        database,
        household,
        name=SAMS_OWN,
        owner_member_id=household.owner.member_id,
        visibility=Visibility.PRIVATE,
    )
    bill_id = await a_bill_of(database, viewer=household.owner, account_id=sams_own)

    async with bills_api.acts_on(database) as acts:
        theirs = await acts.read_bills(viewer=household.member)
        theirs_upcoming = await acts.read_upcoming(viewer=household.member)
        watchers = await acts.read_bills(viewer=household.viewer)
        sams = await acts.read_bills(viewer=household.owner)
        sams_upcoming = await acts.read_upcoming(viewer=household.owner)

    assert [bill.id for bill in theirs] == []
    assert theirs_upcoming == []
    assert [bill.id for bill in watchers] == []
    assert [bill.id for bill in sams] == [bill_id]
    assert [entry.bill.id for entry in sams_upcoming] == [bill_id]

    await accounts_api.add_grant(
        database, account_id=sams_own, member_id=household.member.member_id
    )

    async with bills_api.acts_on(database) as acts:
        returned = await acts.read_bills(viewer=household.member)
        returned_upcoming = await acts.read_upcoming(viewer=household.member)

    assert [bill.id for bill in returned] == [bill_id]
    assert [entry.bill.id for entry in returned_upcoming] == [bill_id]


@pytest.mark.anyio
async def test_BIL_R36_every_read_and_every_act_is_scoped_to_what_the_member_may_read(
    database: TestDatabase,
) -> None:
    """`BIL-R36` with `ACC-R12`: the scope is the same for one bill's reads and for the acts.

    `R36` says "every bill list, count and total" — and a read of one bill and an act on one are the
    same question asked of one row, so they are scoped the same way and refused the same way: as if
    the bill did not exist. An act on one of the bill's *dates* is refused as a date that is not
    there, because a date is reached through the bill that holds it. Nothing is written by any of
    them, which is what the row read back holds.
    """
    household = await categories_api.a_household_of_three(database)
    sams_own = await an_account_of(
        database,
        household,
        name=SAMS_OWN,
        owner_member_id=household.owner.member_id,
        visibility=Visibility.PRIVATE,
    )
    mine = await an_account_of(database, household)
    bill_id = await a_bill_of(database, viewer=household.owner, account_id=sams_own)
    due = (await the_rows_of(database, bill_id=bill_id))[0]
    row = await accounts_api.add_transaction(
        database,
        account_id=mine,
        amount_minor=-1800,
        description="GYM",
        posted_date=date(2026, 12, 6),
    )

    async with bills_api.acts_on(database) as acts:
        with pytest.raises(BillNotFound):
            await acts.read_states(viewer=household.member, bill_id=bill_id)
        with pytest.raises(BillNotFound):
            await acts.read_occurrences(viewer=household.member, bill_id=bill_id)
        with pytest.raises(BillNotFound):
            await acts.read_prices(viewer=household.member, bill_id=bill_id)
        with pytest.raises(BillNotFound):
            await acts.change(
                viewer=household.member,
                bill_id=bill_id,
                changes=a_change_of_the_description(),
            )
        with pytest.raises(BillNotFound):
            await acts.pause(viewer=household.member, bill_id=bill_id)
        with pytest.raises(OccurrenceNotFound):
            await acts.skip(viewer=household.member, occurrence_id=the_id_in(due))
        with pytest.raises(OccurrenceNotFound):
            await acts.link(
                viewer=household.member, occurrence_id=the_id_in(due), transaction_id=row
            )

    held = await bills_api.bill_row(database, bill_id)
    assert held is not None
    assert (held["description"], held["state"]) == ("GYM", "CONFIRMED")
    assert (await the_rows_of(database, bill_id=bill_id))[0]["skipped_at"] is None


@pytest.mark.anyio
async def test_BIL_S36_a_viewer_reads_a_shared_bills_everything_and_changes_none_of_it(
    database: TestDatabase,
) -> None:
    """`BIL-S36`, `BIL-R15`, `BIL-R37`: a bill on a shared account is the Viewer's to read.

    A shared account is every member's (`ACC-R09` with `ACC-R11`), so the Viewer reads the bill, its
    dates, its price history and the upcoming list — and every act of `BIL-R15` is refused by role
    before anything is read, which is what makes each refusal a fact about the member rather than a
    rollback. Nothing the Viewer attempted is written, which is what the bill read back holds.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account_of(database, household)
    bill_id = await a_bill_of(database, viewer=household.owner, account_id=account_id)
    due = (await the_rows_of(database, bill_id=bill_id))[0]

    async with bills_api.acts_on(database) as acts:
        held = await acts.read_bills(viewer=household.viewer)
        states = await acts.read_states(viewer=household.viewer, bill_id=bill_id)
        upcoming = await acts.read_upcoming(viewer=household.viewer)
        history = await acts.read_prices(viewer=household.viewer, bill_id=bill_id)
        with pytest.raises(Forbidden):
            await acts.change(
                viewer=household.viewer,
                bill_id=bill_id,
                changes=a_change_of_the_description(),
            )
        with pytest.raises(Forbidden):
            await acts.pause(viewer=household.viewer, bill_id=bill_id)
        with pytest.raises(Forbidden):
            await acts.resume(viewer=household.viewer, bill_id=bill_id)
        with pytest.raises(Forbidden):
            await acts.skip(viewer=household.viewer, occurrence_id=the_id_in(due))

    assert [bill.id for bill in held] == [bill_id]
    assert len(states) == len(await the_rows_of(database, bill_id=bill_id))
    assert [entry.bill.id for entry in upcoming] == [bill_id]
    assert history == []
    held_row = await bills_api.bill_row(database, bill_id)
    assert held_row is not None
    assert (held_row["description"], held_row["state"]) == ("GYM", "CONFIRMED")
    assert (await the_rows_of(database, bill_id=bill_id))[0]["skipped_at"] is None


@pytest.mark.anyio
async def test_BIL_S37_every_act_on_a_bill_is_in_the_trail_with_the_member(
    database: TestDatabase,
) -> None:
    """`BIL-S37`, `BIL-R38`: the seven acts, one record each, with the member named in every one.

    A candidate is confirmed into a bill, its description changed, the bill paused and resumed, a
    payment tied to one of its dates by hand, the price that link recorded accepted, and that date
    unlinked — `R38`'s own list, in the order a member would make them. The trail holds exactly
    those seven records: a detection run and a match the rule finds write none, because `BIL-R09`
    makes the first a computation and `BIL-R25` the second nobody's act.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account_of(database, household)
    member = household.member
    await bills_api.a_group_of(
        database,
        account_id=account_id,
        description="NETFLIX",
        amount_minor=-1599,
        dates=bills_api.the_fifth_of(10, 11, 12),
    )

    async with bills_api.acts_on(database) as acts:
        candidate = (await acts.run_detection(household_id=household.id))[0]
        bill = await acts.confirm(viewer=member, candidate_id=candidate.id)
        await acts.change(
            viewer=member,
            bill_id=bill.id,
            changes=a_change_of_the_description(description="NETFLIX.IO"),
        )
        await acts.pause(viewer=member, bill_id=bill.id)
        await acts.resume(viewer=member, bill_id=bill.id)
        due = (await the_rows_of(database, bill_id=bill.id))[0]
        over = await accounts_api.add_transaction(
            database,
            account_id=account_id,
            amount_minor=-1800,
            description="NETFLIX.IO",
            posted_date=due["due_date"],
        )
        await acts.link(viewer=member, occurrence_id=the_id_in(due), transaction_id=over)
        entry = (await acts.read_prices(viewer=member, bill_id=bill.id))[0]
        await acts.accept_price(viewer=member, price_change_id=entry.id)
        await acts.unlink(viewer=member, occurrence_id=the_id_in(due))

    records = await identity.audit_rows(database)
    assert sorted(str(record["kind"]) for record in records) == [
        "bill_changed",
        "bill_confirmed",
        "bill_occurrence_linked",
        "bill_occurrence_unlinked",
        "bill_paused",
        "bill_price_accepted",
        "bill_resumed",
    ]
    assert {record["acting_member_id"] for record in records} == {member.member_id}
    assert {record["household_id"] for record in records} == {household.id}
