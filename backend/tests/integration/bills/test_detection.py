"""What a run of detection writes, and what it leaves alone: slice 5.2 of `PLAN.md`.

Slice 5.1 proved the computation over rows passed in; this is the same computation over stored
transactions, with the two facts that only the database can answer — which rows are an end of a
transfer or marked "leave out of reports" (`BIL-R08`), and which of the household's categories are
the income kind's (`BIL-R06`) — read through the ports those two facts belong to.

`BIL-R07` is the whole of this file's subject: detection creates one candidate per merchant,
account and cadence however often it runs, and `BIL-R12` is the one thing that keeps a proposal
away — a dismissal, which lasts six months and which a member may undo by hand (`BIL-S11`).
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta

import pytest
import sqlalchemy as sa

from spendle.accounts.adapters import tables as account_tables
from spendle.categories.domain.categories import CategoryKind
from tests.support import accounts as accounts_api
from tests.support import bills as bills_api
from tests.support import categories as categories_api
from tests.support import identity
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
# The four months `BIL-S01`'s candidates and this file's groups are dated in, in order.
FIRST_FOUR_MONTHS = [
    date(2026, 10, 5),
    date(2026, 11, 5),
    date(2026, 12, 5),
    date(2027, 1, 5),
]


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


async def an_account(database: TestDatabase, household: categories_api.Household) -> str:
    """One shared account of the household, which is what every group is grouped by (`BIL-R01`)."""
    return await accounts_api.add_account(
        database,
        household_id=household.id,
        owner_member_id=household.owner.member_id,
        name="Everyday Checking",
    )


async def a_wallet(database: TestDatabase, household: categories_api.Household) -> str:
    """The account a purchase in a wallet sits in, which is the pair's other end (`ACC-R72`)."""
    return await accounts_api.add_account(
        database,
        household_id=household.id,
        owner_member_id=household.owner.member_id,
        name="PayPal",
        type="WALLET",
    )


@pytest.mark.anyio
async def test_BIL_R07_a_second_run_leaves_one_candidate_for_the_same_merchant_and_account(
    database: TestDatabase,
) -> None:
    """`BIL-R07`, `SPD-R19`: three runs, one row, and the id it always had.

    The row a run does not change is `first_seen_at` — the candidate was found the first time —
    while `last_seen_at` moves to every run's own instant, which is what makes "however often it
    runs" a fact about the row rather than about the number of runs.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account(database, household)
    await bills_api.a_group_of(
        database,
        account_id=account_id,
        description="NETFLIX",
        amount_minor=-1599,
        dates=bills_api.the_fifth_of(10, 11, 12),
    )

    async with bills_api.acts_on(database) as acts:
        first = await acts.run_detection(household_id=household.id)
        second = await acts.run_detection(household_id=household.id)
        third = await acts.run_detection(household_id=household.id)
    async with bills_api.acts_on(database, now=NOW + timedelta(days=7)) as acts:
        later = await acts.run_detection(household_id=household.id)

    assert [len(run) for run in (first, second, third, later)] == [1, 1, 1, 1]
    assert {one.id for one in (first[0], second[0], third[0], later[0])} == {first[0].id}
    held = await bills_api.candidate_rows(database)
    assert len(held) == 1
    assert str(held[0]["id"]) == first[0].id
    assert (held[0]["merchant"], held[0]["cadence"], held[0]["occurrences"]) == (
        "NETFLIX",
        "MONTHLY",
        3,
    )
    assert held[0]["first_seen_at"] == NOW
    assert held[0]["last_seen_at"] == NOW + timedelta(days=7)


@pytest.mark.anyio
async def test_BIL_R08_a_transfer_end_and_a_row_out_of_reports_take_no_part(
    database: TestDatabase,
) -> None:
    """`BIL-R08`: both exclusions are read from the row, and the count each one moves is the proof.

    Each refused group holds two plain rows and a third that would make it a candidate if it took
    part: with the flag read, two rows are not a monthly candidate and none appears; if either
    flag were passed over, that group would be proposed. The `SPOTIFY` group beside them is the
    control that the shape being refused is otherwise proposable.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account(database, household)
    netflix = await bills_api.a_group_of(
        database,
        account_id=account_id,
        description="NETFLIX",
        amount_minor=-1599,
        dates=FIRST_FOUR_MONTHS[:3],
    )
    gym = await bills_api.a_group_of(
        database,
        account_id=account_id,
        description="GYM",
        amount_minor=-4000,
        dates=FIRST_FOUR_MONTHS[:3],
    )
    await bills_api.a_group_of(
        database,
        account_id=account_id,
        description="SPOTIFY",
        amount_minor=-999,
        dates=FIRST_FOUR_MONTHS[:3],
    )
    # One row is an end of a transfer (`ACC-R28`) and one a member marked "leave out of reports"
    # (`ACC-R23`); the other end of the link is a row of its own, so the link is a real one.
    other = await accounts_api.add_transaction(
        database, account_id=account_id, amount_minor=-500, description="An unrelated row"
    )
    await accounts_api.link_transfer(database, transaction_a_id=gym[2], transaction_b_id=other)
    await _flag_out_of_reports(database, netflix[2])

    async with bills_api.acts_on(database) as acts:
        found = await acts.run_detection(household_id=household.id)

    assert [one.merchant for one in found] == ["SPOTIFY"]
    assert [str(row["merchant"]) for row in await bills_api.candidate_rows(database)] == ["SPOTIFY"]


