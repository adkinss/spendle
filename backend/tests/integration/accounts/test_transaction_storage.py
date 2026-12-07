"""What the storage boundary does with a row a source gave: `ACC-S22`, `S23` and `S24`.

These three are about `ACC-R24`, `ACC-R25` and `ACC-R26` at the place they bite — the write — and
they drive it directly rather than through a route, because the routes that bring rows in are not
here yet: the CSV file and its report are slice 2.8's, and the sync is phase 3's. The store is the
seam all three go through, and it is reached the way the application reaches it, through the
accounts area's own database (`tests/support/accounts.database_on`).

Two spellings of one merchant on one day for one amount are one row (`ACC-R24`); a second sighting
of a source id is not a second row and does not touch the first's origin (`ACC-S24`); and an amount
that comes to zero is refused before anything is built to store (`ACC-R26`). The one assertion that
is a *not* — a day's second coffee of a different price is a row of its own — is here because the
identity of `ACC-R25` is easy to over-apply: it carries the account, the day, the amount and the
merchant, and nothing else.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.errors import ZeroTransactionAmount
from spendle.accounts.domain.transactions import Origin, Transaction, deleted, new_transaction
from spendle.shared.domain.money import Money
from tests.support import accounts as accounts_api
from tests.support import api, identity
from tests.support.database import TestDatabase

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
ONE_MERCHANT = "SQ *COFFEE CO."
ANOTHER_SPELLING = "Sq Coffee Co"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def app(database: TestDatabase) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database)


async def a_place_to_put_rows(database: TestDatabase, app: ASGIApp) -> tuple[str, str]:
    """A household with one manual account in it: the household id, and the account id."""
    async with api.signed_in(app) as (sam, sam_token):
        made = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        assert made.status_code == 201, made.text
    return str((await identity.the_household(database))["id"]), str(made.json()["account"]["id"])


def a_row(
    *,
    household_id: str,
    account_id: str,
    description: str,
    amount_minor: int = -450,
    posted_date: date = date(2026, 11, 20),
    origin: Origin = Origin.IMPORT,
    source_id: str | None = None,
) -> Transaction:
    """A row as a file or a sync hands one over, before anything has stored it."""
    return new_transaction(
        id=accounts_api.new_id(),
        household_id=household_id,
        account_id=account_id,
        posted_date=posted_date,
        amount=Money.from_minor(amount_minor),
        description=description,
        origin=origin,
        now=NOW,
        source_id=source_id,
    )


@pytest.mark.anyio
async def test_ACC_S22_two_spellings_of_one_merchant_are_one_row_and_keep_their_own_description(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S22`, `ACC-R24`, `ACC-R25`: the second is a duplicate, the spellings differ as given."""
    household_id, account_id = await a_place_to_put_rows(database, app)
    first = a_row(household_id=household_id, account_id=account_id, description=ONE_MERCHANT)
    second = a_row(household_id=household_id, account_id=account_id, description=ANOTHER_SPELLING)

    async with accounts_api.database_on(database) as repositories:
        assert await repositories.transactions.store(first) is True
        assert await repositories.transactions.store(second) is False

    stored = await accounts_api.transaction_rows(database, account_id=account_id)
    assert len(stored) == 1, f"{len(stored)} rows of one merchant, not one"
    # `ACC-R24`: the normalization is what the duplicate check compares, never what the row holds.
    assert first.description != second.description
    assert first.fingerprint == second.fingerprint
    assert stored[0]["description"] == ONE_MERCHANT
    assert stored[0]["fingerprint"] == first.fingerprint


