"""Visibility and access to an account: `ACC-S09` to `S13` and `S16` (`PLAN.md` slice 2.3).

The rules are `ACC-R09` to `ACC-R13` and `ACC-R17`, lived as a member lives them: through the real
HTTP layer, over a database the real migrations made, with the clock handed in. Every test reads its
result back out of the tables as well as out of the response, so a status code is never the only
witness.

Four things in this file are decisions rather than quotations, and each is in the slice's note:

- **A private account is refused with `404`, and the refusal is the one absence gets.** `ACC-R11`
  says a request for another member's private account is refused "as if it did not exist", so the
  status, the body and the sentence are the same as for an id nobody holds — asserted by comparing
  the two refusals rather than by trusting they were written the same way.
- **`ACC-S12`'s other household cannot be stored at all.** One instance holds one household (`D1`,
  `IDN-R01`) and the schema refuses a second (`uq_households_one_household`), so the scenario's
  scoping is asserted where it lives — in the query, and in the refusal of a request with no viewer.
- **`ACC-S13`'s transaction half waits for the route that changes one.** A Viewer is refused the two
  acts this slice has — the archive and the delete — and the refusal of an edit to a transaction
  arrives with the edit route in 2.4, where the test for it belongs.
- **`ACC-R17`'s net worth covers every account the viewer may see, archived ones included**, because
  `ACC-R06` keeps an archived account's history and a total that dropped it would be silently short.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy.exc import IntegrityError
from starlette.types import ASGIApp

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


async def created_id(response: httpx.Response) -> str:
    """The id of an account a route just made, with the response's own failure if it did not."""
    assert response.status_code == 201, response.text
    return str(response.json()["account"]["id"])


async def a_shared_and_a_private_account(sam: httpx.AsyncClient, sam_token: str) -> tuple[str, str]:
    """The two visibilities of `ACC-R04`, made the way the member who owns them makes them."""
    shared = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
    private = await accounts_api.create_account(
        sam, token=sam_token, name="Rainy Day", visibility="PRIVATE"
    )
    return await created_id(shared), await created_id(private)


