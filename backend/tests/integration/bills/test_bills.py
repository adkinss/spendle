"""What a confirmed, dismissed, added and changed bill writes: slice 5.2 of `PLAN.md`.

`BIL-S10` to `S14` are held here as far as the schema holds them. Three of them end in due dates —
`S10`'s "computed 12 months ahead", `S12`'s "one due date" and `S14`'s "occurrences are
recomputed" — and the table that holds those rows arrives in this slice while the act that
computes them is slice 5.3's, so each of those three says so in its docstring and asserts what
this slice can: the bill. Every layer behind the acts is real, and the rows a test starts from are
written through the areas' own metadata.

The acts are driven rather than a route: `005`'s routes arrive with the screens (slice 5.7), and
what these scenarios are about is what the acts write.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta

import pytest

from spendle.bills.domain.bills import BillChanges, BillKind, BillState
from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.errors import (
    BillNotFound,
    CandidateIsAlreadyABill,
    CandidateNotFound,
    DismissalNotFound,
)
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role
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


async def a_monthly_netflix_candidate(
    database: TestDatabase, household: categories_api.Household
) -> tuple[str, str]:
    """The state `BIL-S01` leaves: an account, its three "NETFLIX" rows, and the candidate they are.

    The rows are the ones that scenario names — -1599 on the 5th of three months — so a test
    starting here starts from the same group, and the candidate is found by the act rather than
    written by hand.
    """
    account_id = await accounts_api.add_account(
        database,
        household_id=household.id,
        owner_member_id=household.owner.member_id,
        name="Everyday Checking",
    )
    await bills_api.a_group_of(
        database,
        account_id=account_id,
        description="NETFLIX",
        amount_minor=-1599,
        dates=bills_api.the_fifth_of(10, 11, 12),
    )
    async with bills_api.acts_on(database) as acts:
        found = await acts.run_detection(household_id=household.id)
    assert len(found) == 1, "the three rows of BIL-S01 are one candidate"
    return account_id, found[0].id


@pytest.mark.anyio
async def test_BIL_S10_a_member_confirms_the_candidate_and_the_bill_holds_its_four_facts(
    database: TestDatabase,
) -> None:
    """`BIL-S10`, `BIL-R11`, `BIL-R14`: the four facts, the bill, the twelve months and the record.

    The scenario's last clause — "its occurrences are computed 12 months ahead" — is `BIL-R16`'s,
    and slice 5.3 is where the rows arrive: they are read back from the table, the first of them
    being the next date the bill falls due on and the last eleven months after it.
    """
    household = await categories_api.a_household_of_three(database)
    account_id, candidate_id = await a_monthly_netflix_candidate(database, household)

    async with bills_api.acts_on(database) as acts:
        confirmed = await acts.confirm(viewer=household.member, candidate_id=candidate_id)

    assert confirmed.description == "NETFLIX"
    assert confirmed.kind is BillKind.BILL
    assert confirmed.state is BillState.CONFIRMED
    held = await bills_api.bill_row(database, confirmed.id)
    assert held is not None
    assert (
        held["description"],
        held["expected_amount_minor"],
        held["cadence"],
        str(held["account_id"]),
    ) == ("NETFLIX", -1599, "MONTHLY", account_id)
    assert (held["kind"], held["state"]) == ("BILL", "CONFIRMED")
    assert (held["amount_tolerance_percent"], held["match_text"]) == (10, "NETFLIX")
    assert str(held["candidate_id"]) == candidate_id
    # The next date the monthly cadence expects after the group's last row, which is what
    # `BIL-R16` counts its twelve months from.
    assert held["next_due_date"] == date(2027, 1, 5)
    dates = await bills_api.due_dates(database, bill_id=confirmed.id)
    assert (len(dates), dates[0], dates[-1]) == (12, date(2027, 1, 5), date(2027, 12, 5))

    trail = [row for row in await identity.audit_rows(database) if row["kind"] == "bill_confirmed"]
    assert len(trail) == 1
    assert str(trail[0]["acting_member_id"]) == household.member.member_id
    assert str(trail[0]["details"]["bill_id"]) == confirmed.id
    assert str(trail[0]["details"]["candidate_id"]) == candidate_id


@pytest.mark.anyio
async def test_BIL_S12_a_member_adds_a_one_off_bill_and_it_carries_no_cadence(
    database: TestDatabase,
) -> None:
    """`BIL-S12`, `BIL-R13`: a one-off is a bill with no cadence, and exactly one due date.

    The one due date is the single occurrence `BIL-R16` writes for it: a bill with a cadence holds
    twelve months of them (slice 5.3's arithmetic), and a one-off holds the date it falls due on and
    no other.
    """
    household = await categories_api.a_household_of_three(database)
    async with bills_api.acts_on(database) as acts:
        made = await acts.add(
            viewer=household.member,
            description="Passport renewal",
            expected_amount_minor=-11000,
            cadence=None,
            next_due_date=date(2027, 2, 1),
        )

    assert made.cadence is None
    assert made.description == "Passport renewal"
    held = await bills_api.bill_row(database, made.id)
    assert held is not None
    assert held["cadence"] is None
    assert held["next_due_date"] == date(2027, 2, 1)
    assert (held["expected_amount_minor"], held["kind"], held["state"]) == (
        -11000,
        "BILL",
        "CONFIRMED",
    )
    assert await bills_api.due_dates(database, bill_id=made.id) == [date(2027, 2, 1)], (
        "one due date and no cadence is the whole schedule a one-off has"
    )


@pytest.mark.anyio
async def test_BIL_S13_a_viewer_reads_the_bill_list_and_writes_nothing_of_it(
    database: TestDatabase,
) -> None:
    """`BIL-S13`, `BIL-R15`: the list is returned, and all four acts are refused by role.

    The role is refused before anything is read (`IDN-R50`), so "nothing was written" is a fact
    about the refusals rather than about a rollback: the two bills are the ones the Owner's and
    the Member's own acts left. The two acts are a day apart on the clock (`FCT-R03`), so the
    list's own order — creation, then id — is a fact the assertion reads rather than a tie this
    test wrote.
    """
    household = await categories_api.a_household_of_three(database)
    account_id, candidate_id = await a_monthly_netflix_candidate(database, household)
    async with bills_api.acts_on(database) as acts:
        confirmed = await acts.confirm(viewer=household.owner, candidate_id=candidate_id)
    async with bills_api.acts_on(database, now=NOW + timedelta(days=1)) as acts:
        by_hand = await acts.add(
            viewer=household.member,
            description="Rent",
            expected_amount_minor=-180000,
            cadence=Cadence.MONTHLY,
            next_due_date=date(2027, 1, 1),
            account_id=account_id,
        )
        read = await acts.read_bills(viewer=household.viewer)
        read_again = await acts.read_bills(viewer=household.owner)

        refusals = []
        for act in (
            lambda: acts.confirm(viewer=household.viewer, candidate_id=candidate_id),
            lambda: acts.dismiss(viewer=household.viewer, candidate_id=candidate_id),
            lambda: acts.add(
                viewer=household.viewer,
                description="Something",
                expected_amount_minor=-100,
                cadence=None,
                next_due_date=date(2027, 4, 1),
            ),
            lambda: acts.change(
                viewer=household.viewer,
                bill_id=by_hand.id,
                changes=BillChanges(sent=frozenset({"description"}), description="Rent for March"),
            ),
        ):
            with pytest.raises(Forbidden) as refused:
                await act()
            refusals.append(refused.value)

    assert [bill.id for bill in read] == [confirmed.id, by_hand.id], "oldest first"
    assert read_again == read, "a list read twice holds the same order"
    assert {(one.code, one.role) for one in refusals} == {("forbidden", Role.VIEWER)}
    assert await bills_api.count_of(database, "bills") == 2
    still = await bills_api.bill_row(database, by_hand.id)
    assert still is not None
    assert still["description"] == "Rent"
    written = [
        row for row in await identity.audit_rows(database) if str(row["kind"]).startswith("bill_")
    ]
    assert {str(row["kind"]) for row in written} == {"bill_confirmed", "bill_added"}


@pytest.mark.anyio
async def test_BIL_S14_a_member_changes_the_cadence_and_the_expected_amount(
    database: TestDatabase,
) -> None:
    """`BIL-S14`, `BIL-R19`: both change, and nothing else does.

    The scenario's last clause — "its occurrences are recomputed" — is `BIL-R19`'s second half: the
    twelve monthly dates of the bill become the four quarterly ones, all of them written from the
    first due date the bill already had, each expecting the new amount.
    """
    household = await categories_api.a_household_of_three(database)
    _, candidate_id = await a_monthly_netflix_candidate(database, household)
    async with bills_api.acts_on(database) as acts:
        bill = await acts.confirm(viewer=household.member, candidate_id=candidate_id)
        changed = await acts.change(
            viewer=household.member,
            bill_id=bill.id,
            changes=BillChanges(
                sent=frozenset({"cadence", "expected_amount_minor"}),
                cadence=Cadence.QUARTERLY,
                expected_amount_minor=-1750,
            ),
        )

    assert changed.cadence is Cadence.QUARTERLY
    assert changed.expected_amount_minor == -1750
    assert changed.description == "NETFLIX"
    held = await bills_api.bill_row(database, bill.id)
    assert held is not None
    assert (held["cadence"], held["expected_amount_minor"]) == ("QUARTERLY", -1750)
    assert held["next_due_date"] == date(2027, 1, 5), "a change of cadence moves no date on its own"
    recomputed = await bills_api.occurrence_rows(database, bill_id=bill.id)
    assert [row["due_date"] for row in recomputed] == [
        date(2027, 1, 5),
        date(2027, 4, 5),
        date(2027, 7, 5),
        date(2027, 10, 5),
    ]
    assert {row["expected_amount_minor"] for row in recomputed} == {-1750}

    trail = [row for row in await identity.audit_rows(database) if row["kind"] == "bill_changed"]
    assert len(trail) == 1
    assert str(trail[0]["acting_member_id"]) == household.member.member_id
    assert trail[0]["details"]["from"] == {"cadence": "MONTHLY", "expected_amount_minor": -1599}
    assert trail[0]["details"]["to"] == {"cadence": "QUARTERLY", "expected_amount_minor": -1750}


@pytest.mark.anyio
async def test_BIL_R14_the_four_prefilled_facts_are_all_editable_at_confirmation(
    database: TestDatabase,
) -> None:
    """`BIL-R14`: "every one of those SHALL be editable", not merely shown.

    The Member corrects all four in the act that confirms the candidate — the description, the
    expected amount, the cadence and the account — and the bill holds the corrections while still
    naming the candidate it came from.
    """
    household = await categories_api.a_household_of_three(database)
    _, candidate_id = await a_monthly_netflix_candidate(database, household)
    elsewhere = await accounts_api.add_account(
        database,
        household_id=household.id,
        owner_member_id=household.owner.member_id,
        name="The Credit Card",
    )

    async with bills_api.acts_on(database) as acts:
        confirmed = await acts.confirm(
            viewer=household.member,
            candidate_id=candidate_id,
            changes=BillChanges(
                sent=frozenset(
                    {
                        "description",
                        "expected_amount_minor",
                        "cadence",
                        "account_id",
                        "match_text",
                    }
                ),
                description="Netflix Premium",
                expected_amount_minor=-1799,
                cadence=Cadence.FORTNIGHTLY,
                account_id=elsewhere,
                match_text="NETFLIX PREMIUM",
            ),
        )

    assert (confirmed.description, confirmed.expected_amount_minor) == ("Netflix Premium", -1799)
    assert confirmed.cadence is Cadence.FORTNIGHTLY
    held = await bills_api.bill_row(database, confirmed.id)
    assert held is not None
    assert (str(held["account_id"]), held["match_text"]) == (elsewhere, "NETFLIX PREMIUM")
    assert str(held["candidate_id"]) == candidate_id, "the candidate is still where it came from"


@pytest.mark.anyio
async def test_BIL_R10_a_bill_holds_the_candidate_it_came_from_or_nothing(
    database: TestDatabase,
) -> None:
    """`BIL-R10`: "the candidate it came from when it came from one" — and a hand-made one holds
    none.

    The candidate row itself is not consumed by confirmation: the bill names it, and the record of
    what was found stays where it was found.
    """
    household = await categories_api.a_household_of_three(database)
    _, candidate_id = await a_monthly_netflix_candidate(database, household)
    async with bills_api.acts_on(database) as acts:
        confirmed = await acts.confirm(viewer=household.member, candidate_id=candidate_id)
        by_hand = await acts.add(
            viewer=household.member,
            description="Music lessons",
            expected_amount_minor=-8000,
            cadence=Cadence.MONTHLY,
            next_due_date=date(2027, 1, 8),
        )

    confirmed_row = await bills_api.bill_row(database, confirmed.id)
    by_hand_row = await bills_api.bill_row(database, by_hand.id)
    assert confirmed_row is not None
    assert by_hand_row is not None
    assert str(confirmed_row["candidate_id"]) == candidate_id
    assert by_hand_row["candidate_id"] is None
    assert await bills_api.candidate_row(database, candidate_id) is not None


@pytest.mark.anyio
async def test_BIL_R38_every_act_of_this_slice_is_recorded_with_the_member_named(
    database: TestDatabase,
) -> None:
    """`BIL-R38`: confirm, dismiss, restore, add and change are each one record, with who made it.

    Two more of that requirement's list — pause and resume — arrive in slice 5.3 and are asserted
    there; the rest of it — link, unlink and accepting a price — is `BIL-S37`, which slice 5.6
    holds.
    """
    household = await categories_api.a_household_of_three(database)
    account_id, candidate_id = await a_monthly_netflix_candidate(database, household)
    # A second group, because `BIL-R11`'s two answers are alternatives: the candidate that was
    # confirmed is a bill, and the one a member dismisses is a proposal beside it.
    await bills_api.a_group_of(
        database,
        account_id=account_id,
        description="SPOTIFY",
        amount_minor=-999,
        dates=bills_api.the_fifth_of(10, 11, 12),
    )
    async with bills_api.acts_on(database) as acts:
        found = await acts.run_detection(household_id=household.id)
        rejected = [one.id for one in found if one.merchant == "SPOTIFY"]
        assert len(rejected) == 1, "the second group is one candidate"
        confirmed = await acts.confirm(viewer=household.owner, candidate_id=candidate_id)
        dismissed = await acts.dismiss(viewer=household.member, candidate_id=rejected[0])
        await acts.restore(viewer=household.member, dismissal_id=dismissed.id)
        await acts.add(
            viewer=household.owner,
            description="Insurance",
            expected_amount_minor=-9000,
            cadence=Cadence.ANNUAL,
            next_due_date=date(2027, 6, 1),
        )
        await acts.change(
            viewer=household.member,
            bill_id=confirmed.id,
            changes=BillChanges(sent=frozenset({"description"}), description="Netflix"),
        )

    trail = {
        str(row["kind"]): str(row["acting_member_id"])
        for row in await identity.audit_rows(database)
        if str(row["kind"]).startswith("bill_")
        or str(row["kind"]) in {"candidate_restored", "candidate_dismissed"}
    }
    assert trail == {
        "bill_confirmed": household.owner.member_id,
        "candidate_dismissed": household.member.member_id,
        "candidate_restored": household.member.member_id,
        "bill_added": household.owner.member_id,
        "bill_changed": household.member.member_id,
    }


@pytest.mark.anyio
async def test_BIL_R11_a_candidate_a_bill_came_from_is_no_longer_a_proposal(
    database: TestDatabase,
) -> None:
    """`BIL-R11`: a candidate is confirmed or dismissed, and a confirmed one is a bill already.

    This refusal is the slice's own, and the schema holds its other half: `BIL-R10` keeps the
    candidate a bill names, so dismissing it would either leave a bill pointing at nothing or fail
    at the key. Refusing it here is what makes the answer a code and a sentence rather than a
    `500` (`SPD-R27`), and neither the candidate nor the dismissal moves.
    """
    household = await categories_api.a_household_of_three(database)
    _, candidate_id = await a_monthly_netflix_candidate(database, household)
    async with bills_api.acts_on(database) as acts:
        await acts.confirm(viewer=household.member, candidate_id=candidate_id)
        with pytest.raises(CandidateIsAlreadyABill) as refused:
            await acts.dismiss(viewer=household.member, candidate_id=candidate_id)

    assert refused.value.code == "candidate_is_already_a_bill"
    assert await bills_api.count_of(database, "bill_dismissals") == 0
    assert await bills_api.candidate_row(database, candidate_id) is not None


@pytest.mark.anyio
async def test_BIL_R10_an_id_that_names_nothing_is_refused_with_a_code(
    database: TestDatabase,
) -> None:
    """`BIL-R10`, `BIL-R12`: each act looks its row up in the viewer's own household (`IDN-R49`).

    The same answer covers an id that names nothing and an id that names another household's row,
    and every one is a code and a sentence rather than a failure (`SPD-R27`).
    """
    household = await categories_api.a_household_of_three(database)
    nowhere = bills_api.new_id()
    async with bills_api.acts_on(database) as acts:
        with pytest.raises(CandidateNotFound) as no_candidate:
            await acts.confirm(viewer=household.member, candidate_id=nowhere)
        with pytest.raises(CandidateNotFound):
            await acts.dismiss(viewer=household.member, candidate_id=nowhere)
        with pytest.raises(DismissalNotFound) as no_dismissal:
            await acts.restore(viewer=household.member, dismissal_id=nowhere)
        with pytest.raises(BillNotFound) as no_bill:
            await acts.change(
                viewer=household.member,
                bill_id=nowhere,
                changes=BillChanges(sent=frozenset({"description"}), description="Anything"),
            )

    assert no_candidate.value.code == "candidate_not_found"
    assert no_dismissal.value.code == "dismissal_not_found"
    assert no_bill.value.code == "bill_not_found"
    assert await bills_api.count_of(database, "bills") == 0
    assert await bills_api.count_of(database, "bill_dismissals") == 0
