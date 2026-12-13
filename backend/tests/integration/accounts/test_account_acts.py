"""Archiving and deleting an account, and the two things that stop them: `ACC-S06` to `S08`.

The rules are `ACC-R06`, `ACC-R07` and `ACC-R08`, and what these tests hold is all three through the
real HTTP layer over a database the real migrations made. An act is checked twice over: the response
says what happened, and the tables say what is left behind — the account row, the transaction rows,
the link, and the audit record `ACC-R07` asks for.

One thing in this file is a decision rather than a quotation, and it is in the slice's note: a
linked account is refused the delete. `ACC-R07` is written for a manual account, and the spec
settles nothing about a linked one: deleting the row a connection's mapping points at is not a
state this phase should be able to reach (`003` owns the connection).
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest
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


@pytest.mark.anyio
async def test_ACC_S06_deleting_an_account_with_no_transactions_records_the_act(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S06`, `ACC-R07`: the account is gone, and the trail holds one record of the account.

    The record names the account and the member behind the act, and it carries the account's whole
    record — `ACC-R07` asks for that because the row it describes no longer exists to be read.
    """
    async with api.signed_in(app) as (sam, sam_token):
        household = await identity.the_household(database)
        sam_id = str((await identity.member_row(database, "sam"))["id"])
        created = await accounts_api.create_account(
            sam,
            token=sam_token,
            name="Old Checking",
            institution_name="Northfield Bank",
            opening_balance="12.34",
        )
        account_id = str(created.json()["account"]["id"])

        gone = await accounts_api.delete_account(sam, account_id, token=sam_token)
        assert gone.status_code == 204, gone.text
        assert await accounts_api.account_row(database, account_id) is None

        events = await identity.audit_rows(database, "account_deleted")
        assert len(events) == 1, f"{len(events)} records of a deletion, not one"
        record = events[0]
        assert str(record["acting_member_id"]) == sam_id
        assert str(record["household_id"]) == str(household["id"])
        details = record["details"]
        assert details["account_id"] == account_id
        assert details["name"] == "Old Checking"
        assert details["type"] == "CHECKING"
        assert details["institution_name"] == "Northfield Bank"
        assert details["owner_member_id"] == sam_id
        assert details["visibility"] == "SHARED"
        assert details["status"] == "ACTIVE"
        assert details["opening_balance_minor"] == 1234
        assert details["linked"] is False
        assert details["created_at"] == NOW.isoformat()


