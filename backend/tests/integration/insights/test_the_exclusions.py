"""`INS-S24`: the read's exclusions, over the real rows a run reads (`INS-R21`, slice 7.4h).

`INS-R21` names four kinds of row no rule may raise a finding about: a transaction a member marked
"leave out of reports", a transfer, a skipped occurrence and a paused bill. Each is proved where the
read leaves it out — `tests/integration/insights/test_sifted_transactions.py` for the accounts rows
and `tests/integration/bills/test_insights.py` for the bills — and this file is the scenario that
names two of them together, at the level it speaks of: a candidate whose transactions are marked
"leave out of reports" and a bill whose occurrence is skipped, "WHEN the engine runs, THEN neither
produces an insight".

**Both halves are arranged twice, and that is what gives the file its teeth.** A run that finds
nothing proves nothing about an exclusion unless the same shape beside it finds something, so each
excluded thing has a sibling differing from it in that one fact and nothing else: a second detected
candidate whose group's rows are unflagged, and a second bill with the same dates, the same two
payments and the same two hand ties, whose finding-bearing date is not skipped. The engine's answer
then holds exactly the two findings the siblings earn — one `BILL_EARLIER_OR_EXTRA` and one
`NEW_REPEATING_CHARGE` — and nothing in it names a row of either excluded thing.

**The two payments are tied to a bill's dates by hand because the bill expects another amount.**
`BIL-R22` finds a payment near one of a bill's dates inside the room `BIL-R23` allows, and a row
outside that room is one a member ties by hand or not at all (`BIL-R26`) — so these rows are `25.00`
against a bill expecting `30.00`, and each tie records the difference as a price change, which is a
fall and so no `PRICE_INCREASED`. What the two payments converge in is the window of the bill's
first date (`BIL-R18`: two days either side of a weekly bill's date), and skipping that date is what
takes the window — and the finding — away. That is what `INS-R21` means by a skipped occurrence, and
the two bills differ in nothing else.

**Everything is the application's own.** The household is set up through setup, the account and its
rows through the accounts area's routes, the two proposals through the bills area's own detection,
the bills, the two ties and the skip through the bills area's routes, and the engine through
`POST /api/insights/run` (`INS-R09`'s on-demand moment). What is read back is the list a member
reads (`INS-R27`), so the silence this file is about is the silence of that answer.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from tests.support import accounts as accounts_api
from tests.support import api, identity, insights
from tests.support import bills as bills_api
from tests.support import categories as categories_api
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

#: `SPD-R05`: the instant these tests call now, which is the 16th of December where this household
#: is — the day `INS-R19`'s sixty days are counted back from.
NOW = datetime(2026, 12, 16, 13, 0, tzinfo=UTC)
#: `INS-R27`: a window wide enough for the findings these tests have.
A_PAGE = 20
#: `INS-R19`: the three rows a detected group is made of, one a month on the fifth.
THE_GROUP_DATES = (date(2026, 9, 5), date(2026, 10, 5), date(2026, 11, 5))
#: `INS-R19`: the merchant whose rows are marked, and what one of them charged.
THE_EXCLUDED_MERCHANT = "NETFLIX INC"
THE_EXCLUDED_MONTHLY = "-19.99"
#: `INS-R19`: the sibling group's merchant, and what one of its rows charged.
THE_SIBLING_MERCHANT = "SPOTIFY AB"
THE_SIBLING_MONTHLY = "-8.99"
#: `BIL-R16`, `BIL-R17`: the cadence both bills keep, and the three dates each is kept to — the
#: first of them being where the two payments converge and the one the excluded bill skips.
A_WEEK = "WEEKLY"
THE_BILL_DATES = (date(2026, 11, 5), date(2026, 11, 12), date(2026, 11, 19))
#: `ACC-R18`, `BIL-R18`: the two days the payments posted on, both inside the first date's window.
THE_PAYMENT_DAYS = (date(2026, 11, 4), date(2026, 11, 6))
#: `BIL-R10`, `BIL-R23`, `BIL-R26`: what each bill expects and what its two payments are — outside
#: the tenth either side of the amount the rule would have tied (`BIL-R22`), so both ties are the
#: member's own and each records the fall as a price change.
A_BILL_EXPECTS = "-30.00"
A_PAYMENT_IS = "-25.00"
#: The two bills and their payments, named the way a member's own rows are.
THE_SIBLING_BILL = "Cleaner"
THE_SIBLING_PAYS = "CLEANPRO"
THE_EXCLUDED_BILL = "Gardener"
THE_EXCLUDED_PAYS = "GARDENPRO"
#: `INS-R18`, `INS-R19`, `INS-R27`: the two findings the siblings earn, in the order the list gives
#: them, which is an `ALERT` before a `WARNING` (`spendle.insights.domain.the_list`).
THE_TWO_RULES = ["BILL_EARLIER_OR_EXTRA", "NEW_REPEATING_CHARGE"]
#: `INS-R17`, `INS-S40`: the three complete months before the current one, read to the same day —
#: the baseline both categories of the pair carry, so the shape is one the rule raises a finding
#: about. `INS-R17` needs a month at least 25 per cent *and* 5000 minor units above it.
THE_BASELINE_DATES = (date(2026, 9, 5), date(2026, 10, 5), date(2026, 11, 5))
#: What one baseline month spent, and what one row of the current month spends: -200.00 against a
#: 10.00-a-month average clears both of the rule's bars by a long way.
A_BASELINE_ROW = "-10.00"
A_ROW_THIS_MONTH = "-200.00"
#: `CAT-R03`: the two categories the two ends of the pair carry — the purchases in one and the
#: fundings in the other, which is how a member categorises them.
THE_PURCHASES_ARE_IN = "Dining"
THE_FUNDINGS_ARE_IN = "Shopping"
#: `INS-R19`, `INS-S40`: the three purchases of the current month, each with its own merchant and
#: its own day, and the three fundings of the account that paid for them.
THE_PURCHASES = (
    ("Coffee Co", date(2026, 12, 3)),
    ("Bookshop", date(2026, 12, 7)),
    ("Cinema", date(2026, 12, 11)),
)
THE_FUNDING_MERCHANT = "PAYPAL *INST XFER"
THE_FUNDING_DATES = (date(2026, 12, 1), date(2026, 12, 5), date(2026, 12, 9))
#: The two baseline rows' merchants, which are the household's own ordinary spending.
A_BISTRO = "THE BISTRO"
THE_MALL = "THE MALL"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, which is the day the rows behind it are counted from."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application, over this file's database and this file's clock (`FCT-R03`)."""
    return api.app_on(database, clock=clock)


