"""Importing an OFX or QFX file: `ACC-S47` to `S50`, over `ACC-R49` to `ACC-R53`.

The rules are held through the real HTTP layer over a database the real migrations made: the file's
own account, currency and transactions, the `FITID` that becomes a row's source id, the duplicate
that a second import is, the currency a household's amounts are in, and a file that is malformed or
names no account. What `ACC-R53` adds to a CSV import — the limits, the all-or-nothing write and the
report — is the same code, so the tests here read it through the same body.

Three things in this file are decisions rather than quotations, and each is in the slice's note:

- **The file's own account id is read and shown, and is not compared with the account it goes
  into.** A file names a bank's account number and a Spendle account is its own id; nothing in
  phase 2 maps one to the other (that is phase 3's connection), so a comparison would be between two
  namespaces. What the file says its account is, is a fact of the report, which is what reading it
  for its account means.
- **A transaction's `NAME` is its description and its `MEMO` the note**, and a transaction with a
  memo and no name takes the memo as its description. A transaction with neither is rejected with a
  reason, which is `ACC-R43`'s shape: one unreadable transaction may not cost the member the others.
- **A transaction with no `FITID` is stored under its fingerprint** (`ACC-R25`'s "otherwise"),
  rather than refused: a source that gave no id does not make the row unreadable, and the same file
  twice is still a duplicate.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from starlette.types import ASGIApp

from tests.support import accounts as accounts_api
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: The account every import here targets, and the one a test names another one into.
CHECKING = "Everyday Checking"
#: The file's own name, which every stored row carries (`ACC-R48`), and the one a QFX is called.
QFX_FILE_NAME = "northfield-nov-2026.qfx"
#: `ACC-R49`: what the sample says its own account is, which the report shows and does not compare.
THE_FILES_ACCOUNT_ID = "1234567890"
#: `ACC-S47`: the two transactions the sample states, in the file's own order.
THE_SAMPLES_ROWS = [
    (date(2026, 11, 2), -8900, "SQ *HARBOUR CYCLE", "202611020001", "Card purchase 11/02"),
    (date(2026, 11, 5), 125000, "NORTHFIELD PAYROLL", "202611050001", "Direct deposit"),
]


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


async def an_account(client: httpx.AsyncClient, *, token: str | None, name: str = CHECKING) -> str:
    """A manual account made through the route, by its id (`ACC-S01`)."""
    made = await accounts_api.create_account(client, token=token, name=name)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def stored(database: TestDatabase, account_id: str) -> list[dict[str, Any]]:
    """The account's rows as the database holds them, oldest posted first (`ACC-R18`)."""
    return await accounts_api.transaction_rows(database, account_id=account_id)


