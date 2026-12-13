"""Making an account, through the route: `ACC-S01` to `ACC-S04` (`PLAN.md` slice 2.3).

Slice 2.1 tested the record and the rules that make one; this file adds the act as a member makes it
and the two things a slice with a table and a route can say that a pure rule cannot: that a real
create is read back by its id, and that a refused create stored nothing.

The route makes a manual account, and only a manual one: a linked account carries a connection and a
source account id (`ACC-R01`, `ACC-R05`), and both belong to a connection that `003` owns and this
phase has not got. A Member's attempt at a linked account is refused by role in the domain
(`ACC-S04`, named in `tests/unit/accounts/test_accounts.py`), and the route makes the same state
unreachable rather than writing a second rule: its body has no field for a connection.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest
from starlette.types import ASGIApp

from spendle.accounts.adapters import tables
from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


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
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database, clock=clock)


@pytest.mark.anyio
async def test_ACC_S01_a_manual_account_is_made_active_shared_and_owned_by_the_member(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S01`, `ACC-R01` to `ACC-R04`: the row a member's create leaves, read back by its id.

    The amount of `ACC-S01` is the balance of an account with no transactions — its opening balance,
    computed at the instant of the read (`ACC-R15`, `ACC-R16`).
    """
    async with api.signed_in(app) as (sam, sam_token):
        household = await identity.the_household(database)
        sam_id = str((await identity.member_row(database, "sam"))["id"])

        made = await accounts_api.create_account(
            sam,
            token=sam_token,
            name="Everyday Checking",
            type="CHECKING",
            institution_name="Northfield Bank",
        )
        assert made.status_code == 201, made.text
        facts = made.json()["account"]
        assert facts["name"] == "Everyday Checking"
        assert facts["type"] == "CHECKING"
        assert facts["institution_name"] == "Northfield Bank"
        assert facts["status"] == "ACTIVE"
        assert facts["visibility"] == "SHARED"
        assert facts["owner_member_id"] == sam_id
        assert facts["linked"] is False
        assert facts["opening_balance_minor"] == 0
        assert facts["created_at"] == NOW.isoformat()
        assert facts["balance"] == {
            "minor_units": 0,
            "currency": "USD",
            "taken_at": NOW.isoformat(),
            "as_of": None,
            "last_synced_at": None,
        }

        held = await accounts_api.account_row(database, str(facts["id"]))
        assert held is not None
        assert str(held["household_id"]) == str(household["id"])
        assert str(held["owner_member_id"]) == sam_id
        assert held["name_key"] == "everyday checking"

        read = await accounts_api.read_account(sam, str(facts["id"]))
        assert read.status_code == 200
        assert read.json()["account"] == facts


@pytest.mark.anyio
async def test_ACC_S02_a_name_taken_in_another_case_and_a_type_that_is_not_one_of_seven(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S02`, `ACC-R02`, `ACC-R03`: both refused, and neither stored.

    The refused type was `WALLET` until 2026-12-12, when `ACC-R02` gained it as the seventh type
    (`docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, D67); the word here
    moved with it, and any word that is not one of the seven serves.
    """
    async with api.signed_in(app) as (sam, sam_token):
        first = await accounts_api.create_account(sam, token=sam_token, name="Holiday")
        assert first.status_code == 201, first.text

        taken = await accounts_api.create_account(sam, token=sam_token, name=" holiday ")
        assert taken.status_code == 409
        assert taken.json()["error"]["code"] == "duplicate_account_name"
        assert taken.json()["error"]["field"] == "name"

        unknown = await accounts_api.create_account(
            sam, token=sam_token, name="Brokerage", type="BROKERAGE"
        )
        assert unknown.status_code == 422
        assert unknown.json()["error"]["code"] == "unknown_account_type"
        assert unknown.json()["error"]["field"] == "type"

        assert len(await accounts_api.rows(database, tables.accounts)) == 1


@pytest.mark.anyio
async def test_ACC_S75_a_wallet_account_is_made_and_read_back_with_its_type(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S75`, `ACC-R02`: a manual account of type `WALLET` is stored, and its type is read back.

    The type is the seventh `ACC-R02` names, added on 2026-12-12 by
    `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` (D67), and the schema's
    check is what the create has to pass. The balance of -1500 is the opening balance of an account
    with no transactions, and it is not read as money owed: a wallet is not a credit card
    (`spendle.accounts.domain.accounts.AccountType.negative_is_owed`).
    """
    async with api.signed_in(app) as (sam, sam_token):
        made = await accounts_api.create_account(
            sam, token=sam_token, name="PayPal", type="WALLET", opening_balance="-1500.00"
        )
        assert made.status_code == 201, made.text
        facts = made.json()["account"]
        assert facts["type"] == "WALLET"

        read = await accounts_api.read_account(sam, str(facts["id"]))
        assert read.status_code == 200
        assert read.json()["account"]["type"] == "WALLET"
        assert read.json()["account"]["balance"]["minor_units"] == -150000
        assert read.json()["account"]["opening_balance_minor"] == -150000