@pytest.mark.anyio
async def test_ACC_S24_a_source_id_seen_twice_creates_no_row_and_keeps_the_first_origin(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S24`, `ACC-R25`: a later file that names the same row changes nothing about it."""
    household_id, account_id = await a_place_to_put_rows(database, app)
    from_the_file = a_row(
        household_id=household_id,
        account_id=account_id,
        description="NORTHFIELD ONLINE PMT",
        amount_minor=-12999,
        source_id="fitid-1",
    )
    from_a_later_sync = a_row(
        household_id=household_id,
        account_id=account_id,
        description="NORTHFIELD ONLINE PMT",
        amount_minor=-12999,
        origin=Origin.SYNC,
        source_id="fitid-1",
    )

    async with accounts_api.database_on(database) as repositories:
        assert await repositories.transactions.store(from_the_file) is True
        assert await repositories.transactions.store(from_a_later_sync) is False

    stored = await accounts_api.transaction_rows(database, account_id=account_id)
    assert len(stored) == 1, f"{len(stored)} rows of one source id, not one"
    assert stored[0]["source_id"] == "fitid-1"
    # The row is the first file's, and nothing about it — its origin included — was rewritten.
    assert stored[0]["origin"] == Origin.IMPORT.value
    assert str(stored[0]["id"]) == from_the_file.id


@pytest.mark.anyio
async def test_ACC_R25_a_second_coffee_of_a_different_price_is_a_row_of_its_own(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`SPD-R17` with `ACC-R25`: the identity is four facts, so a new amount is a new row."""
    household_id, account_id = await a_place_to_put_rows(database, app)
    cheap = a_row(household_id=household_id, account_id=account_id, description=ONE_MERCHANT)
    dearer = a_row(
        household_id=household_id,
        account_id=account_id,
        description=ONE_MERCHANT,
        amount_minor=-500,
    )

    async with accounts_api.database_on(database) as repositories:
        assert await repositories.transactions.store(cheap) is True
        assert await repositories.transactions.store(dearer) is True

    assert len(await accounts_api.transaction_rows(database, account_id=account_id)) == 2


@pytest.mark.anyio
async def test_ACC_S23_an_amount_that_comes_to_zero_is_refused_and_nothing_is_stored(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S23`, `ACC-R26`: a row that parses to zero is refused at entry and is never stored.

    The file it arrives in and the report that names it are slice 2.8's; what is refused here is the
    entry itself, before there is a row to store, which is what makes the rejection total rather
    than a row to be cleaned up later.
    """
    household_id, account_id = await a_place_to_put_rows(database, app)

    with pytest.raises(ZeroTransactionAmount) as refused:
        a_row(
            household_id=household_id, account_id=account_id, description="A zero", amount_minor=0
        )

    assert refused.value.code == "zero_transaction_amount"
    assert Money.parse("0.00").minor_units == 0
    assert await accounts_api.transaction_rows(database, account_id=account_id) == []


@pytest.mark.anyio
async def test_ACC_R56_a_deleted_row_still_holds_its_identity_so_store_writes_no_second_row(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R56` with `ACC-R25`: the delete is a mark, so the identity is still held, and no second
    row is written.

    This is the invariant the whole restore rests on, and it holds *because* the two identity
    indexes are unique over the whole table rather than over live rows: a row whose delete is in
    force keeps its `fingerprint` and its `source_id`, so a plain store of that identity is answered
    "no" and the account holds one row, not two. `ACC-R56` restores that row rather than writing a
    new one, and that is what keeps `ACC-R20`'s undo from ever meeting two live rows of one
    fingerprint.
    """
    household_id, account_id = await a_place_to_put_rows(database, app)
    first = a_row(
        household_id=household_id,
        account_id=account_id,
        description=ONE_MERCHANT,
        source_id="fitid-1",
    )
    same_identity = a_row(
        household_id=household_id,
        account_id=account_id,
        description=ANOTHER_SPELLING,
        source_id="fitid-1",
    )

    async with accounts_api.database_on(database) as repositories:
        assert await repositories.transactions.store(first) is True
        # `ACC-R20`: the delete is the mark, and `SPD-R28` the instant it happened.
        await repositories.transactions.save(deleted(first, now=NOW))
        # The identity is still held, so nothing is written — `ACC-R56` is what brings it back.
        assert await repositories.transactions.store(same_identity) is False

    held = await accounts_api.transaction_rows(database, account_id=account_id)
    assert len(held) == 1, f"{len(held)} rows of one identity, not one"
    assert held[0]["id"] == first.id
    assert held[0]["deleted_at"] is not None
