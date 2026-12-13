"""The month's category totals over the real tables: `CAT-S26` to `S30`.

The totals have no route until the screens arrive (slice 4.7), so the read is driven through
`tests/support/categories.acts_on` over the household the *real* setup made — its fourteen
categories (`CAT-R03`), its real tables, and the accounts area's own readers for the rows the figure
is made of. The rows are written straight to the schema through `tests/support/accounts`, because
each scenario says "a month with transactions": what is held here is what the arithmetic does with
rows and which rows it receives, and how a row arrives is the sync's and the import's own.

The five scenarios are held here as the read behaves:

- `CAT-S26` — two Groceries rows and one split, and the split is counted by its parts.
- `CAT-S27` — a transfer pair and a row marked "leave out of reports" are in no category's figure,
  and a row whose delete is in force is in none either (`ACC-R20`, `ACC-R23`, `ACC-R28`).
- `CAT-S28` — a refund lowers what its category spent rather than counting as income.
- `CAT-S29` — the answer names the month, the household's zone, the count it covers, and the
  uncategorized spending on its own.
- `CAT-S30` — two members who may read the same accounts read identical figures, and a member's
  private account is in their own figures and in nobody else's.
- `CAT-S42` — the two rows of a paid-through pair: the purchase is in its own category and the
  funding is in none, so the month holds the money once (`ACC-R74`).

`CAT-S30`'s first clause names three readers and one of them exists in this phase: the categories
endpoint arrives with the screen (4.7), and the dashboard's panel and the forecast are phases 8 and
6. What makes the three answers identical is that there is one of them — `ReadMonthlyTotals` over
`monthly_totals`, which `tests/unit/categories/test_totals.py` holds to one module (`CAT-R34`) — and
the identity itself is named by those phases' tests when the other two readers exist.

One test here is not a scenario's: `CAT-R32`'s other half is that the answer names the part of the
viewer's scope it could not be made of, and `CAT-R35`'s is that it says nothing at all about an
account the viewer may not read.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.accounts import AccountType, Visibility
from spendle.categories.domain.totals import MonthlyTotals
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_support
from tests.support import api, categories, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
NOVEMBER = YearMonth(2026, 11)
A_DAY_IN_NOVEMBER = date(2026, 11, 12)
GROCERIES = "Groceries"
DINING = "Dining"
SHOPPING = "Shopping"
SALARY = "Salary"
CHECKING = "Everyday Checking"
SAVINGS = "Rainy Day Savings"
BROKERAGE = "Brokerage Account"
HAND_MADE = "A Hand-Made Account"
PAYPAL = "PayPal"
ALEXS_OWN = "Alex's Own Card"
JORDANS_OWN = "Jordan's Own Savings"
WHOLE_FOODS = "WHOLE FOODS MKT 104"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application the household is set up through (`IDN-R01`).

    Nothing here reaches the bank or a file: the rows a scenario needs are written straight to the
    schema, and what the setup is for is the household and the set it comes with (`CAT-R03`).
    """
    return api.app_on(database, clock=clock)


@pytest.fixture(autouse=True)
def the_household_is_set_up(database: TestDatabase, app: ASGIApp) -> None:
    """The real setup's household, so the fourteen categories of `CAT-R03` are the spec's own."""
    asyncio.run(_set_the_instance_up(app))


async def _set_the_instance_up(app: ASGIApp) -> None:
    """One browser sets the instance up, and signs out again (`IDN-R01`, `IDN-R38`)."""
    async with api.signed_in(app):
        return


async def the_category(database: TestDatabase, name: str) -> str:
    """The id of one of the fourteen categories setup made (`CAT-R03`)."""
    for row in await categories.category_rows(database):
        if row["name"] == name:
            return str(row["id"])
    raise AssertionError(f"the household holds no category named {name}")


async def the_viewer(
    database: TestDatabase, *, login_name: str = "sam", role: Role = Role.OWNER
) -> Viewer:
    """A member of the set-up household, as a request carries them (`SPD-R10`, `IDN-R48`)."""
    household = await identity.the_household(database)
    member = await identity.member_row(database, login_name)
    return Viewer(
        household_id=str(household["id"]),
        member_id=str(member["id"]),
        role=role,
        time_zone=str(household["time_zone"]),
    )


async def a_member(database: TestDatabase, *, login_name: str, role: Role = Role.MEMBER) -> Viewer:
    """One more member of the set-up household, with the role the test needs (`IDN-R12`)."""
    household = await identity.the_household(database)
    member_id = await identity.add_member(
        database, login_name=login_name, created_at=NOW, role=role
    )
    return Viewer(
        household_id=str(household["id"]),
        member_id=member_id,
        role=role,
        time_zone=str(household["time_zone"]),
    )


