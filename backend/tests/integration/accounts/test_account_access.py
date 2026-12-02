"""The three things the accounts screens of slice 2.11 need that phase 2's routes did not answer.

The approved `docs/mocks/phase-02-accounts/account.html` draws a panel that changes an account's
visibility, a table of the members it is open to, and a row a member may open; the edit form of
`add-transaction.html` and the split editor of `split.html` both open *one* row. `ACC-R04` is the
visibility change — slice 2.3's note records that the rule stays the one `check_visibility_change`
carries and that the control and the route arrive here — and `ACC-R10` is the grant, which nothing
could list, so a member could be given access and never taken off it. `ACC-R20`'s edit and split
acts already address a row by its own id, and reading that row back is the third.

Three routes, then, and nothing else changes: `POST /api/accounts/{id}/visibility`,
`GET /api/accounts/{id}/grants` and `GET /api/transactions/{id}`. Each is scoped the way every
other read of money data is (`ACC-R11`, `ACC-R12`), which is why a request for an account the viewer
may not see gets the same refusal an id nobody holds gets, and each is tested here over the real
HTTP layer and the real schema, with the tables read back as well as the response.

Two decisions the slice makes rather than the spec: **a grant's read is scoped to the account's
readers** rather than to the members who may *change* a grant, because a read hands over nothing
that `ACC-R09` keeps back; and **the one-row read is the row the list gives**, so a screen cannot be
told something about a transaction that the list would not say.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, categories, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)

#: The category a row here carries: a uuid, because `transactions.category_id` is a `uuid` column
#: (`migrations/versions/0004`). The frontend learned the same thing from this slice's RED run.
GROCERIES = "6f7d1f10-0001-4000-8000-000000000001"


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


async def made_id(response: httpx.Response) -> str:
    """The id of the account a route just made, with the response's own failure if it did not."""
    assert response.status_code == 201, response.text
    return str(response.json()["account"]["id"])