@pytest.mark.anyio
async def test_BIL_S40_the_fundings_of_a_pair_are_no_candidate_and_the_purchases_are(
    database: TestDatabase,
) -> None:
    """`BIL-S40`, `BIL-R08` with `ACC-R74`: the same shape twice, and only the purchases proposed.

    Three purchases in the wallet and three fundings in the account that paid are one group each:
    the same three dates, the same -1599 and one merchant on one account apiece, so the only thing
    telling the two groups apart is the link — the funding is the row that paid for a purchase
    (`ACC-R72`) and repeats nothing (`BIL-R08`), while the purchase counts as ordinary spending and
    is proposed. A run that proposed both would name a merchant twice for money spent once.
    """
    household = await categories_api.a_household_of_three(database)
    checking = await an_account(database, household)
    wallet = await a_wallet(database, household)
    purchases = await bills_api.a_group_of(
        database,
        account_id=wallet,
        description="Streamly",
        amount_minor=-1599,
        dates=bills_api.the_fifth_of(10, 11, 12),
    )
    fundings = await bills_api.a_group_of(
        database,
        account_id=checking,
        description="PAYPAL *INST XFER",
        amount_minor=-1599,
        dates=bills_api.the_fifth_of(10, 11, 12),
    )
    for purchase, funding in zip(purchases, fundings, strict=True):
        await accounts_api.link_paid_through(
            database, purchase_transaction_id=purchase, funding_transaction_id=funding
        )

    async with bills_api.acts_on(database) as acts:
        found = await acts.run_detection(household_id=household.id)

    assert [(one.merchant, one.account_id) for one in found] == [("STREAMLY", wallet)]
    held = await bills_api.candidate_rows(database)
    assert [(str(row["merchant"]), str(row["account_id"])) for row in held] == [
        ("STREAMLY", wallet)
    ]