async def an_account(
    database: TestDatabase,
    household: Viewer,
    *,
    name: str,
    owner_member_id: str | None = None,
    visibility: Visibility | str = Visibility.SHARED,
    connection_id: str | None = None,
    type: AccountType | str = AccountType.CHECKING,
) -> str:
    """An account of the household, written straight to the schema (`ACC-R05`, `ACC-R11`).

    A `connection_id` is what makes an account a *linked* one — the state `ACC-R01` holds for an
    account a bank reports, and the state that says a row of it can arrive by a sync. The two linked
    columns move together, as `accounts.a_linked_account_carries_both` requires, so the source's own
    account id is written beside the connection's. The type is a caller's to name, because which
    account of a paid-through pair is the wallet is a fact about the two types (`ACC-R72`).
    """
    return await accounts_support.add_account(
        database,
        household_id=household.household_id,
        owner_member_id=owner_member_id or household.member_id,
        name=name,
        type=type,
        visibility=visibility,
        connection_id=connection_id,
        source_account_id=None if connection_id is None else accounts_support.new_id(),
    )


async def a_row(
    database: TestDatabase,
    account_id: str,
    *,
    amount_minor: int,
    category_id: str | None = None,
    description: str = WHOLE_FOODS,
    excluded: bool = False,
    deleted: bool = False,
) -> str:
    """One transaction of the month, written straight to the schema (`ACC-R18`)."""
    return await accounts_support.add_transaction(
        database,
        account_id=account_id,
        amount_minor=amount_minor,
        description=description,
        posted_date=A_DAY_IN_NOVEMBER,
        category_id=category_id,
        excluded_from_reports=excluded,
        deleted_at=NOW if deleted else None,
    )


def the_figure(totals: MonthlyTotals, name: str) -> Money:
    """One category's figure, found by name, which is what a scenario asserts a number against."""
    for one in totals.categories:
        if one.name == name:
            return one.amount
    raise AssertionError(f"the answer names no category {name!r}")


@pytest.mark.anyio
async def test_CAT_S26_a_split_is_counted_by_its_parts(database: TestDatabase) -> None:
    """`CAT-S26`, `CAT-R29`: -9500 for Groceries and -1000 for Dining, in minor units.

    Three transactions, one of them split into two parts (`ACC-R31`). The two whole rows are counted
    once each and the split is counted by its parts, so the answer is -9500 and -1000 — and the
    split is one of the three transactions the figure covers, because it is one transaction.
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    dining = await the_category(database, DINING)
    checking = await an_account(database, sam, name=CHECKING)
    await a_row(database, checking, amount_minor=-5000, category_id=groceries)
    await a_row(database, checking, amount_minor=-2500, category_id=groceries)
    await accounts_support.add_split_transaction(
        database,
        household_id=sam.household_id,
        account_id=checking,
        amount_minor=-3000,
        parts=[(groceries, -2000), (dining, -1000)],
    )

    async with categories.acts_on(database) as acts:
        totals = await acts.read_totals(viewer=sam, month=NOVEMBER)

    assert the_figure(totals, GROCERIES).minor_units == -9500
    assert the_figure(totals, DINING).minor_units == -1000
    assert totals.counted == 3
    assert totals.spending == Money.from_minor(-10500)
    assert totals.uncategorized.amount.is_zero
    assert totals.uncategorized.counted == 0


@pytest.mark.anyio
async def test_CAT_S27_a_transfer_and_a_row_out_of_reports_are_in_no_figure(
    database: TestDatabase,
) -> None:
    """`CAT-S27`, `CAT-R30`: the transfer pair, the flagged row and a deleted row are in no figure.

    The one ordinary row of -1000 is what the figure is; the two halves of the transfer carry
    categories a rule could have given them, so a figure that counted them would show -6000 for
    Groceries and +5000 of income (`ACC-R28`). The flagged row is in the account's list and in its
    balance and in no figure (`ACC-R23`), and the deleted row is in none of the three (`ACC-R20`).
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    salary = await the_category(database, SALARY)
    checking = await an_account(database, sam, name=CHECKING)
    savings = await an_account(database, sam, name=SAVINGS)
    await a_row(database, checking, amount_minor=-1000, category_id=groceries)
    leaving = await a_row(
        database, checking, amount_minor=-5000, category_id=groceries, description="TRANSFER OUT"
    )
    arriving = await a_row(
        database, savings, amount_minor=5000, category_id=salary, description="TRANSFER IN"
    )
    await accounts_support.link_transfer(
        database, transaction_a_id=leaving, transaction_b_id=arriving
    )
    await a_row(
        database,
        checking,
        amount_minor=-2000,
        category_id=groceries,
        description="OUT OF REPORTS",
        excluded=True,
    )
    await a_row(
        database,
        checking,
        amount_minor=-4000,
        category_id=groceries,
        description="DELETE STILL IN FORCE",
        deleted=True,
    )

    async with categories.acts_on(database) as acts:
        totals = await acts.read_totals(viewer=sam, month=NOVEMBER)

    assert the_figure(totals, GROCERIES) == Money.from_minor(-1000)
    assert totals.spending == Money.from_minor(-1000)
    assert totals.income.is_zero
    assert totals.counted == 1


