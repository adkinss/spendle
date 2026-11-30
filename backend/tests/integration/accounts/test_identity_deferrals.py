"""The four identity scenarios this phase was to close: `IDN-S12`, `S42`, `S44` and `S45`.

Phase 1 could not test them, because the data they need is this phase's: `PLAN.md` section 5 lists
them as deferred to `ACC`, and `scripts/check-scenarios.sh ACC IDN` requires them the moment `ACC`
is part of a run. That check is where this file began: run with `ACC IDN` it reported all four as
having no test named after them, which is the gap this file closes.

Each is tested where it can honestly be proved. `IDN-S12` and `S45` are the role's refusals, over
the real HTTP layer, with the body read for money data and the tables read for what was stored.
`S42` is the member a row records and what a reactivation leaves alone. `S44` cannot have two
households to compare — one instance holds one (`D1`, `IDN-R01`) and the schema refuses a second —
so it is asserted where that scoping lives: no other household's row can be stored, and a request
with no viewer identity is refused.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy.exc import IntegrityError
from starlette.types import ASGIApp

from spendle.accounts.adapters import tables as account_tables
from spendle.identity.adapters import tables as identity_tables
from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: A file with one row, for the import a member records a transaction with (`ACC-R48`).
A_FILE = "Date,Description,Amount\n2026-11-20,SQ *HARBOUR CYCLE,-89.00\n"
#: The routes a Viewer may read and the words a refusal names their role with (`IDN-R50`).
VIEWER = "VIEWER"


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


def carries_no_money(response: httpx.Response) -> None:
    """`IDN-S12`, `IDN-S45`: a refusal's body holds no money data. Its own words, nothing else."""
    body = response.text
    for word in ("amount", "minor_units", "balance", "opening_balance"):
        assert word not in body, f"the refusal carries {word}: {body}"