async def the_household_id(database: TestDatabase) -> str:
    """`IDN-R01`: the household setup made, which every row a test arranges belongs to."""
    return str((await identity.the_household(database))["id"])


async def an_account(
    client: httpx.AsyncClient,
    *,
    token: str,
    name: str = "Everyday Checking",
    type: str = "CHECKING",
) -> str:
    """`ACC-R05`: a manual account, where the rows a group is made of are written."""
    made = await accounts_api.create_account(client, token=token, name=name, type=type)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def a_group_of_rows(
    client: httpx.AsyncClient, *, token: str, account_id: str, merchant: str, amount: str
) -> list[str]:
    """`ACC-R18`, `INS-R19`: one merchant's three rows, one a month, as a group is made of."""
    made = [
        await accounts_api.create_transaction(
            client,
            token=token,
            account_id=account_id,
            posted_date=when.isoformat(),
            amount=amount,
            description=merchant,
        )
        for when in THE_GROUP_DATES
    ]
    assert [one.status_code for one in made] == [201, 201, 201], [one.text for one in made]
    return [str(one.json()["transaction"]["id"]) for one in made]


async def a_payment(
    client: httpx.AsyncClient, *, token: str, account_id: str, merchant: str, when: date
) -> str:
    """`ACC-R18`, `BIL-R26`: one row a member will tie to one of a bill's dates by hand."""
    made = await accounts_api.create_transaction(
        client,
        token=token,
        account_id=account_id,
        posted_date=when.isoformat(),
        amount=A_PAYMENT_IS,
        description=merchant,
    )
    assert made.status_code == 201, made.text
    return str(made.json()["transaction"]["id"])


async def the_category(database: TestDatabase, name: str) -> str:
    """`CAT-R03`: the id of one of the fourteen categories setup made."""
    for row in await categories_api.category_rows(database):
        if row["name"] == name:
            return str(row["id"])
    raise AssertionError(f"the household holds no category named {name}")


async def a_row_in(
    client: httpx.AsyncClient,
    *,
    token: str,
    account_id: str,
    category_id: str,
    merchant: str,
    amount: str,
    when: date,
) -> str:
    """`ACC-R18`, `CAT-R16`: one manual row, in the category a scenario names."""
    made = await accounts_api.create_transaction(
        client,
        token=token,
        account_id=account_id,
        posted_date=when.isoformat(),
        amount=amount,
        description=merchant,
        category_id=category_id,
    )
    assert made.status_code == 201, made.text
    return str(made.json()["transaction"]["id"])