@pytest.mark.anyio
async def test_ACC_S48_the_same_file_again_names_two_duplicates_and_stores_two(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S48`, `ACC-R50`: a `FITID` already stored is a duplicate, and nothing changes."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.the_qfx_sample()
        first = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=content
        )
        assert first.status_code == 201, first.text
        assert first.json()["report"]["imported"] == 2

        again = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=content
        )
        assert again.status_code == 201, again.text
        report = again.json()["report"]
        assert report["imported"] == 0
        assert report["duplicates"] == 2
        assert report["rejected"] == 0
        assert [row["line"] for row in report["duplicate_rows"]] == [41, 49]
        assert [row["already_stored"]["source_id"] for row in report["duplicate_rows"]] == [
            fit_id for _, _, _, fit_id, _ in THE_SAMPLES_ROWS
        ]
        assert len(await stored(database, account_id)) == 2


@pytest.mark.anyio
async def test_ACC_S49_a_file_in_another_currency_is_refused_naming_it(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S49`, `ACC-R51`: a file whose currency is not the household's is refused whole."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.an_ofx_file(accounts_api.an_ofx_transaction(), currency="EUR")
        refused = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=content
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "file_currency_is_not_the_households"
        assert "EUR" in refused.json()["error"]["message"]
        assert "USD" in refused.json()["error"]["message"]
        assert await stored(database, account_id) == []


@pytest.mark.anyio
async def test_ACC_S50_a_file_that_does_not_announce_itself_is_refused(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S50`, `ACC-R52`: a broken header is refused with the reason, and nothing is stored."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        broken_header = accounts_api.an_ofx_file(
            accounts_api.an_ofx_transaction(), header="OFXHEAER:100\nDATA:OFXSGML"
        )
        refused = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=broken_header
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "ofx_file_cannot_be_read"
        assert "header" in refused.json()["error"]["message"]
        assert await stored(database, account_id) == []


@pytest.mark.anyio
async def test_ACC_S50_a_file_with_no_account_block_is_refused(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S50`, `ACC-R52`: a file with no account block is refused, and stores nothing."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        no_account_block = (
            b"OFXHEADER:100\nDATA:OFXSGML\nVERSION:102\n\n<OFX>\n<SIGNONMSGSRSV1>\n"
            b"</SIGNONMSGSRSV1>\n</OFX>\n"
        )
        refused = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=no_account_block
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "ofx_file_cannot_be_read"
        assert "account block" in refused.json()["error"]["message"]
        assert await stored(database, account_id) == []


@pytest.mark.anyio
async def test_ACC_S47_two_fitids_become_two_source_ids_and_the_origin_is_import(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S47`, `ACC-R49`: each stored row's source id is its `FITID`, and its origin `IMPORT`."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        imported = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=accounts_api.the_qfx_sample()
        )
        assert imported.status_code == 201, imported.text
        report = imported.json()["report"]
        assert report["file_name"] == QFX_FILE_NAME
        assert report["file_account_id"] == THE_FILES_ACCOUNT_ID
        assert report["file_currency"] == "USD"
        assert report["rows_in_the_file"] == 2
        assert report["imported"] == 2
        assert report["duplicates"] == 0
        assert report["rejected"] == 0

        rows = await stored(database, account_id)
        assert [(row["posted_date"], row["amount_minor"], row["description"]) for row in rows] == [
            (posted, amount, name) for posted, amount, name, _, _ in THE_SAMPLES_ROWS
        ]
        assert [row["source_id"] for row in rows] == [
            fit_id for _, _, _, fit_id, _ in THE_SAMPLES_ROWS
        ]
        assert [row["origin"] for row in rows] == ["IMPORT", "IMPORT"]
        assert [row["note"] for row in rows] == [memo for _, _, _, _, memo in THE_SAMPLES_ROWS]
        assert [row["fingerprint"] is not None for row in rows] == [True, True]


@pytest.mark.anyio
async def test_ACC_R49_the_preview_reads_the_file_before_anything_is_stored(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-R49` with `ACC-R41`: the file's own rows, its account, its currency, nothing stored."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        previewed = await accounts_api.preview_ofx(
            sam, token=token, account_id=account_id, content=accounts_api.the_qfx_sample()
        )
        assert previewed.status_code == 200, previewed.text
        body = previewed.json()
        assert body["file_account_id"] == THE_FILES_ACCOUNT_ID
        assert body["file_currency"] == "USD"
        assert body["rows_in_the_file"] == 2
        assert body["shown"] == 2
        assert body["accepted"] == 2
        assert body["duplicates"] == 0
        assert body["rejected"] == 0
        assert body["will_be_stored"] == 2
        assert [
            (row["line"], row["posted_date"], row["amount_minor"], row["description"])
            for row in body["rows"]
        ] == [
            (41, "2026-11-02", -8900, "SQ *HARBOUR CYCLE"),
            (49, "2026-11-05", 125000, "NORTHFIELD PAYROLL"),
        ]
        assert [row["refused"] for row in body["rows"]] == [None, None]
        assert await stored(database, account_id) == []


@pytest.mark.anyio
async def test_ACC_R53_the_xml_version_of_the_statement_reads_the_same_rows(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-R49` with `ACC-R53`: OFX 2.x is the same statement, and the same rows come of it."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        imported = await accounts_api.import_ofx(
            sam,
            token=token,
            account_id=account_id,
            content=accounts_api.the_xml_ofx_sample(),
            file_name="northfield-nov-2026-x.ofx",
        )
        assert imported.status_code == 201, imported.text
        report = imported.json()["report"]
        assert report["file_name"] == "northfield-nov-2026-x.ofx"
        assert report["file_account_id"] == THE_FILES_ACCOUNT_ID
        assert report["imported"] == 2
        rows = await stored(database, account_id)
        assert [row["source_id"] for row in rows] == [
            fit_id for _, _, _, fit_id, _ in THE_SAMPLES_ROWS
        ]


@pytest.mark.anyio
async def test_ACC_R53_a_file_over_either_limit_is_refused_naming_it(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-R53` with `ACC-R44`: an OFX file is at most 20,000 transactions and 5 MB."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        too_many = accounts_api.an_ofx_file(
            *(
                accounts_api.an_ofx_transaction(fit_id=f"2026110200{number:04d}")
                for number in range(1, 20_002)
            )
        )
        refused = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=too_many
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "too_many_rows"
        assert "20000" in refused.json()["error"]["message"]

        too_big = accounts_api.an_ofx_file(
            accounts_api.an_ofx_transaction(memo="x" * (5 * 1024 * 1024))
        )
        refused = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=too_big
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "file_too_large"
        assert str(5 * 1024 * 1024) in refused.json()["error"]["message"]
        assert await stored(database, account_id) == []


@pytest.mark.anyio
async def test_ACC_R53_a_transaction_that_cannot_be_read_is_rejected_and_the_rest_imports(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-R53` with `ACC-R47`: a transaction the file wrote wrongly costs the member that one."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.an_ofx_file(
            accounts_api.an_ofx_transaction(fit_id="202611020001"),
            accounts_api.an_ofx_transaction(fit_id="202611030001", posted_date="20261303"),
            accounts_api.an_ofx_transaction(fit_id="202611040001", amount="not a number"),
        )
        imported = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=content
        )
        assert imported.status_code == 201, imported.text
        report = imported.json()["report"]
        assert report["rows_in_the_file"] == 3
        assert report["imported"] == 1
        assert report["rejected"] == 2
        assert [row["line"] for row in report["rejected_rows"]] == [28, 36]
        assert "20261303" in report["rejected_rows"][0]["reason"]
        assert "not a number" in report["rejected_rows"][1]["reason"]
        assert [row["source_id"] for row in await stored(database, account_id)] == ["202611020001"]


@pytest.mark.anyio
async def test_ACC_R50_a_transaction_with_no_fitid_is_stored_under_its_fingerprint(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-R25`, `ACC-R50`: a source that gave no id leaves the row the other identity."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.an_ofx_file(
            accounts_api.an_ofx_transaction(fit_id=None),
            accounts_api.an_ofx_transaction(
                fit_id="202611050001",
                posted_date="20261105120000[-5:EST]",
                amount="1250.00",
                name="NORTHFIELD PAYROLL",
                memo="Direct deposit",
            ),
        )
        first = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=content
        )
        assert first.status_code == 201, first.text
        assert first.json()["report"]["imported"] == 2
        rows = await stored(database, account_id)
        assert [row["source_id"] for row in rows] == [None, "202611050001"]
        assert [row["fingerprint"] is not None for row in rows] == [True, True]

        again = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=content
        )
        assert again.status_code == 201, again.text
        assert again.json()["report"]["duplicates"] == 2
        assert len(await stored(database, account_id)) == 2


