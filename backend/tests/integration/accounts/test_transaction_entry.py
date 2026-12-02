"""A transaction made, changed, deleted and brought back: `ACC-S18`, `S19`, `S20`, `S21` and `S15`.

The rules are `ACC-R19` to `ACC-R23`, and what these tests hold is all of them through the real HTTP
layer over a database the real migrations made. Every act is checked twice over: the response says
what happened, and the tables say what is left behind — the row, its amount, the mark of a delete,
the member's fields on a row a source gave, and the audit record `ACC-R20` asks for.

Three things in this file are decisions rather than quotations, and each is in the slice's note:

- **A manual transaction is not entered on a linked account.** Its balance is what its connection
  reported (`ACC-R14`), so a hand-entered row would be in its list and in no figure at all.
- **A deleted row is found by the undo and by nothing else.** It is out of the list, out of the
  balance and out of the account's reads, so an edit or a second delete of it is the refusal an id
  nobody holds gets rather than a refusal of its own.
- **A second delete and a restore of a live row are not idempotent by design but by absence**: the
  lookup the act needs does not find the row, so there is nothing to do twice and no second record.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.transactions import Origin, new_transaction
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, categories, identity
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


async def an_account(
    client: httpx.AsyncClient, *, token: str | None, name: str = "Everyday Checking"
) -> str:
    """A manual account made through the route, by its id (`ACC-S01`)."""
    made = await accounts_api.create_account(client, token=token, name=name)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


@pytest.mark.anyio
async def test_ACC_R19_a_manual_transaction_is_created_and_read_back(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R19` with `ACC-R15`, `ACC-R18`: the row is stored as entered and moves the balance."""
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)

        made = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            posted_date="2026-11-20",
            amount="-12.34",
            description="Coffee",
            payee="Cafe",
            note="with Sam",
        )

        assert made.status_code == 201, made.text
        body = made.json()["transaction"]
        assert body["account_id"] == account_id
        assert body["posted_date"] == "2026-11-20"
        assert body["amount_minor"] == -1234
        assert body["description"] == "Coffee"
        assert (body["payee"], body["note"]) == ("Cafe", "with Sam")
        assert body["origin"] == "MANUAL"
        assert body["excluded_from_reports"] is False
        assert (body["source_id"], body["fingerprint"]) == (None, None)

        stored = await accounts_api.transaction_row(database, str(body["id"]))
        assert stored is not None
        assert stored["amount_minor"] == -1234
        assert stored["origin"] == "MANUAL"
        assert stored["deleted_at"] is None

        listed = await accounts_api.read_accounts(sam)
        assert listed.json()["accounts"][0]["balance"]["minor_units"] == -1234
        rows = await accounts_api.read_account_transactions(sam, account_id)
        assert [row["description"] for row in rows.json()["transactions"]] == ["Coffee"]