async def the_two_proposals(database: TestDatabase) -> None:
    """`BIL-R07`, `BIL-R09`: the proposals this area's own detection finds, which is the two groups.

    Detection is run rather than written, so what a member later marks and what the engine later
    reads is a proposal this application made. It makes one for three rows a month and none for the
    payments: their two rows are two days apart, which is no cadence of `BIL-R02`'s.
    """
    async with bills_api.acts_on(database) as acts:
        await acts.run_detection(household_id=await the_household_id(database))
    found = await bills_api.candidate_rows(database)
    assert [row["merchant"] for row in found] == [THE_EXCLUDED_MERCHANT, THE_SIBLING_MERCHANT], (
        found
    )


async def a_weekly_bill(client: httpx.AsyncClient, *, token: str, description: str) -> str:
    """`BIL-R10`, `BIL-R13`: one bill a member adds by hand, which is what its dates follow from."""
    made = await bills_api.add_bill(
        client,
        token=token,
        description=description,
        expected_amount=A_BILL_EXPECTS,
        cadence=A_WEEK,
        next_due_date=THE_BILL_DATES[0].isoformat(),
    )
    assert made.status_code == 201, made.text
    return str(made.json()["bill"]["id"])


async def the_three_dates(database: TestDatabase, *, bill_id: str) -> dict[date, str]:
    """`BIL-R16`, `BIL-R18`: the three dates these tests are about, and the id each row carries.

    A weekly bill is written with a year of dates (`BIL-R16`), and the windows this file turns on
    are the first three — so the rest are dropped the way slice 5.3's own tests arrange a state a
    scenario names, and every id a tie or a skip needs is read back out of the rows that remain.
    """
    await bills_api.keep_only_the_occurrences(
        database, bill_id=bill_id, due_dates=list(THE_BILL_DATES)
    )
    held = await bills_api.occurrence_rows(database, bill_id=bill_id)
    assert [row["due_date"] for row in held] == list(THE_BILL_DATES), held
    return {row["due_date"]: str(row["id"]) for row in held}


async def tied_by_hand(
    client: httpx.AsyncClient, *, token: str, dates: dict[date, str], payments: list[str]
) -> None:
    """`BIL-R26`: two payments tied to a bill's last two dates, which is the member's own act.

    Each row is outside the bill's own room, so `BIL-R22`'s rule could not have tied it, and the
    link records the fall as a price change (`BIL-R34`) — a fall, so `PRICE_INCREASED` has nothing
    to say about it.
    """
    for due_date, payment_id in zip(THE_BILL_DATES[1:], payments, strict=True):
        tied = await bills_api.link_occurrence(
            client, dates[due_date], token=token, transaction_id=payment_id
        )
        assert tied.status_code == 200, tied.text


@pytest.mark.anyio
async def test_INS_S24_flagged_rows_and_a_skipped_date_produce_no_insight(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`INS-S24`, `INS-R21`: the run answers with the siblings' findings and with nothing else.

    The two excluded things are the two the scenario names: a candidate whose transactions are
    marked "leave out of reports", and a bill whose occurrence is skipped. Each stands beside a
    sibling differing from it in that one fact — and the answer is what says the difference was the
    exclusion rather than the shape, because the findings the run holds name every row of the
    siblings' and no row of either excluded thing.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        excluded_rows = await a_group_of_rows(
            sam,
            token=sam_token,
            account_id=account_id,
            merchant=THE_EXCLUDED_MERCHANT,
            amount=THE_EXCLUDED_MONTHLY,
        )
        sibling_rows = await a_group_of_rows(
            sam,
            token=sam_token,
            account_id=account_id,
            merchant=THE_SIBLING_MERCHANT,
            amount=THE_SIBLING_MONTHLY,
        )
        sibling_payments = [
            await a_payment(
                sam, token=sam_token, account_id=account_id, merchant=THE_SIBLING_PAYS, when=when
            )
            for when in THE_PAYMENT_DAYS
        ]
        excluded_payments = [
            await a_payment(
                sam, token=sam_token, account_id=account_id, merchant=THE_EXCLUDED_PAYS, when=when
            )
            for when in THE_PAYMENT_DAYS
        ]
        await the_two_proposals(database)

        # `ACC-R23`: a member's own mark on the three rows of one group, made after the proposal was
        # found — detection groups nothing of a marked row (`BIL-R08`), so the proposal and the mark
        # have this order, and the mark leaves the proposal where it was.
        marked = [
            await accounts_api.edit_transaction(
                sam, row, token=sam_token, excluded_from_reports=True
            )
            for row in excluded_rows
        ]
        assert [one.status_code for one in marked] == [200, 200, 200], [one.text for one in marked]

        sibling_bill = await a_weekly_bill(sam, token=sam_token, description=THE_SIBLING_BILL)
        excluded_bill = await a_weekly_bill(sam, token=sam_token, description=THE_EXCLUDED_BILL)
        sibling_dates = await the_three_dates(database, bill_id=sibling_bill)
        excluded_dates = await the_three_dates(database, bill_id=excluded_bill)
        await tied_by_hand(sam, token=sam_token, dates=sibling_dates, payments=sibling_payments)
        await tied_by_hand(sam, token=sam_token, dates=excluded_dates, payments=excluded_payments)

        # `BIL-R30`: the one act that tells the two bills apart — the excluded one's first date is a
        # date the member has said not to expect or count.
        skipped = await bills_api.skip_occurrence(
            sam, excluded_dates[THE_BILL_DATES[0]], token=sam_token
        )
        assert skipped.status_code == 200, skipped.text

        # `INS-R09`: no request before this one has run the engine, so what the list holds
        # afterwards is what this ask stored.
        asked = await insights.run_the_insights(sam, token=sam_token)
        assert asked.status_code == 204, asked.text
        held = (await insights.read_the_list(sam, limit=A_PAGE)).json()["insights"]

    assert [one["insight"]["rule"] for one in held] == THE_TWO_RULES, held
    named = {row["reference"] for one in held for row in one["insight"]["evidence"]}
    assert named == {*sibling_rows, *sibling_payments}, (
        "the two findings rest on the siblings' rows, and on nothing else"
    )
    assert named.isdisjoint({*excluded_rows, *excluded_payments}), (
        "no finding may name a marked row or a row of the bill whose date was skipped"
    )