@pytest.mark.anyio
async def test_ACC_R21_an_ofx_rows_source_facts_are_not_a_members_to_change(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-R21` with `ACC-R22`: the source's facts are not a member's to change."""
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        imported = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=accounts_api.the_qfx_sample()
        )
        assert imported.status_code == 201, imported.text
        listed = await accounts_api.read_account_transactions(sam, account_id)
        assert listed.status_code == 200, listed.text
        row = next(
            one for one in listed.json()["transactions"] if one["source_id"] == "202611050001"
        )

        refused = await accounts_api.edit_transaction(
            sam, str(row["id"]), token=token, description="Something else"
        )
        assert refused.status_code == 409, refused.text
        assert refused.json()["error"]["code"] == "source_fields_not_editable"
        assert refused.json()["error"]["field"] == "description"

        changed = await accounts_api.edit_transaction(
            sam, str(row["id"]), token=token, payee="Northfield"
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["transaction"]["payee"] == "Northfield"
        assert changed.json()["transaction"]["description"] == "NORTHFIELD PAYROLL"
        assert changed.json()["transaction"]["source_id"] == "202611050001"


@pytest.mark.anyio
async def test_ACC_S53_a_deleted_fitid_row_is_brought_back_by_a_reimport(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`ACC-S53`, `ACC-R56`: a reimport restores a deleted row by its `FITID`, under its own id.

    The other identity of `ACC-R25` reaches the same rule: the file names the row by its `FITID`,
    and the account still holds that `FITID` on the row whose delete is in force — so the import
    brings that row back rather than skipping it: one row of the `FITID`, not two, its delete gone.
    """
    async with api.signed_in(app) as (sam, token):
        account_id = await an_account(sam, token=token)
        content = accounts_api.the_qfx_sample()
        first = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=content
        )
        assert first.status_code == 201, first.text
        assert first.json()["report"]["imported"] == 2

        gone = next(
            row for row in await stored(database, account_id) if row["source_id"] == "202611020001"
        )
        dropped = await accounts_api.delete_transaction(sam, str(gone["id"]), token=token)
        assert dropped.status_code == 204, dropped.text

        again = await accounts_api.import_ofx(
            sam, token=token, account_id=account_id, content=content
        )
        assert again.status_code == 201, again.text
        report = again.json()["report"]
        assert report["imported"] == 0
        assert report["duplicates"] == 1
        assert report["restored"] == 1
        assert [row["line"] for row in report["restored_rows"]] == [41]
        assert report["restored_rows"][0]["restored"]["id"] == str(gone["id"])
        assert report["restored_rows"][0]["restored"]["source_id"] == "202611020001"

        came_back = [
            row for row in await stored(database, account_id) if row["source_id"] == "202611020001"
        ]
        assert len(came_back) == 1, f"{len(came_back)} rows of one FITID, not one"
        assert came_back[0]["id"] == gone["id"]
        assert came_back[0]["deleted_at"] is None
        assert len(await stored(database, account_id)) == 2