@pytest.mark.anyio
async def test_ACC_S03_a_viewer_stores_nothing_and_an_active_member_stores_theirs(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S03`, `ACC-R05`, `ACC-R13`: the Member's account is made; the Viewer's request is not.

    The Viewer's refusal is by role, and it comes before the name is read, so what they sent is
    never consulted and nothing of it is stored (`IDN-R50`).
    """
    async with api.signed_in(app) as (_sam, _sam_token):
        alex_id = await identity.add_member(database, login_name="alex", created_at=NOW)
        await identity.add_member(database, login_name="vera", created_at=NOW, role=Role.VIEWER)

        async with api.joined(app, login_name="vera") as (vera, vera_token):
            refused = await accounts_api.create_account(
                vera, token=vera_token, name="Holiday", type="WALLET"
            )
            assert refused.status_code == 403
            assert refused.json()["error"]["code"] == "forbidden"
            assert Role.VIEWER.value in refused.json()["error"]["message"]
            assert await accounts_api.rows(database, tables.accounts) == []

        async with api.joined(app, login_name="alex") as (alex, alex_token):
            made = await accounts_api.create_account(
                alex, token=alex_token, name="Everyday Checking"
            )
            assert made.status_code == 201, made.text
            assert made.json()["account"]["owner_member_id"] == alex_id

        assert len(await accounts_api.rows(database, tables.accounts)) == 1


@pytest.mark.anyio
async def test_an_account_cannot_be_made_linked_through_this_route(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R05` with `003`: the connection a linked account needs is not a field of this request.

    A linked account's connection and source account id belong to a connection, and this phase has
    not got one; the route takes no such field, so the state that would need an Owner's role cannot
    be asked for through it at all.
    """
    async with api.signed_in(app) as (sam, sam_token):
        for extra in (
            {"connection_id": "connection-1", "source_account_id": "src-42"},
            {"linked_to": {"connection_id": "connection-1", "source_account_id": "src-42"}},
        ):
            refused = await accounts_api.create_account(
                sam, token=sam_token, name="Linked", **extra
            )
            assert refused.status_code == 422

        assert await accounts_api.rows(database, tables.accounts) == []


@pytest.mark.anyio
async def test_an_opening_balance_that_is_not_an_amount_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R01` with `SPD-R01`: an amount is minor units, and text that is not one is refused."""
    async with api.signed_in(app) as (sam, sam_token):
        for text in ("not money", "", "12.345.6", "1e3"):
            refused = await accounts_api.create_account(
                sam, token=sam_token, name="Everyday Checking", opening_balance=text
            )
            assert refused.status_code == 422, f"{text!r} was accepted"
            assert refused.json()["error"]["code"] == "invalid_money"

        assert await accounts_api.rows(database, tables.accounts) == []