@pytest.mark.anyio
async def test_ACC_S07_deleting_an_account_with_a_transaction_is_refused_and_changes_nothing(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S07`, `ACC-R06`: refused, unchanged, and no record of a deletion that did not happen."""
    async with api.signed_in(app) as (sam, sam_token):
        created = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        account_id = str(created.json()["account"]["id"])
        await accounts_api.add_transaction(database, account_id=account_id, amount_minor=-2500)

        refused = await accounts_api.delete_account(sam, account_id, token=sam_token)
        assert refused.status_code == 409
        assert refused.json()["error"]["code"] == "account_has_transactions"

        held = await accounts_api.account_row(database, account_id)
        assert held is not None
        assert held["status"] == "ACTIVE"
        assert len(await accounts_api.transaction_rows(database, account_id=account_id)) == 1
        assert await identity.audit_rows(database, "account_deleted") == []


@pytest.mark.anyio
async def test_ACC_S08_a_transfer_link_refuses_both_acts_and_names_the_count(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S08`, `ACC-R08`: neither end is archived or deleted, and one blocking link is named.

    Two accounts joined by one link, and both acts are attempted at both ends: the refusal names the
    count `ACC-R08` asks for, and nothing moves — the accounts, their rows and the link are exactly
    what they were.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking = await accounts_api.create_account(sam, token=sam_token, name="Everyday Checking")
        card = await accounts_api.create_account(sam, token=sam_token, name="Credit Card")
        checking_id = str(checking.json()["account"]["id"])
        card_id = str(card.json()["account"]["id"])
        out = await accounts_api.add_transaction(
            database, account_id=checking_id, amount_minor=-5000, description="Card payment"
        )
        back = await accounts_api.add_transaction(
            database, account_id=card_id, amount_minor=5000, description="Payment received"
        )
        await accounts_api.link_transfer(database, transaction_a_id=out, transaction_b_id=back)
        assert await accounts_api.transfer_link_count(database, checking_id) == 1
        assert await accounts_api.transfer_link_count(database, card_id) == 1

        for account_id in (checking_id, card_id):
            archive_refusal = await accounts_api.archive_account(sam, account_id, token=sam_token)
            delete_refusal = await accounts_api.delete_account(sam, account_id, token=sam_token)
            for refused in (archive_refusal, delete_refusal):
                assert refused.status_code == 409
                assert refused.json()["error"]["code"] == "account_has_transfer_links"
                assert "1" in refused.json()["error"]["message"]

            held = await accounts_api.account_row(database, account_id)
            assert held is not None
            assert held["status"] == "ACTIVE"

        assert await accounts_api.transfer_link_count(database, checking_id) == 1
        assert await accounts_api.transfer_link_count(database, card_id) == 1
        assert len(await accounts_api.transaction_rows(database)) == 2
        assert await identity.audit_rows(database, "account_deleted") == []


@pytest.mark.anyio
async def test_ACC_S80_a_paid_through_link_refuses_both_acts_and_names_the_count(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S80`, `ACC-R08`, `ACC-R75`: the wallet is not archived or deleted, and one is named.

    `ACC-R08` was restated on 2026-12-12 to count both kinds of link together
    (`docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, D67), so a wallet that
    holds the purchase of one pair is refused both acts with `1` in the sentence. The funding's own
    row is refused its delete in the same breath, which is `ACC-R75`'s half.
    """
    async with api.signed_in(app) as (sam, sam_token):
        wallet = await accounts_api.create_account(
            sam, token=sam_token, name="PayPal", type="WALLET"
        )
        card = await accounts_api.create_account(sam, token=sam_token, name="Rewards Card")
        wallet_id = str(wallet.json()["account"]["id"])
        card_id = str(card.json()["account"]["id"])
        purchase = await accounts_api.add_transaction(
            database, account_id=wallet_id, amount_minor=-4299, description="Coffee Co"
        )
        funding = await accounts_api.add_transaction(
            database, account_id=card_id, amount_minor=-4299, description="PAYPAL *INST XFER"
        )
        await accounts_api.link_paid_through(
            database, purchase_transaction_id=purchase, funding_transaction_id=funding
        )
        assert await accounts_api.paid_through_link_count(database, wallet_id) == 1
        assert await accounts_api.paid_through_link_count(database, card_id) == 1

        for account_id in (wallet_id, card_id):
            archive_refusal = await accounts_api.archive_account(sam, account_id, token=sam_token)
            delete_refusal = await accounts_api.delete_account(sam, account_id, token=sam_token)
            for refused in (archive_refusal, delete_refusal):
                assert refused.status_code == 409
                assert refused.json()["error"]["code"] == "account_has_transfer_links"
                assert "1" in refused.json()["error"]["message"]

            held = await accounts_api.account_row(database, account_id)
            assert held is not None
            assert held["status"] == "ACTIVE"

        refused_delete = await accounts_api.delete_transaction(sam, funding, token=sam_token)
        assert refused_delete.status_code == 409
        assert refused_delete.json()["error"]["code"] == "transaction_in_transfer"
        held_row = await accounts_api.transaction_row(database, funding)
        assert held_row is not None
        assert held_row["deleted_at"] is None

        assert await accounts_api.paid_through_link_count(database, wallet_id) == 1
        assert len(await accounts_api.transaction_rows(database)) == 2
        assert await identity.audit_rows(database, "account_deleted") == []


@pytest.mark.anyio
async def test_ACC_S63_a_rename_is_the_owners_or_an_owners_and_the_act_is_recorded(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S63`, `ACC-R63`: who may rename, the name's own refusals, and the record the act leaves.

    Five acts in one test because they are one rule read from five sides: the owning member renames
    their own account and it reads back under the new name; a name another active account holds,
    compared without regard to case, is refused; the account's own name, differently capitalised, is
    accepted; a Member who owns neither is refused and the name is unchanged; an Owner of the
    household renames an account they do not own; and a Viewer is refused by role. The trail is read
    rather than assumed: the three acts that went through left one record each, naming the name
    before and the name after (`IDN-R51`, `SPD-R28`).
    """
    async with api.signed_in(app) as (sam, sam_token):
        sam_id = str((await identity.member_row(database, "sam"))["id"])
        await identity.add_member(database, login_name="alex", created_at=NOW, display_name="Alex")
        await identity.add_member(
            database, login_name="pat", created_at=NOW, display_name="Pat", role=Role.OWNER
        )
        await identity.add_member(
            database, login_name="vic", created_at=NOW, display_name="Vic", role=Role.VIEWER
        )
        own = await accounts_api.create_account(
            sam, token=sam_token, name="Personal Expense with Signature - 3365"
        )
        account_id = str(own.json()["account"]["id"])
        await accounts_api.create_account(sam, token=sam_token, name="Savings")

        renamed = await accounts_api.rename_account(
            sam, account_id, name="Personal Loan", token=sam_token
        )
        assert renamed.status_code == 200, renamed.text
        assert renamed.json()["account"]["name"] == "Personal Loan"
        held = await accounts_api.account_row(database, account_id)
        assert held is not None
        assert held["name"] == "Personal Loan"

        clash = await accounts_api.rename_account(sam, account_id, name="savings", token=sam_token)
        assert clash.status_code == 409, clash.text
        assert clash.json()["error"]["code"] == "duplicate_account_name"
        still = await accounts_api.account_row(database, account_id)
        assert still is not None
        assert still["name"] == "Personal Loan", "a refused rename changed the name"

        fixed = await accounts_api.rename_account(
            sam, account_id, name="personal loan", token=sam_token
        )
        assert fixed.status_code == 200, fixed.text
        assert fixed.json()["account"]["name"] == "personal loan"

        events = await identity.audit_rows(database, "account_renamed")
        assert {(event["details"]["from"], event["details"]["to"]) for event in events} == {
            ("Personal Expense with Signature - 3365", "Personal Loan"),
            ("Personal Loan", "personal loan"),
        }
        assert {str(event["details"]["account_id"]) for event in events} == {account_id}
        assert {str(event["acting_member_id"]) for event in events} == {sam_id}

    async with api.joined(app, login_name="alex") as (alex, alex_token):
        refused = await accounts_api.rename_account(
            alex, account_id, name="Alex's Loan", token=alex_token
        )
        assert refused.status_code == 409, refused.text
        assert refused.json()["error"]["code"] == "cannot_rename_this_account"

    async with api.joined(app, login_name="pat") as (pat, pat_token):
        by_owner = await accounts_api.rename_account(
            pat, account_id, name="Sam's Loan", token=pat_token
        )
        assert by_owner.status_code == 200, by_owner.text
        assert by_owner.json()["account"]["name"] == "Sam's Loan"

    async with api.joined(app, login_name="vic") as (vic, vic_token):
        by_viewer = await accounts_api.rename_account(
            vic, account_id, name="Anything", token=vic_token
        )
        assert by_viewer.status_code == 403, by_viewer.text
        assert by_viewer.json()["error"]["code"] == "forbidden"

    after = await accounts_api.account_row(database, account_id)
    assert after is not None
    assert after["name"] == "Sam's Loan"
    assert len(await identity.audit_rows(database, "account_renamed")) == 3


@pytest.mark.anyio
async def test_ACC_S65_an_archived_account_is_refused_a_rename(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S65`, `ACC-R63`, `ACC-R06`: an archived account keeps the name it was archived with."""
    async with api.signed_in(app) as (sam, sam_token):
        created = await accounts_api.create_account(sam, token=sam_token, name="Old Joint Checking")
        account_id = str(created.json()["account"]["id"])
        await accounts_api.add_transaction(database, account_id=account_id, amount_minor=-2500)
        kept = await accounts_api.archive_account(sam, account_id, token=sam_token)
        assert kept.status_code == 200, kept.text

        refused = await accounts_api.rename_account(
            sam, account_id, name="Still Wanted", token=sam_token
        )
        assert refused.status_code == 409, refused.text
        assert refused.json()["error"]["code"] == "archived_account_cannot_be_renamed"

        held = await accounts_api.account_row(database, account_id)
        assert held is not None
        assert held["name"] == "Old Joint Checking"
        assert await identity.audit_rows(database, "account_renamed") == []