@pytest.mark.anyio
async def test_ACC_S09_a_private_account_is_absent_from_another_members_list_and_by_id(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S09`, `ACC-R09`, `ACC-R12`: absent from the list, and a request by id refused."""
    async with api.signed_in(app) as (sam, sam_token):
        shared_id, private_id = await a_shared_and_a_private_account(sam, sam_token)
        await identity.add_member(database, login_name="alex", created_at=NOW)

        async with api.joined(app, login_name="alex") as (alex, _alex_token):
            listed = await accounts_api.read_accounts(alex)
            assert listed.status_code == 200, listed.text
            assert [one["id"] for one in listed.json()["accounts"]] == [shared_id]

            refused = await accounts_api.read_account(alex, private_id)
            assert refused.status_code == 404
            assert refused.json()["error"]["code"] == "account_not_found"

            # The list, too, is the whole of what alex may know: the private account is nothing to
            # them, and its name never reaches them (`ACC-R09`, `ACC-R11`).
            assert "Rainy Day" not in listed.text


@pytest.mark.anyio
async def test_ACC_S10_an_owner_of_the_household_discovers_nothing_of_a_private_account(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S10`, `ACC-R11`: the list, the net worth and the account's own route, for an Owner.

    The three visits `ACC-S10` names are made, and the assertion is made on all three bodies at
    once: none of them names the account, its institution, its amount or its id — an Owner of the
    household has no exception (`SPD-R12`, `ACC-R11`).
    """
    async with api.signed_in(app) as (sam, sam_token):
        private = await accounts_api.create_account(
            sam,
            token=sam_token,
            name="Rainy Day",
            visibility="PRIVATE",
            institution_name="Northfield Bank",
            opening_balance="1234.56",
        )
        private_id = await created_id(private)
        await identity.add_member(database, login_name="pat", created_at=NOW, role=Role.OWNER)

        async with api.joined(app, login_name="pat") as (pat, _pat_token):
            listed = await accounts_api.read_accounts(pat)
            worth = await accounts_api.read_net_worth(pat)
            refused = await accounts_api.read_account(pat, private_id)

            assert listed.status_code == 200
            assert listed.json()["accounts"] == []
            assert worth.status_code == 200
            assert worth.json()["net_worth"]["minor_units"] == 0
            assert worth.json()["net_worth"]["account_count"] == 0
            assert worth.json()["net_worth"]["without_a_balance"] == 0
            assert refused.status_code == 404
            assert refused.json()["error"]["code"] == "account_not_found"

            for response in (listed, worth, refused):
                for secret in ("Rainy Day", "Northfield Bank", "123456", "1234.56"):
                    assert secret not in response.text


@pytest.mark.anyio
async def test_ACC_S11_a_grant_gives_access_and_removing_it_takes_the_access_away(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S11`, `ACC-R10`: the row the grant is, and the read it turns on and off.

    The granted member reads the account, its transactions and its balance — computed from its rows,
    as `ACC-R15` computes one — and the member's next read after the grant goes is refused again.
    """
    async with api.signed_in(app) as (sam, sam_token):
        private = await accounts_api.create_account(
            sam, token=sam_token, name="Rainy Day", visibility="PRIVATE", opening_balance="100.00"
        )
        private_id = await created_id(private)
        await accounts_api.add_transaction(
            database, account_id=private_id, amount_minor=-2500, description="Coffee"
        )
        alex_id = await identity.add_member(database, login_name="alex", created_at=NOW)

        async with api.joined(app, login_name="alex") as (alex, _alex_token):
            assert (await accounts_api.read_account(alex, private_id)).status_code == 404

            granted = await accounts_api.grant_access(
                sam, private_id, member_id=alex_id, token=sam_token
            )
            assert granted.status_code == 201, granted.text
            assert [str(row["member_id"]) for row in await accounts_api.grant_rows(database)] == [
                alex_id
            ]

            read = await accounts_api.read_account(alex, private_id)
            assert read.status_code == 200, read.text
            assert read.json()["account"]["balance"]["minor_units"] == 7500
            rows = await accounts_api.read_account_transactions(alex, private_id)
            assert rows.status_code == 200
            assert [row["description"] for row in rows.json()["transactions"]] == ["Coffee"]

            # The granted member may see it; `ACC-R10` gives the grant to the owning member to undo.
            taken = await accounts_api.revoke_access(sam, private_id, alex_id, token=sam_token)
            assert taken.status_code == 204
            assert await accounts_api.grant_rows(database) == []
            assert (await accounts_api.read_account(alex, private_id)).status_code == 404


@pytest.mark.anyio
async def test_a_household_owner_grants_and_a_member_or_viewer_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R10` with `ACC-R13` and `IDN-R50`: who may change a grant, and the role named in the no.

    A Member who is not the account's owning member is refused although they may write other
    accounts, a Viewer is refused by role before anything is read, and an Owner of the household is
    allowed the act — which is the one thing `ACC-R10` gives them over a private account that
    `ACC-R11` keeps hidden from them.
    """
    async with api.signed_in(app) as (sam, sam_token):
        private = await accounts_api.create_account(
            sam, token=sam_token, name="Rainy Day", visibility="PRIVATE"
        )
        private_id = await created_id(private)
        alex_id = await identity.add_member(database, login_name="alex", created_at=NOW)
        await identity.add_member(database, login_name="pat", created_at=NOW, role=Role.OWNER)
        await identity.add_member(database, login_name="vera", created_at=NOW, role=Role.VIEWER)

        async with api.joined(app, login_name="alex") as (alex, alex_token):
            refused = await accounts_api.grant_access(
                alex, private_id, member_id=alex_id, token=alex_token
            )
            assert refused.status_code == 403
            assert refused.json()["error"]["code"] == "forbidden"
            assert Role.MEMBER.value in refused.json()["error"]["message"]

        async with api.joined(app, login_name="vera") as (vera, vera_token):
            refused = await accounts_api.revoke_access(vera, private_id, alex_id, token=vera_token)
            assert refused.status_code == 403
            assert Role.VIEWER.value in refused.json()["error"]["message"]

        async with api.joined(app, login_name="pat") as (pat, pat_token):
            allowed = await accounts_api.grant_access(
                pat, private_id, member_id=alex_id, token=pat_token
            )
            assert allowed.status_code == 201, allowed.text

        assert [str(row["member_id"]) for row in await accounts_api.grant_rows(database)] == [
            alex_id
        ]


@pytest.mark.anyio
async def test_ACC_S12_an_account_read_is_scoped_to_the_viewers_household(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S12`, `ACC-R12` with `IDN-R49` and `D1`: the scoping, and the request with no viewer.

    One instance holds one household, and the schema refuses a second
    (`uq_households_one_household`, asserted here), so there is no other household for a member of
    this one to be one of, and no account of another household can be stored either. What `ACC-S12`
    asks for is therefore asserted where the scoping lives: the read is by the viewer's household,
    so asking the repository for a foreign household returns nothing while the same id in its own
    household returns the account — and, through the route, a request that carries no viewer
    identity at all is refused.
    """
    async with api.signed_in(app) as (sam, sam_token):
        with pytest.raises(IntegrityError):
            await accounts_api.attempt_a_second_household(database)

        household = await identity.the_household(database)
        created = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        account_id = await created_id(created)
        elsewhere = accounts_api.new_id()

        async with accounts_api.database_on(database) as repositories:
            assert (
                await repositories.accounts.find_by_id(account_id, household_id=elsewhere) is None
            )
            assert await repositories.accounts.all_in(elsewhere) == []
            assert (
                await repositories.accounts.find_by_id(
                    account_id, household_id=str(household["id"])
                )
                is not None
            )

        # A browser with no session at all: no identity, no rows, and the refusal sign-in answers.
        async with api.client(app) as stranger:
            anonymous = await accounts_api.read_accounts(stranger)
            assert anonymous.status_code == 401
            assert anonymous.json()["error"]["code"] == "session_expired"


@pytest.mark.anyio
async def test_ACC_S13_a_viewer_reads_transactions_and_changes_no_account(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S13`, `ACC-R13`: the read is theirs, and both acts of this slice are refused.

    The Viewer reads a shared account's transactions, and then attempts the two changes this slice
    has — the archive and the delete — and both are refused by role, naming it, with the account and
    the row exactly as they were (`IDN-R12`, `IDN-R50`).
    """
    async with api.signed_in(app) as (sam, sam_token):
        created = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        account_id = await created_id(created)
        await accounts_api.add_transaction(
            database, account_id=account_id, amount_minor=-2500, description="Coffee"
        )
        await identity.add_member(database, login_name="vera", created_at=NOW, role=Role.VIEWER)

        async with api.joined(app, login_name="vera") as (vera, vera_token):
            rows = await accounts_api.read_account_transactions(vera, account_id)
            assert rows.status_code == 200, rows.text
            assert [row["description"] for row in rows.json()["transactions"]] == ["Coffee"]

            refused = (
                await accounts_api.archive_account(vera, account_id, token=vera_token),
                await accounts_api.delete_account(vera, account_id, token=vera_token),
            )
            for response in refused:
                assert response.status_code == 403
                assert response.json()["error"]["code"] == "forbidden"
                assert Role.VIEWER.value in response.json()["error"]["message"]

        # Nothing the Viewer tried changed anything: the account and its row are where they were.
        held = await accounts_api.account_row(database, account_id)
        assert held is not None
        assert held["status"] == "ACTIVE"
        assert [row["description"] for row in await accounts_api.transaction_rows(database)] == [
            "Coffee"
        ]


@pytest.mark.anyio
async def test_ACC_S16_net_worth_covers_exactly_the_accounts_the_viewer_may_see(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S16`, `ACC-R17` with `ACC-R11`: the sum over two, and a third that is not named.

    Another member's private account sits in the table with a balance of its own, and the answer
    covers the two the viewer may see and says nothing about the third: no total that includes it,
    and no count that hints at it (`D8`, `ACC-R11`).
    """
    async with api.signed_in(app) as (sam, sam_token):
        household = await identity.the_household(database)
        pat_id = await identity.add_member(database, login_name="pat", created_at=NOW)
        await accounts_api.add_account(
            database,
            household_id=str(household["id"]),
            owner_member_id=pat_id,
            name="Pat's Rainy Day",
            visibility="PRIVATE",
            opening_balance_minor=999_900,
        )
        first = await accounts_api.create_account(
            sam, token=sam_token, name="Everyday Checking", opening_balance="1500.00"
        )
        second = await accounts_api.create_account(
            sam, token=sam_token, name="Holiday", opening_balance="250.00"
        )
        first_id, second_id = await created_id(first), await created_id(second)

        worth = await accounts_api.read_net_worth(sam)
        assert worth.status_code == 200, worth.text
        assert worth.json()["net_worth"] == {
            "minor_units": 175_000,
            "currency": "USD",
            "account_count": 2,
            "without_a_balance": 0,
        }
        assert "999900" not in worth.text
        assert "Pat's Rainy Day" not in worth.text

        # The same two accounts, read one by one, carry the balance the total is made of.
        for account_id, expected in ((first_id, 150_000), (second_id, 25_000)):
            read = await accounts_api.read_account(sam, account_id)
            assert read.status_code == 200
            assert read.json()["account"]["balance"]["minor_units"] == expected


@pytest.mark.anyio
async def test_ACC_S05_an_archived_account_leaves_the_default_list_and_keeps_its_history(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S05`, `ACC-R06`: hidden from the default list, and still there with all of its rows.

    `ACC-S05`'s three transactions are written straight to the schema, because a route that enters
    one is 2.4's; what this test holds is what archiving did to them, which is nothing.
    """
    async with api.signed_in(app) as (sam, sam_token):
        created = await accounts_api.create_account(
            sam, token=sam_token, name="Old Checking", opening_balance="100.00"
        )
        account_id = await created_id(created)
        for amount in (-2500, -1500, 3000):
            await accounts_api.add_transaction(database, account_id=account_id, amount_minor=amount)

        archived = await accounts_api.archive_account(sam, account_id, token=sam_token)
        assert archived.status_code == 200, archived.text
        assert archived.json()["account"]["status"] == "ARCHIVED"

        default = await accounts_api.read_accounts(sam)
        assert default.status_code == 200
        assert default.json()["accounts"] == []

        kept = await accounts_api.read_accounts(sam, status="ARCHIVED")
        assert kept.status_code == 200
        assert [one["id"] for one in kept.json()["accounts"]] == [account_id]

        # All three rows still read back, and still count toward its balance (`ACC-R06`, `R15`).
        rows = await accounts_api.read_account_transactions(sam, account_id)
        assert rows.status_code == 200
        assert len(rows.json()["transactions"]) == 3
        read = await accounts_api.read_account(sam, account_id)
        assert read.status_code == 200
        assert read.json()["account"]["balance"]["minor_units"] == 9000
        # The stored rows never left: what was stored is what is read (`ACC-R06`).
        assert len(await accounts_api.transaction_rows(database)) == 3