@pytest.mark.anyio
async def test_IDN_S12_a_viewer_creating_a_transaction_is_refused_and_stores_nothing(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S12`: refused by role, no money data in the answer, and no row written."""
    async with api.signed_in(app) as (sam, sam_token):
        made = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        account_id = str(made.json()["account"]["id"])
        await identity.add_member(database, login_name="viv", created_at=NOW, role=Role.VIEWER)

        async with api.joined(app, login_name="viv") as (viv, viv_token):
            refused = await accounts_api.create_transaction(
                viv,
                token=viv_token,
                account_id=account_id,
                amount="-12.34",
                description="A row a Viewer may not enter",
            )
            assert refused.status_code == 403, refused.text
            assert VIEWER in refused.json()["error"]["message"]
            carries_no_money(refused)

        assert await accounts_api.transaction_rows(database) == []


@pytest.mark.anyio
async def test_IDN_S45_every_write_route_of_money_data_refuses_a_viewer(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S45`: a Viewer reads shared data, and every write route refuses them by role.

    The routes are asked one by one rather than sampled, because the scenario is about *every* one
    of them: the account, the transaction, the split, the transfer, the visibility, the grant and
    the import. Each refusal names the role the Viewer holds and carries no money data, and the
    tables are read afterwards to say that nothing of any of it was written.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        account_id = str(account.json()["account"]["id"])
        other = await accounts_api.create_account(sam, token=sam_token, name="Holiday Savings")
        row = await accounts_api.create_transaction(
            sam, token=sam_token, account_id=account_id, description="A row to be refused about"
        )
        transaction_id = str(row.json()["transaction"]["id"])
        member_id = await identity.add_member(
            database, login_name="viv", created_at=NOW, role=Role.VIEWER
        )

        async with api.joined(app, login_name="viv") as (viv, viv_token):
            assert (await accounts_api.read_accounts(viv)).status_code == 200
            assert (await accounts_api.read_account(viv, account_id)).status_code == 200
            assert (await accounts_api.read_transaction(viv, transaction_id)).status_code == 200

            refusals = [
                await accounts_api.create_account(viv, token=viv_token, name="No Such Account"),
                await accounts_api.archive_account(viv, account_id, token=viv_token),
                await accounts_api.delete_account(viv, account_id, token=viv_token),
                await accounts_api.change_visibility(
                    viv, account_id, visibility="PRIVATE", token=viv_token
                ),
                await accounts_api.grant_access(
                    viv, account_id, member_id=member_id, token=viv_token
                ),
                await accounts_api.revoke_access(viv, account_id, member_id, token=viv_token),
                await accounts_api.create_transaction(
                    viv, token=viv_token, account_id=account_id, description="Refused"
                ),
                await accounts_api.edit_transaction(
                    viv, transaction_id, token=viv_token, note="Refused"
                ),
                await accounts_api.delete_transaction(viv, transaction_id, token=viv_token),
                await accounts_api.restore_transaction(viv, transaction_id, token=viv_token),
                await accounts_api.remove_splits(viv, transaction_id, token=viv_token),
                await accounts_api.link_transactions(
                    viv,
                    token=viv_token,
                    transaction_a_id=transaction_id,
                    transaction_b_id=transaction_id,
                ),
                await accounts_api.dismiss_transfer_suggestion(
                    viv,
                    token=viv_token,
                    transaction_a_id=transaction_id,
                    transaction_b_id=transaction_id,
                ),
                await accounts_api.remove_transfer_link(
                    viv, accounts_api.new_id(), token=viv_token
                ),
                await accounts_api.import_csv(
                    viv,
                    token=viv_token,
                    account_id=account_id,
                    content=accounts_api.a_csv("2026-11-21,From a file,-1.00"),
                ),
            ]
            for refused in refusals:
                assert refused.status_code == 403, f"{refused.request.url}: {refused.text}"
                assert VIEWER in refused.json()["error"]["message"], refused.text
                carries_no_money(refused)

        # Nothing of it was written: the household still holds the two accounts and the one row, and
        # no grant, link or split of the Viewer's is anywhere.
        assert len(await accounts_api.rows(database, account_tables.accounts)) == 2
        assert len(await accounts_api.transaction_rows(database)) == 1
        assert await accounts_api.grant_rows(database) == []
        assert await accounts_api.transfer_link_rows(database) == []
        assert await accounts_api.split_rows(database) == []
        assert str(other.json()["account"]["id"]) != account_id


@pytest.mark.anyio
async def test_IDN_S42_a_deactivated_members_transactions_survive_their_reactivation(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S42`: the rows a member recorded are unchanged by a deactivation and a reactivation.

    A member who may write imports a file, which is the act that records *which* member recorded a
    row (`ACC-R48`, `SPD-R16`): the owner deactivates them, reactivates them, and the rows are the
    same rows — the same ids, amounts, descriptions and the same member's name on them — and the
    member signs in again with the password and the role they had.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        account_id = str(account.json()["account"]["id"])
        alex_id = await identity.add_member(database, login_name="alex", created_at=NOW)

        async with api.joined(app, login_name="alex") as (alex, alex_token):
            imported = await accounts_api.import_csv(
                alex,
                token=alex_token,
                account_id=account_id,
                content=accounts_api.a_csv("2026-11-20,SQ *HARBOUR CYCLE,-89.00"),
            )
            assert imported.status_code == 201, imported.text

        before = await accounts_api.transaction_rows(database, account_id=account_id)
        assert len(before) == 1
        assert str(before[0]["imported_by_member_id"]) == alex_id

        await sam.post(f"/api/members/{alex_id}/deactivate", headers=api.headers(sam_token))
        await sam.post(f"/api/members/{alex_id}/reactivate", headers=api.headers(sam_token))

        after = await accounts_api.transaction_rows(database, account_id=account_id)
        assert [dict(one) for one in after] == [dict(one) for one in before]

        async with api.joined(app, login_name="alex") as (again, _again_token):
            viewer = await again.get("/api/me")
            assert viewer.status_code == 200, viewer.text
            assert viewer.json()["member"]["id"] == alex_id
            assert viewer.json()["member"]["role"] == "MEMBER"


@pytest.mark.anyio
async def test_IDN_S44_no_row_of_another_household_can_exist_and_no_viewer_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-S44`: no other household's row, and a request with no viewer identity is refused.

    Two households cannot be compared, because one instance holds one (`D1`, `IDN-R01`) and the
    schema refuses a second: the scenario's scoping is therefore asserted where it lives — the
    second household cannot be stored at all — and the other half is asked of every money read,
    which is refused when no viewer identity is behind the request (`IDN-R48`, `ACC-R12`).
    """
    async with api.signed_in(app) as (sam, sam_token):
        account = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        account_id = str(account.json()["account"]["id"])
        row = await accounts_api.create_transaction(
            sam, token=sam_token, account_id=account_id, description="The household's own row"
        )
        transaction_id = str(row.json()["transaction"]["id"])

        with pytest.raises(IntegrityError):
            await accounts_api.attempt_a_second_household(database)

        assert len(await identity.rows(database, identity_tables.households)) == 1

        async with api.client(app) as nobody:
            for asked in (
                accounts_api.read_accounts(nobody),
                accounts_api.read_account(nobody, account_id),
                accounts_api.read_transaction(nobody, transaction_id),
                accounts_api.read_net_worth(nobody),
            ):
                refused = await asked
                assert refused.status_code == 401, refused.text
                assert "session" in refused.json()["error"]["code"]
                carries_no_money(refused)