@pytest.mark.anyio
async def test_ACC_S18_a_zero_amount_an_empty_description_and_a_long_one_are_each_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S18`, `ACC-R19`: each refusal names its field, and none of them stored anything."""
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)

        zero = await accounts_api.create_transaction(
            sam, token=sam_token, account_id=account_id, amount="0.00"
        )
        empty = await accounts_api.create_transaction(
            sam, token=sam_token, account_id=account_id, description=""
        )
        too_long = await accounts_api.create_transaction(
            sam, token=sam_token, account_id=account_id, description="x" * 201
        )
        not_a_number = await accounts_api.create_transaction(
            sam, token=sam_token, account_id=account_id, amount="twelve"
        )

        for refused, code, field in (
            (zero, "zero_transaction_amount", "amount"),
            (empty, "invalid_transaction_description", "description"),
            (too_long, "invalid_transaction_description", "description"),
            (not_a_number, "invalid_money", None),
        ):
            assert refused.status_code == 422, refused.text
            assert refused.json()["error"]["code"] == code
            assert refused.json()["error"].get("field") == field

        assert await accounts_api.transaction_rows(database) == []
        held = await accounts_api.account_row(database, account_id)
        assert held is not None
        assert held["opening_balance_minor"] == 0


@pytest.mark.anyio
async def test_ACC_S15_the_balance_falls_to_6000_when_the_3000_row_is_deleted(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S15`, `ACC-R15`: 10000 with rows of -2500, -1500 and 3000 reads 9000, then 6000.

    The three rows are made through the route and the delete is the route's, so the figures are the
    application's arithmetic rather than a test's, and the two are read back off the account.
    """
    async with api.signed_in(app) as (sam, sam_token):
        created = await accounts_api.create_account(
            sam, token=sam_token, name="Everyday Checking", opening_balance="100.00"
        )
        account_id = str(created.json()["account"]["id"])

        rows = []
        for amount in ("-25.00", "-15.00", "30.00"):
            made = await accounts_api.create_transaction(
                sam,
                token=sam_token,
                account_id=account_id,
                amount=amount,
                description=f"{amount} row",
            )
            assert made.status_code == 201, made.text
            rows.append(made.json()["transaction"])

        assert (await accounts_api.read_account(sam, account_id)).json()["account"]["balance"][
            "minor_units"
        ] == 9000

        gone = await accounts_api.delete_transaction(sam, str(rows[2]["id"]), token=sam_token)
        assert gone.status_code == 204, gone.text

        assert (await accounts_api.read_account(sam, account_id)).json()["account"]["balance"][
            "minor_units"
        ] == 6000


@pytest.mark.anyio
async def test_ACC_S19_a_delete_leaves_the_list_and_the_balance_and_the_undo_brings_it_back(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S19`, `ACC-R20`: the row goes from both, and the undo returns every value unchanged."""
    async with api.signed_in(app) as (sam, sam_token):
        household = await identity.the_household(database)
        sam_id = str((await identity.member_row(database, "sam"))["id"])
        account_id = await an_account(sam, token=sam_token)
        # `ACC-R18` names a category's id, and slice 4.2's key holds it to a real one (`0011`), so
        # the category this row carries is a row of the household's set rather than an id nothing
        # holds.
        category_id = await categories.add_category(
            database, household_id=str(household["id"]), name="Coffee"
        )
        made = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            amount="-25.00",
            description="Coffee",
            payee="Cafe",
            note="with Sam",
            category_id=category_id,
        )
        assert made.status_code == 201, made.text
        before = made.json()["transaction"]

        gone = await accounts_api.delete_transaction(sam, str(before["id"]), token=sam_token)
        assert gone.status_code == 204, gone.text

        # Out of the list, out of the balance, and still a row: `ACC-R20`'s delete is a mark.
        rows = await accounts_api.read_account_transactions(sam, account_id)
        assert rows.json()["transactions"] == []
        assert (await accounts_api.read_account(sam, account_id)).json()["account"]["balance"][
            "minor_units"
        ] == 0
        stored = await accounts_api.transaction_row(database, str(before["id"]))
        assert stored is not None
        assert stored["deleted_at"] is not None
        assert stored["amount_minor"] == -2500

        events = await identity.audit_rows(database, "transaction_deleted")
        assert len(events) == 1, f"{len(events)} records of a delete, not one"
        assert str(events[0]["acting_member_id"]) == sam_id
        assert str(events[0]["household_id"]) == str(household["id"])
        assert events[0]["details"]["transaction_id"] == before["id"]
        assert events[0]["details"]["account_id"] == account_id
        assert events[0]["details"]["amount_minor"] == -2500
        assert events[0]["details"]["description"] == "Coffee"

        back = await accounts_api.restore_transaction(sam, str(before["id"]), token=sam_token)
        assert back.status_code == 200, back.text
        assert back.json()["transaction"] == before

        rows = await accounts_api.read_account_transactions(sam, account_id)
        assert [row["id"] for row in rows.json()["transactions"]] == [before["id"]]
        assert (await accounts_api.read_account(sam, account_id)).json()["account"]["balance"][
            "minor_units"
        ] == -2500
        restored = await identity.audit_rows(database, "transaction_restored")
        assert len(restored) == 1, f"{len(restored)} records of a restore, not one"
        assert restored[0]["details"]["transaction_id"] == before["id"]