async def _flag_out_of_reports(database: TestDatabase, transaction_id: str) -> None:
    """A member's own mark on one row (`ACC-R23`), written the way that area's act writes it."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.update(account_tables.transactions)
            .where(account_tables.transactions.c.id == transaction_id)
            .values(excluded_from_reports=True)
        )


async def a_netflix_candidate(database: TestDatabase, household: categories_api.Household) -> str:
    """`BIL-S01`'s group, stored and run over, answering the candidate's id (`BIL-R07`)."""
    account_id = await an_account(database, household)
    await bills_api.a_group_of(
        database,
        account_id=account_id,
        description="NETFLIX",
        amount_minor=-1599,
        dates=bills_api.the_fifth_of(10, 11, 12),
    )
    async with bills_api.acts_on(database) as acts:
        found = await acts.run_detection(household_id=household.id)
    assert len(found) == 1
    return found[0].id


@pytest.mark.anyio
async def test_BIL_R06_a_group_a_member_categorised_as_income_is_not_a_candidate(
    database: TestDatabase,
) -> None:
    """`BIL-R06`: the category's kind is the categories area's own answer, read through the port.

    Two groups of one merchant, one description, one set of months and one amount, differing in
    the one way that is not the category: the account, which is the other half of a group's key.
    The group labelled with the household's `INCOME` category is refused and the one labelled with
    its expense category is proposed, so the answer is about the kind rather than about a flag
    this test set or about a shape detection would have refused anyway.
    """
    household = await categories_api.a_household_of_three(database)
    current = await an_account(database, household)
    elsewhere = await accounts_api.add_account(
        database,
        household_id=household.id,
        owner_member_id=household.owner.member_id,
        name="The Savings Account",
    )
    salary = await categories_api.add_category(
        database, household_id=household.id, name="Salary", kind=CategoryKind.INCOME
    )
    groceries = await categories_api.add_category(
        database, household_id=household.id, name="Groceries", kind=CategoryKind.EXPENSE
    )
    await bills_api.a_group_of(
        database,
        account_id=current,
        description="ACME PAYROLL",
        amount_minor=-159900,
        dates=bills_api.the_fifth_of(10, 11, 12),
        category_id=salary,
    )
    await bills_api.a_group_of(
        database,
        account_id=elsewhere,
        description="ACME PAYROLL",
        amount_minor=-159900,
        dates=bills_api.the_fifth_of(10, 11, 12),
        category_id=groceries,
    )

    async with bills_api.acts_on(database) as acts:
        found = await acts.run_detection(household_id=household.id)

    assert [one.account_id for one in found] == [elsewhere]
    assert found[0].occurrences == 3, "the three rows the expense category names are the group"
    held = await bills_api.candidate_rows(database)
    assert len(held) == 1, "the income group is refused and the expense group is one row"


@pytest.mark.anyio
async def test_BIL_S11_a_dismissal_keeps_a_candidate_away_and_a_restore_brings_it_back(
    database: TestDatabase,
) -> None:
    """`BIL-S11`, `BIL-R11`, `BIL-R12`: not proposed, and proposed again once it is restored.

    The dismissal is recorded against the merchant, the account and the cadence — the three facts
    `BIL-R11` names, which are exactly a candidate's identity — and it takes the proposal away, so
    a run within the six months finds nothing to store. Restoring it by hand clears that record,
    and the next run proposes the merchant again.
    """
    household = await categories_api.a_household_of_three(database)
    candidate_id = await a_netflix_candidate(database, household)

    async with bills_api.acts_on(database) as acts:
        dismissed = await acts.dismiss(viewer=household.member, candidate_id=candidate_id)
        assert await bills_api.candidate_row(database, candidate_id) is None
        within_the_window = await acts.run_detection(household_id=household.id)
        restored = await acts.restore(viewer=household.owner, dismissal_id=dismissed.id)
        again = await acts.run_detection(household_id=household.id)

    assert within_the_window == []
    assert restored.restored_by_member_id == household.owner.member_id
    assert restored.restored_at is not None
    assert [one.merchant for one in again] == ["NETFLIX"]
    held = await bills_api.dismissal_rows(database)
    assert len(held) == 1
    assert (str(held[0]["merchant"]), held[0]["cadence"]) == ("NETFLIX", "MONTHLY")
    assert str(held[0]["dismissed_by_member_id"]) == household.member.member_id
    kinds = {str(row["kind"]) for row in await identity.audit_rows(database)}
    assert {"candidate_dismissed", "candidate_restored"} <= kinds


@pytest.mark.anyio
async def test_BIL_R12_the_dismissal_lasts_six_months_and_no_longer(database: TestDatabase) -> None:
    """`BIL-R12`: five months later it is still away, and at six months it is proposed again.

    The clock is the seam the six months are read against (`FCT-R03`), so each run says what
    instant it runs at rather than the test waiting for one. Six months exactly is when the window
    has closed — "SHALL NOT be proposed again for 6 months" — so the run at that instant proposes
    it, and the record of the dismissal stays where it was either way.
    """
    household = await categories_api.a_household_of_three(database)
    candidate_id = await a_netflix_candidate(database, household)
    async with bills_api.acts_on(database) as acts:
        await acts.dismiss(viewer=household.member, candidate_id=candidate_id)

    async with bills_api.acts_on(database, now=_at(2027, 5, 1)) as acts:
        five_months_later = await acts.run_detection(household_id=household.id)
    async with bills_api.acts_on(database, now=_at(2027, 6, 1)) as acts:
        six_months_later = await acts.run_detection(household_id=household.id)

    assert five_months_later == []
    assert [one.merchant for one in six_months_later] == ["NETFLIX"]
    assert len(await bills_api.dismissal_rows(database)) == 1, "the record of the act stays"


def _at(year: int, month: int, day: int = 1) -> datetime:
    """An instant on the first of a month, for a test that moves the clock forward (`FCT-R03`)."""
    return datetime(year, month, day, 12, 0, tzinfo=UTC)


@pytest.mark.anyio
async def test_BIL_R09_a_run_creates_no_bill_and_changes_no_transaction(
    database: TestDatabase,
) -> None:
    """`BIL-R09`: detection proposes, and writes nothing but the proposal.

    The row is compared with itself before and after the run, because "no transaction has changed"
    is about the whole row rather than about the four columns a candidate happens to read.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await an_account(database, household)
    rows = await bills_api.a_group_of(
        database,
        account_id=account_id,
        description="NETFLIX",
        amount_minor=-1599,
        dates=bills_api.the_fifth_of(10, 11, 12),
    )
    before = await bills_api.transaction_row(database, rows[-1])

    async with bills_api.acts_on(database) as acts:
        found = await acts.run_detection(household_id=household.id)

    assert len(found) == 1
    after = await bills_api.transaction_row(database, rows[-1])
    assert after == before
    assert await bills_api.count_of(database, "bills") == 0
    assert await bills_api.count_of(database, "bill_occurrences") == 0
    assert await bills_api.count_of(database, "bill_price_history") == 0
    assert await bills_api.count_of(database, "bill_candidates") == 1