@pytest.mark.anyio
async def test_INS_S40_no_rule_raises_a_finding_about_the_fundings_of_a_pair(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`INS-S40`, `INS-R21` with `ACC-R74`: the fundings are in no finding, the purchases are.

    The household's Shopping spending this month is made of the fundings of paid-through pairs and
    its Dining spending of the purchases those fundings paid for — and each category carries three
    complete months behind it, so both are shapes `INS-R17` raises a finding about. The answer holds
    exactly one, and it rests on the purchases: a run that read the fundings would raise a second
    about Shopping and name the rows this test says it must not, which is what gives the silence its
    teeth. The two ends of a pair are two rows of two accounts (`ACC-R72`), so each pair is linked
    through the route rather than written as a link nobody made.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking = await an_account(sam, token=sam_token)
        wallet = await an_account(sam, token=sam_token, name="PayPal", type="WALLET")
        dining = await the_category(database, THE_PURCHASES_ARE_IN)
        shopping = await the_category(database, THE_FUNDINGS_ARE_IN)
        for when in THE_BASELINE_DATES:
            await a_row_in(
                sam,
                token=sam_token,
                account_id=checking,
                category_id=dining,
                merchant=A_BISTRO,
                amount=A_BASELINE_ROW,
                when=when,
            )
            await a_row_in(
                sam,
                token=sam_token,
                account_id=checking,
                category_id=shopping,
                merchant=THE_MALL,
                amount=A_BASELINE_ROW,
                when=when,
            )
        purchases = [
            await a_row_in(
                sam,
                token=sam_token,
                account_id=wallet,
                category_id=dining,
                merchant=merchant,
                amount=A_ROW_THIS_MONTH,
                when=when,
            )
            for merchant, when in THE_PURCHASES
        ]
        fundings = [
            await a_row_in(
                sam,
                token=sam_token,
                account_id=checking,
                category_id=shopping,
                merchant=THE_FUNDING_MERCHANT,
                amount=A_ROW_THIS_MONTH,
                when=when,
            )
            for when in THE_FUNDING_DATES
        ]
        for purchase, funding in zip(purchases, fundings, strict=True):
            linked = await accounts_api.link_as_paid_through(
                sam, token=sam_token, transaction_a_id=purchase, transaction_b_id=funding
            )
            assert linked.status_code == 201, linked.text

        asked = await insights.run_the_insights(sam, token=sam_token)
        assert asked.status_code == 204, asked.text
        held = (await insights.read_the_list(sam, limit=A_PAGE)).json()["insights"]

    assert [one["insight"]["rule"] for one in held] == ["CATEGORY_ABOVE_USUAL"], held
    named = {row["reference"] for one in held for row in one["insight"]["evidence"]}
    assert set(purchases) <= named, "the one finding rests on the purchases"
    assert named.isdisjoint(set(fundings)), "no rule may raise a finding about a funding"