@pytest.mark.anyio
async def test_ACC_R04_only_the_owning_member_changes_a_visibility(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R04`: the owner's change is stored, and a Member who does not own it is refused.

    The refusal is `not_account_owner` rather than the role's, because a Member may write accounts
    (`ACC-R13`) and what stops this one is the ownership `ACC-R04` is about. The account is left
    `SHARED` for that half, because an account the owner has hidden is refused to another member as
    absent — which the second half asserts, so the two refusals are seen to be different ones.
    """
    async with api.signed_in(app) as (sam, sam_token):
        created = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        account_id = await made_id(created)

        hidden = await accounts_api.change_visibility(
            sam, account_id, visibility="PRIVATE", token=sam_token
        )
        assert hidden.status_code == 200, hidden.text
        assert hidden.json()["account"]["visibility"] == "PRIVATE"
        held = await accounts_api.account_row(database, account_id)
        assert held is not None
        assert held["visibility"] == "PRIVATE"

        again = await accounts_api.change_visibility(
            sam, account_id, visibility="SHARED", token=sam_token
        )
        assert again.status_code == 200, again.text
        assert again.json()["account"]["visibility"] == "SHARED"

        await identity.add_member(database, login_name="alex", created_at=NOW)
        async with api.joined(app, login_name="alex") as (alex, alex_token):
            refused = await accounts_api.change_visibility(
                alex, account_id, visibility="PRIVATE", token=alex_token
            )
            assert refused.status_code == 409, refused.text
            assert refused.json()["error"]["code"] == "not_account_owner"

    # And the same member, once the owner has hidden the account, cannot reach it well enough to be
    # refused for ownership at all: `ACC-R11` is answered first, as absence.
    async with api.joined(app, login_name="sam") as (sam, sam_token):
        listed = await accounts_api.read_accounts(sam)
        account_id = str(listed.json()["accounts"][0]["id"])
        await accounts_api.change_visibility(sam, account_id, visibility="PRIVATE", token=sam_token)
        async with api.joined(app, login_name="alex") as (alex, alex_token):
            absent = await accounts_api.change_visibility(
                alex, account_id, visibility="SHARED", token=alex_token
            )
            assert absent.status_code == 404, absent.text
            assert absent.json()["error"]["code"] == "account_not_found"


@pytest.mark.anyio
async def test_ACC_R04_an_unknown_visibility_is_refused_naming_its_field(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R04`: an unknown visibility is the domain's refusal, not the framework's body shape."""
    async with api.signed_in(app) as (sam, sam_token):
        created = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        account_id = await made_id(created)

        refused = await accounts_api.change_visibility(
            sam, account_id, visibility="SECRET", token=sam_token
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "unknown_visibility"
        assert refused.json()["error"]["field"] == "visibility"
        held = await accounts_api.account_row(database, account_id)
        assert held is not None
        assert held["visibility"] == "SHARED"


@pytest.mark.anyio
async def test_ACC_R13_a_viewer_is_refused_a_visibility_change(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R13`: a Viewer reads an account and changes none, and the refusal is the role's own."""
    async with api.signed_in(app) as (sam, sam_token):
        created = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        account_id = await made_id(created)
        await identity.add_member(database, login_name="viv", created_at=NOW, role=Role.VIEWER)

        async with api.joined(app, login_name="viv") as (viv, viv_token):
            readable = await accounts_api.read_accounts(viv)
            assert readable.status_code == 200, readable.text
            assert len(readable.json()["accounts"]) == 1

            refused = await accounts_api.change_visibility(
                viv, account_id, visibility="PRIVATE", token=viv_token
            )
            assert refused.status_code == 403, refused.text
            assert refused.json()["error"]["code"] == "forbidden"

        held = await accounts_api.account_row(database, account_id)
        assert held is not None
        assert held["visibility"] == "SHARED"


@pytest.mark.anyio
async def test_ACC_R10_the_grants_of_an_account_are_read_and_one_member_is_taken_off_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R10`: who an account is open to is readable, so a grant can be found and revoked.

    Both halves are asserted: the read answers the one member the account was granted to, the
    revoke empties it, and the member the grant was for can read the grants of an account they may
    see — the read is scoped to the account's readers, which is the slice's decision.
    """
    async with api.signed_in(app) as (sam, sam_token):
        created = await accounts_api.create_account(
            sam, token=sam_token, name="Sam's own savings", visibility="PRIVATE"
        )
        account_id = await made_id(created)
        alex_id = await identity.add_member(database, login_name="alex", created_at=NOW)

        empty = await accounts_api.read_grants(sam, account_id)
        assert empty.status_code == 200, empty.text
        assert empty.json()["grants"] == []

        granted = await accounts_api.grant_access(
            sam, account_id, member_id=alex_id, token=sam_token
        )
        assert granted.status_code == 201, granted.text

        held = await accounts_api.read_grants(sam, account_id)
        assert held.status_code == 200, held.text
        assert held.json()["grants"] == [{"account_id": account_id, "member_id": alex_id}]

        async with api.joined(app, login_name="alex") as (alex, _alex_token):
            as_the_granted = await accounts_api.read_grants(alex, account_id)
            assert as_the_granted.status_code == 200, as_the_granted.text
            assert as_the_granted.json()["grants"] == [
                {"account_id": account_id, "member_id": alex_id}
            ]

        taken_back = await accounts_api.revoke_access(sam, account_id, alex_id, token=sam_token)
        assert taken_back.status_code == 204, taken_back.text
        assert await accounts_api.grant_rows(database) == []

        after = await accounts_api.read_grants(sam, account_id)
        assert after.json()["grants"] == []


@pytest.mark.anyio
async def test_ACC_R10_a_member_who_may_not_read_the_account_is_refused_its_grants(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R11`, `ACC-R12`: the grants of an account nobody may read are refused as absence.

    The refusal is compared with the one an id nobody holds gets rather than trusted to have been
    written the same way: a member must not be able to tell a private account of another member
    from one that does not exist, and a grants read would tell them if it answered differently.
    """
    async with api.signed_in(app) as (sam, sam_token):
        created = await accounts_api.create_account(
            sam, token=sam_token, name="Sam's own savings", visibility="PRIVATE"
        )
        account_id = await made_id(created)
        await identity.add_member(database, login_name="alex", created_at=NOW)

        async with api.joined(app, login_name="alex") as (alex, _alex_token):
            refused = await accounts_api.read_grants(alex, account_id)
            absent = await accounts_api.read_grants(alex, accounts_api.new_id())
            assert refused.status_code == 404, refused.text
            assert refused.status_code == absent.status_code
            assert refused.json() == absent.json()


@pytest.mark.anyio
async def test_ACC_R20_one_row_is_read_back_the_way_the_list_gives_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R20`, `ACC-R22`: the row an edit or a split opens, with the facts the list gives it.

    A row that came from a file is read too, because that is the row `ACC-R21` shows with its date,
    its amount and its description offered as facts rather than as controls: the three it carries,
    and the origin that says why they are not a member's to change.
    """
    async with api.signed_in(app) as (sam, sam_token):
        created = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        account_id = await made_id(created)
        # `0011`: the row below carries a category, and a category id is a real row of the set.
        await categories.label_categories(database, (GROCERIES, "Food Shop"))
        made = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            posted_date="2026-11-20",
            amount="-41.20",
            description="Northfield Coffee Roasters",
            category_id=GROCERIES,
        )
        assert made.status_code == 201, made.text
        transaction_id = str(made.json()["transaction"]["id"])

        read = await accounts_api.read_transaction(sam, transaction_id)
        assert read.status_code == 200, read.text
        row = read.json()["transaction"]
        assert row["id"] == transaction_id
        assert row["account_id"] == account_id
        assert row["posted_date"] == "2026-11-20"
        assert row["amount_minor"] == -4120
        assert row["description"] == "Northfield Coffee Roasters"
        assert row["category_id"] == GROCERIES
        assert row["origin"] == "MANUAL"
        assert row["transfer_link_id"] is None

        imported_id = await accounts_api.add_transaction(
            database,
            account_id=account_id,
            amount_minor=-8900,
            description="SQ *HARBOUR CYCLE",
            origin="IMPORT",
            source_id="202611190001",
        )
        imported = await accounts_api.read_transaction(sam, imported_id)
        assert imported.status_code == 200, imported.text
        assert imported.json()["transaction"]["origin"] == "IMPORT"
        assert imported.json()["transaction"]["source_id"] == "202611190001"