@pytest.mark.anyio
async def test_CAT_S42_a_funding_of_a_pair_is_in_no_category_figure(
    database: TestDatabase,
) -> None:
    """`CAT-S42`, `CAT-R30` with `ACC-R74`: Dining holds the purchase, Shopping the funding's none.

    The two rows of one pair carry two categories, because a member categorises the purchase and the
    funding keeps whatever the account that paid gave it — so a figure that counted the funding
    would show Shopping -2500 and the month's spending -5000 for money spent once. The scenario's
    three answers are the three assertions: Dining is the purchase, Shopping holds nothing of the
    funding, and the month holds the -2500 once.
    """
    sam = await the_viewer(database)
    dining = await the_category(database, DINING)
    shopping = await the_category(database, SHOPPING)
    wallet = await an_account(database, sam, name=PAYPAL, type=AccountType.WALLET)
    checking = await an_account(database, sam, name=CHECKING)
    purchase = await a_row(database, wallet, amount_minor=-2500, category_id=dining)
    funding = await a_row(
        database,
        checking,
        amount_minor=-2500,
        category_id=shopping,
        description="PAYPAL *INST XFER",
    )
    await accounts_support.link_paid_through(
        database, purchase_transaction_id=purchase, funding_transaction_id=funding
    )

    async with categories.acts_on(database) as acts:
        totals = await acts.read_totals(viewer=sam, month=NOVEMBER)

    assert the_figure(totals, DINING) == Money.from_minor(-2500)
    assert the_figure(totals, SHOPPING).is_zero
    assert totals.spending == Money.from_minor(-2500)
    assert totals.counted == 1


@pytest.mark.anyio
async def test_CAT_S28_a_refund_reduces_spending_rather_than_counting_as_income(
    database: TestDatabase,
) -> None:
    """`CAT-S28`, `CAT-R31`: -2500 for Shopping, and the refund does not touch income."""
    sam = await the_viewer(database)
    shopping = await the_category(database, SHOPPING)
    salary = await the_category(database, SALARY)
    checking = await an_account(database, sam, name=CHECKING)
    await a_row(database, checking, amount_minor=-4000, category_id=shopping, description="A SHOP")
    await a_row(database, checking, amount_minor=1500, category_id=shopping, description="A REFUND")
    await a_row(database, checking, amount_minor=100000, category_id=salary, description="SALARY")

    async with categories.acts_on(database) as acts:
        totals = await acts.read_totals(viewer=sam, month=NOVEMBER)

    assert the_figure(totals, SHOPPING) == Money.from_minor(-2500)
    assert totals.spending == Money.from_minor(-2500)
    # The refund is a positive amount in an expense category: it lowers what Shopping spent, and the
    # month's income is its income categories' own rather than the two sides netted (`CAT-R31`).
    assert totals.income == Money.from_minor(100000)
    assert totals.counted == 3


@pytest.mark.anyio
async def test_CAT_S29_the_answer_names_its_month_zone_count_and_uncategorized_spending(
    database: TestDatabase,
) -> None:
    """`CAT-S29`, `CAT-R32` to `CAT-R33`: five rows no category holds, each named for what it is.

    The answer says which month it is about, which zone that month was measured in (`SPD-R06`), how
    many transactions it covers, and what the uncategorized money came to — on its own, so an
    incomplete categorisation is visible rather than folded into a category (`SPD-R25`).
    """
    sam = await the_viewer(database)
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam, name=CHECKING)
    for amount in (-1000, -2000, -3000, -4000, -5000):
        await a_row(database, checking, amount_minor=amount, description="NO RULE MATCHED THIS")
    await a_row(database, checking, amount_minor=-1200, category_id=groceries)

    async with categories.acts_on(database) as acts:
        totals = await acts.read_totals(viewer=sam, month=NOVEMBER)

    assert totals.month == NOVEMBER
    assert str(totals.month) == "2026-11"
    assert totals.time_zone == "America/New_York"
    assert totals.counted == 6
    assert totals.uncategorized.amount == Money.from_minor(-15000)
    assert totals.uncategorized.counted == 5
    assert the_figure(totals, GROCERIES) == Money.from_minor(-1200)
    # `CAT-R33`: the five are not a category's, and the month's spending is the categories' own.
    assert totals.spending == Money.from_minor(-1200)