@pytest.mark.anyio
async def test_ACC_S05_an_archived_account_takes_no_new_entry(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S05`, `ACC-R06`: the archive hides an account from new entries, not only from the list.

    The other half of the scenario — the rows it already holds still reading back — is slice 2.3's.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        archived = await accounts_api.archive_account(sam, account_id, token=sam_token)
        assert archived.status_code == 200, archived.text

        refused = await accounts_api.create_transaction(sam, token=sam_token, account_id=account_id)

        assert refused.status_code == 409, refused.text
        assert refused.json()["error"]["code"] == "account_archived"
        assert await accounts_api.transaction_rows(database) == []


@pytest.mark.anyio
async def test_ACC_S20_a_synced_rows_member_fields_change_and_its_source_fields_are_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S20`, `ACC-R21`, `ACC-R22`: the member's three change, the source's three do not."""
    async with api.signed_in(app) as (sam, sam_token):
        household_id = str((await identity.the_household(database))["id"])
        account_id = await an_account(sam, token=sam_token)
        category_id = await categories.add_category(
            database, household_id=household_id, name="Bike Repairs"
        )
        transaction_id = await accounts_api.add_transaction(
            database,
            account_id=account_id,
            amount_minor=-12999,
            description="NORTHFIELD ONLINE PMT",
            origin=Origin.SYNC,
            source_id="fitid-1",
            fingerprint="a-source-gave-this",
        )

        changed = await accounts_api.edit_transaction(
            sam,
            transaction_id,
            token=sam_token,
            category_id=category_id,
            payee="Northfield",
            note="the card",
            excluded_from_reports=True,
        )

        assert changed.status_code == 200, changed.text
        body = changed.json()["transaction"]
        assert body["category_id"] == category_id
        assert (body["payee"], body["note"]) == ("Northfield", "the card")
        assert body["excluded_from_reports"] is True

        refused = {
            "amount": await accounts_api.edit_transaction(
                sam, transaction_id, token=sam_token, amount="-1.00"
            ),
            "posted_date": await accounts_api.edit_transaction(
                sam, transaction_id, token=sam_token, posted_date="2026-12-01"
            ),
            "description": await accounts_api.edit_transaction(
                sam, transaction_id, token=sam_token, description="Something else"
            ),
        }
        for field, response in refused.items():
            assert response.status_code == 409, response.text
            assert response.json()["error"]["code"] == "source_fields_not_editable"
            assert response.json()["error"]["field"] == field

        # A whole-form submission repeats the three the form showed, and that is not a change.
        same = await accounts_api.edit_transaction(
            sam,
            transaction_id,
            token=sam_token,
            posted_date="2026-11-20",
            amount="-129.99",
            description="NORTHFIELD ONLINE PMT",
        )
        assert same.status_code == 200, same.text

        stored = await accounts_api.transaction_row(database, transaction_id)
        assert stored is not None
        assert stored["amount_minor"] == -12999
        assert stored["description"] == "NORTHFIELD ONLINE PMT"
        assert stored["posted_date"] == date(2026, 11, 20)
        assert stored["origin"] == "SYNC"
        assert stored["source_id"] == "fitid-1"


@pytest.mark.anyio
async def test_ACC_R22_the_member_fields_of_a_synced_row_survive_the_next_sync(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S20`'s last clause, `ACC-R22`: no import or sync overwrites what a member set.

    The sync itself is phase 3's; what a later sighting of the same row does is here, because it is
    the storage rule that protects the member's fields: the row is already stored, so the write is
    refused as a duplicate and the member's three values are still what they were.
    """
    async with api.signed_in(app) as (sam, sam_token):
        household_id = str((await identity.the_household(database))["id"])
        account_id = await an_account(sam, token=sam_token)
        transaction_id = await accounts_api.add_transaction(
            database,
            account_id=account_id,
            amount_minor=-12999,
            description="NORTHFIELD ONLINE PMT",
            origin=Origin.SYNC,
            source_id="fitid-1",
        )
        changed = await accounts_api.edit_transaction(
            sam, transaction_id, token=sam_token, payee="Northfield", note="the card"
        )
        assert changed.status_code == 200, changed.text
        category_id = await categories.add_category(
            database, household_id=household_id, name="Train Fares"
        )
        await accounts_api.edit_transaction(
            sam, transaction_id, token=sam_token, category_id=category_id
        )

        async with accounts_api.database_on(database) as repositories:
            again = new_transaction(
                id=accounts_api.new_id(),
                household_id=household_id,
                account_id=account_id,
                posted_date=date(2026, 11, 20),
                amount=Money.from_minor(-12999),
                description="NORTHFIELD ONLINE PMT",
                origin=Origin.SYNC,
                now=NOW,
                source_id="fitid-1",
            )
            stored = await repositories.transactions.store(again)

        assert stored is False, "a second sighting of one source row wrote a second row"
        held = await accounts_api.transaction_row(database, transaction_id)
        assert held is not None
        assert held["payee"] == "Northfield"
        assert held["note"] == "the card"
        assert str(held["category_id"]) == category_id
        assert len(await accounts_api.transaction_rows(database)) == 1


@pytest.mark.anyio
async def test_ACC_S21_a_row_left_out_of_reports_stays_in_the_list_and_in_the_balance(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S21`, `ACC-R23`: the flag is out of the figures, not out of the account.

    The month total's own half is `tests/unit/accounts/test_reporting.py`, where the rule that
    decides which rows a figure is made of lives; what this holds is the other two halves of the
    scenario — the row is in the account's list and its amount is in the balance — and that its
    absence from the figures is a fact about the flag rather than about the row being dropped.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        made = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            amount="-25.00",
            description="A present",
            excluded_from_reports=True,
        )
        assert made.status_code == 201, made.text

        rows = await accounts_api.read_account_transactions(sam, account_id)
        assert [row["description"] for row in rows.json()["transactions"]] == ["A present"]
        assert rows.json()["transactions"][0]["excluded_from_reports"] is True

        listed = await accounts_api.read_accounts(sam)
        assert listed.json()["accounts"][0]["balance"]["minor_units"] == -2500
        assert (await accounts_api.read_account(sam, account_id)).json()["account"]["balance"][
            "minor_units"
        ] == -2500

        stored = await accounts_api.transaction_row(database, str(made.json()["transaction"]["id"]))
        assert stored is not None
        assert stored["excluded_from_reports"] is True
        assert stored["deleted_at"] is None


@pytest.mark.anyio
async def test_ACC_S13_a_viewer_reads_the_rows_and_is_refused_every_change(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S13`, `ACC-R13`: a Viewer reads an account's transactions and changes none of them."""
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, token=sam_token)
        transaction_id = await accounts_api.add_transaction(
            database, account_id=account_id, amount_minor=-2500, description="Coffee"
        )
        await identity.add_member(database, login_name="vera", created_at=NOW, role=Role.VIEWER)

        async with api.joined(app, login_name="vera") as (vera, vera_token):
            rows = await accounts_api.read_account_transactions(vera, account_id)
            assert rows.status_code == 200, rows.text
            assert [row["description"] for row in rows.json()["transactions"]] == ["Coffee"]

            refused = (
                await accounts_api.create_transaction(
                    vera, token=vera_token, account_id=account_id, description="Theirs"
                ),
                await accounts_api.edit_transaction(
                    vera, transaction_id, token=vera_token, note="theirs"
                ),
                await accounts_api.delete_transaction(vera, transaction_id, token=vera_token),
                await accounts_api.restore_transaction(vera, transaction_id, token=vera_token),
            )
            for response in refused:
                assert response.status_code == 403, response.text
                assert response.json()["error"]["code"] == "forbidden"
                assert Role.VIEWER.value in response.json()["error"]["message"]

        assert len(await accounts_api.transaction_rows(database)) == 1
        held = await accounts_api.transaction_row(database, transaction_id)
        assert held is not None
        assert held["deleted_at"] is None
        assert held["note"] is None


@pytest.mark.anyio
async def test_ACC_R12_an_account_the_viewer_may_not_see_answers_as_if_it_had_no_row(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R12`, `ACC-R11`: the account is checked before a row is, and a hidden one is not there.

    The row is read first only in the sense that the route was addressed by its id: the account
    behind it is what decides, and an account another member keeps private answers exactly as an id
    nobody holds does — for a change as much as for a read.
    """
    async with api.signed_in(app) as (sam, sam_token):
        private = await accounts_api.create_account(
            sam, token=sam_token, name="Sam's Own", visibility="PRIVATE"
        )
        account_id = str(private.json()["account"]["id"])
        transaction_id = await accounts_api.add_transaction(
            database, account_id=account_id, amount_minor=-2500, description="Coffee"
        )
        await identity.add_member(database, login_name="alex", created_at=NOW)

        async with api.joined(app, login_name="alex") as (alex, alex_token):
            read = await accounts_api.read_account_transactions(alex, account_id)
            edit = await accounts_api.edit_transaction(
                alex, transaction_id, token=alex_token, note="mine now"
            )
            delete = await accounts_api.delete_transaction(alex, transaction_id, token=alex_token)
            missing = await accounts_api.read_account_transactions(alex, accounts_api.new_id())

            for response in (read, edit, delete, missing):
                assert response.status_code == 404, response.text
                assert response.json()["error"]["code"] == "account_not_found"

        held = await accounts_api.transaction_row(database, transaction_id)
        assert held is not None
        assert held["note"] is None
        assert held["deleted_at"] is None