@pytest.mark.anyio
async def test_ACC_R12_a_row_of_an_account_the_viewer_may_not_see_is_refused_as_absent(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R11`, `ACC-R12`: one row is as visible as the account it sits in, and no more."""
    async with api.signed_in(app) as (sam, sam_token):
        created = await accounts_api.create_account(
            sam, token=sam_token, name="Sam's own savings", visibility="PRIVATE"
        )
        account_id = await made_id(created)
        hidden_id = await accounts_api.add_transaction(
            database, account_id=account_id, amount_minor=-1200, description="A private row"
        )
        await identity.add_member(database, login_name="alex", created_at=NOW)

        async with api.joined(app, login_name="alex") as (alex, _alex_token):
            refused = await accounts_api.read_transaction(alex, hidden_id)
            absent = await accounts_api.read_transaction(alex, accounts_api.new_id())
            assert refused.status_code == 404, refused.text
            assert refused.status_code == absent.status_code
            # The two refusals are not the same sentence, and that is the shape every act on a
            # transaction already has: the account behind the row is refused as absent first
            # (`ACC-R11`), and a row nobody holds is the row's own refusal. Neither says whether the
            # row is there, which is what `ACC-R11` asks of a read like this one.
            assert refused.json()["error"]["code"] == "account_not_found"
            assert absent.json()["error"]["code"] == "transaction_not_found"