@pytest.mark.anyio
async def test_CAT_S30_the_same_access_reads_the_same_figures(database: TestDatabase) -> None:
    """`CAT-S30`, `CAT-R35`: one figure per category per viewer, over that viewer's own scope.

    Two pairs of members may read the same accounts and each pair reads the same figures: Sam and
    Jordan both read the one shared account (`SPD-R36`), and Alex and Pat both read Alex's private
    card as well — Alex because it is his, Pat because it was granted (`ACC-R11`). Alex's card
    carries spending, so it is in Alex's and Pat's figures and in nobody else's, and Sam's answer
    says nothing about it at all. Sam is the Owner, and an Owner is no exception: what a private
    account that is not his gives him is nothing.
    """
    sam = await the_viewer(database)
    alex = await a_member(database, login_name="alex")
    pat = await a_member(database, login_name="pat")
    jordan = await a_member(database, login_name="jordan", role=Role.VIEWER)
    groceries = await the_category(database, GROCERIES)
    shared = await an_account(database, sam, name=CHECKING)
    await a_row(database, shared, amount_minor=-2500, category_id=groceries)
    alexs_own = await an_account(
        database,
        alex,
        name=ALEXS_OWN,
        owner_member_id=alex.member_id,
        visibility=Visibility.PRIVATE,
    )
    await a_row(database, alexs_own, amount_minor=-1000, category_id=groceries, description="MINE")
    await accounts_support.add_grant(database, account_id=alexs_own, member_id=pat.member_id)

    async with categories.acts_on(database) as acts:
        sam_totals = await acts.read_totals(viewer=sam, month=NOVEMBER)
        jordan_totals = await acts.read_totals(viewer=jordan, month=NOVEMBER)
        alex_totals = await acts.read_totals(viewer=alex, month=NOVEMBER)
        pat_totals = await acts.read_totals(viewer=pat, month=NOVEMBER)

    # Two members who may read the same accounts receive the same figure for every category.
    assert sam_totals.categories == jordan_totals.categories
    assert sam_totals.spending == jordan_totals.spending
    assert alex_totals.categories == pat_totals.categories
    assert alex_totals.spending == pat_totals.spending
    # The private card is Alex's own account, and it is in the figures of the two who may read it.
    assert the_figure(alex_totals, GROCERIES) == Money.from_minor(-3500)
    assert the_figure(pat_totals, GROCERIES) == Money.from_minor(-3500)
    assert the_figure(sam_totals, GROCERIES) == Money.from_minor(-2500)
    assert the_figure(jordan_totals, GROCERIES) == Money.from_minor(-2500)
    assert ALEXS_OWN not in sam_totals.accounts_without_rows


@pytest.mark.anyio
async def test_CAT_R32_the_part_of_the_scope_it_could_not_be_made_of_is_named(
    database: TestDatabase,
) -> None:
    """`CAT-R32`, `CAT-R35`: a linked account with no rows is named, for its readers only.

    A linked account the viewer may read that holds no live transaction is a part of the month the
    figure cannot speak for: nothing of it has been read, and a sync that has never succeeded is not
    the same fact as a month without spending (`SPD-R25`). A hand-made account with nothing in it
    holds exactly what a member entered, so it is not named; and an account the viewer may not read
    is not mentioned at all, not even as a part that is missing (`ACC-R11`, `CAT-R35`).
    """
    sam = await the_viewer(database)
    jordan = await a_member(database, login_name="jordan", role=Role.VIEWER)
    groceries = await the_category(database, GROCERIES)
    checking = await an_account(database, sam, name=CHECKING)
    await a_row(database, checking, amount_minor=-1000, category_id=groceries)
    await an_account(database, sam, name=HAND_MADE)
    await an_account(database, sam, name=SAVINGS, connection_id=accounts_support.new_id())
    await an_account(database, sam, name=BROKERAGE, connection_id=accounts_support.new_id())
    await an_account(
        database,
        jordan,
        name=JORDANS_OWN,
        owner_member_id=jordan.member_id,
        visibility=Visibility.PRIVATE,
        connection_id=accounts_support.new_id(),
    )

    async with categories.acts_on(database) as acts:
        sam_totals = await acts.read_totals(viewer=sam, month=NOVEMBER)
        jordan_totals = await acts.read_totals(viewer=jordan, month=NOVEMBER)

    # The household's own order, so a figure read twice names the same parts in the same order.
    assert sam_totals.accounts_without_rows == (BROKERAGE, SAVINGS)
    assert HAND_MADE not in sam_totals.accounts_without_rows
    assert JORDANS_OWN not in sam_totals.accounts_without_rows
    assert jordan_totals.accounts_without_rows == (BROKERAGE, JORDANS_OWN, SAVINGS)
    assert HAND_MADE not in jordan_totals.accounts_without_rows
