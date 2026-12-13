"""The readings that leave the funding out: `ACC-S76`, and the accounts area's own two of them.

`ACC-R74` is one sentence about two readers of the accounts area — the month's figures
(`ACC-R23`, `ACC-R38`) and the list the figures sit beside — and this file is where that sentence
is read through the real HTTP layer over a database the real migrations made. `ACC-S76` is the
scenario: the two rows of a pair stay in their own account's list and balance, and the month's
spending holds the purchase's -2500 once and the funding's not at all.

**The other three readings are proved where each reading lives**, because `ACC-R74` widens a rule
each area already had rather than adding one: the category totals and the insights rules read
`counted_in_figures` (`CAT-S42` in `tests/integration/categories/test_monthly_totals.py`, and
`INS-S40` in `tests/integration/insights/test_the_exclusions.py`, with the read itself in
`test_sifted_transactions.py`), while detection and the forecast's pay schedule read the flag
`spendle.shared.domain.recurrence` carries (`BIL-S40` in `tests/integration/bills/test_detection.py`
and `FCT-S39` in `tests/integration/forecast/test_actual.py`). A test of this file alone would prove
the accounts area's two readers and not that each of the others follows the rule.

**Both readings here are the same `counted_in_figures`**, which is the point of the file: the month
the dashboard reads (`GET /api/months/{month}`) and the totals the transaction list carries
(`GET /api/transactions`) are one answer about which rows a figure is made of, so a funding that was
left out of one and counted in the other would be a disagreement a member could see (`SPD-R36`).
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from tests.support import accounts as accounts_api
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: `ACC-S76`'s two days: the purchase in the wallet on the fourth, the funding on the second.
BOUGHT_ON = date(2026, 11, 4)
FUNDED_ON = date(2026, 11, 2)
#: `ACC-S76`'s amount, which both rows carry with the same sign (`ACC-R72`).
A_PURCHASE = -2500
THE_MONTH = "2026-11"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, which is inside the month they read."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database, clock=clock)


async def an_account(
    client: httpx.AsyncClient, *, token: str | None, name: str, type: str = "CHECKING"
) -> str:
    """A manual account made through the route, by its id (`ACC-S01`)."""
    made = await accounts_api.create_account(client, token=token, name=name, type=type)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def a_linked_pair(
    database: TestDatabase, client: httpx.AsyncClient, token: str | None
) -> tuple[str, str, str, str]:
    """`ACC-S76`'s stage and its two rows: the wallet, the account that funds it, and the pair.

    The purchase is in the wallet and the funding in the account that paid, which is the one shape
    `ACC-R72` links — and the rows are written straight to the schema, because what this file reads
    is which of them a figure is made of rather than how a row arrives.
    """
    wallet = await an_account(client, token=token, name="PayPal", type="WALLET")
    checking = await an_account(client, token=token, name="Everyday Checking")
    purchase = await accounts_api.add_transaction(
        database,
        account_id=wallet,
        amount_minor=A_PURCHASE,
        description="Coffee Co",
        posted_date=BOUGHT_ON,
    )
    funding = await accounts_api.add_transaction(
        database,
        account_id=checking,
        amount_minor=A_PURCHASE,
        description="PAYPAL *INST XFER",
        posted_date=FUNDED_ON,
    )
    linked = await accounts_api.link_as_paid_through(
        client, token=token, transaction_a_id=purchase, transaction_b_id=funding
    )
    assert linked.status_code == 201, linked.text
    return wallet, checking, purchase, funding


@pytest.mark.anyio
async def test_ACC_S76_both_rows_stay_in_their_lists_and_the_month_counts_the_purchase_once(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S76`, `ACC-R74`: the two lists, the two balances, and the month's figure.

    The pair is linked and nothing moves: the wallet's list holds the purchase and the checking
    account's holds the funding, each balance is short by the 2500 once, and the month's spending is
    the -2500 once as well — `counted` says one row made the figure, and the one is the wallet's,
    which is what "the purchase counts once" means. Which category that -2500 sits in is read where
    the categories are (`CAT-S42`).
    """
    async with api.signed_in(app) as (sam, sam_token):
        wallet, checking, purchase, funding = await a_linked_pair(database, sam, sam_token)

        wallet_rows = (await accounts_api.read_account_transactions(sam, wallet)).json()
        checking_rows = (await accounts_api.read_account_transactions(sam, checking)).json()
        wallet_balance = (await accounts_api.read_account(sam, wallet)).json()["account"]["balance"]
        checking_balance = (await accounts_api.read_account(sam, checking)).json()["account"][
            "balance"
        ]
        month = (await accounts_api.read_month(sam, THE_MONTH)).json()["month"]

    assert [one["id"] for one in wallet_rows["transactions"]] == [purchase]
    assert [one["id"] for one in checking_rows["transactions"]] == [funding]
    assert wallet_balance["minor_units"] == A_PURCHASE
    assert checking_balance["minor_units"] == A_PURCHASE
    assert month["month"] == THE_MONTH
    assert month["spending_minor"] == A_PURCHASE
    assert month["income_minor"] == 0
    assert month["counted"] == 1


@pytest.mark.anyio
async def test_ACC_R74_the_lists_own_totals_leave_the_funding_out_too(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R74`, `ACC-R38`: the list holds both rows and its totals hold one of them.

    The two halves of `ACC-R74` are in one answer here: the funding is a row of the list, because
    the requirement keeps it in its account's list and balance, and it is in no figure, which is
    what the list's own totals row says — one row counted and the purchase's -2500. The dashboard's
    figure is read beside it and compared figure for figure, because the two are one reading
    (`SPD-R36`): a funding counted in one and left out of the other would be a disagreement a member
    could see.
    """
    async with api.signed_in(app) as (sam, sam_token):
        _wallet, _checking, purchase, funding = await a_linked_pair(database, sam, sam_token)

        listed = (await accounts_api.read_transaction_list(sam, month=THE_MONTH)).json()
        month = (await accounts_api.read_month(sam, THE_MONTH)).json()["month"]

    assert [one["id"] for one in listed["transactions"]] == [purchase, funding]
    assert listed["total_count"] == 2
    assert listed["month"]["spending_minor"] == month["spending_minor"] == A_PURCHASE
    assert listed["month"]["counted"] == month["counted"] == 1
