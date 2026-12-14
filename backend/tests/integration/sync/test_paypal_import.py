"""Importing a PayPal activity file: `PPL-S22` to `PPL-S25` (slice 23.6).

A PayPal connection is made through the route, its USD account is mapped, and a file written from
the documented columns (`tests/support/paypal_activity/`) is uploaded — through the real multipart
body, the real reader and the real schema. Every assertion is a fact about a stored row, a report's
own counts, or the run the import recorded.

**The fixture's dates are the household's own.** The tests' household is in `America/New_York`
(`tests.support.api.SETUP_FIELDS`), and PayPal's download writes the *localized* completion date, so
the file's `Date` for a row the fake reports at 03:30 UTC on 6 November is `11/05/2026` — the day a
sync stores it on (`SYN-R35`). That is what makes `PPL-S25`'s two halves one account's rows: the
file and the sync name the same rows by the same source ids.

**An import is one act in one transaction** (`ACC-R45`), and the run it records is written inside
it (`PPL-R23`), so a file that cannot be read stores nothing and records nothing at all.

**The words are the approved pages' own** (`docs/mocks/phase-23-paypal/import-file.html`,
`states.html`), written out here rather than read from the module under test, so a sentence that
drifts fails rather than agreeing with itself.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest

from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.paypal import (
    a_paypal_connection,
    a_paypal_connection_by_file,
    import_an_activity_file,
    paypal_app,
    preview_an_activity_file,
    the_activity_file,
)
from tests.support.paypal_fake import FakePayPal

NOW = datetime(2026, 11, 8, 12, 0, tzinfo=UTC)
#: `PPL-R09`, `PPL-R20`: the currency the fake reports a balance in, which is the household's.
USD = "USD"
#: The fixture's own rows (`tests/support/paypal_activity/Download.CSV`), by PayPal's own id.
THE_PAYMENT = "TX-1"
THE_FEE = "TX-1:fee"
THE_PURCHASE = "TX-2"
THE_FUNDING = "TX-3"
THE_PENDING = "TX-4"
THE_DENIED = "TX-5"
THE_REVERSED = "TX-6"
#: What `Download.CSV` comes to: four rows stored, one of them with a fee row, and two skipped
#: because PayPal has not completed them (`PPL-R22`).
THE_FILE_STORES = 4
THE_FILE_FEE_ROWS = 1
THE_FILE_NOT_COMPLETED = 2
#: What one sync of the fake's default fixture stores, which `PPL-S25` compares with the file.
THE_ROWS_A_SYNC_STORES = 5
#: `PPL-R20`: the sentence a connection with no mapped account refuses a file with.
CHOOSE_THE_ACCOUNT = (
    "Choose the account of this connection first."
    " Open Edit, and add the PayPal balance as an account."
    " Then you can import a file."
)
#: `PPL-R21`: the sentence a file without a column is refused with, and the columns it names.
NO_COLUMNS = (
    "This file has no Gross column and no Transaction ID column."
    " Download the file again from PayPal in the CSV format. Spendle stored nothing."
)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


async def a_file_connection_whose_account_is_mapped(
    client: httpx.AsyncClient, *, token: str, name: str = "Alex's PayPal"
) -> tuple[str, str]:
    """A connection by file whose one reported account is mapped, and that account (`PPL-R04`).

    A connection by file makes no request, so the account it reports is written when it is made and
    is the only one it will ever report — there is nothing to validate before it can be mapped.
    **The mapping names `WALLET`** because that is the only type a balance at PayPal can be
    (`PPL-R04` as restated on 2026-12-14, `SYN-R15`), and the helper's own default is a bank
    account's type.
    """
    connection_id = await a_paypal_connection_by_file(client, token=token, name=name)
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    assert listed.status_code == 200, listed.text
    mapped = await sync.map_reported_account(
        client,
        connection_id,
        sync.reported_account_id_for(listed, USD),
        token=token,
        name=name,
        type="WALLET",
    )
    assert mapped.status_code == 200, mapped.text
    return connection_id, str(mapped.json()["reported_account"]["spendle_account_id"])


async def a_synced_connection_whose_account_is_mapped(
    client: httpx.AsyncClient, *, token: str, name: str = "Shop PayPal"
) -> tuple[str, str]:
    """A connection by sync whose USD balance is mapped, and the account it feeds (`PPL-R09`).

    The mapping names `WALLET` for the same reason as the by-file helper's above: a balance at
    PayPal is a wallet and no other type is accepted for it.
    """
    connection_id = await a_paypal_connection(client, token=token, name=name)
    answered = await sync.validate_connection(client, connection_id, token=token)
    assert answered.status_code == 200, answered.text
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    mapped = await sync.map_reported_account(
        client,
        connection_id,
        sync.reported_account_id_for(listed, USD),
        token=token,
        name="PayPal balance",
        type="WALLET",
    )
    assert mapped.status_code == 200, mapped.text
    return connection_id, str(mapped.json()["reported_account"]["spendle_account_id"])


def the_rows_of(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The stored rows, keyed by the source id PayPal gave each one (`PPL-R23`)."""
    return {str(row["source_id"]): row for row in rows}


def the_report(answer: httpx.Response) -> dict[str, Any]:
    """The report an import ends with (`ACC-R47`, `PPL-R20`)."""
    return dict(answer.json()["report"])


def the_preview(answer: httpx.Response) -> dict[str, Any]:
    """The rows and counts a file is checked by before anything is stored (`ACC-R41`)."""
    return dict(answer.json()["preview"])


def the_counts(a_report: dict[str, Any]) -> tuple[int, int, int, int, int]:
    """The report's five counts, in the order the approved page draws them."""
    return (
        int(a_report["imported"]),
        int(a_report["fee_rows"]),
        int(a_report["duplicates"]),
        int(a_report["not_completed"]),
        int(a_report["rejected"]),
    )


async def the_one_run(database: TestDatabase) -> dict[str, Any]:
    """The one run this import recorded (`SYN-R47`, `PPL-R23`), read from its own row."""
    runs = await sync.run_rows(database)
    assert len(runs) == 1, f"{len(runs)} runs were recorded, and this test is about one"
    return runs[0]


async def the_member(client: httpx.AsyncClient) -> str:
    """The signed-in member's id, which is whose the rows of their import carry (`PPL-R23`)."""
    me = await api.read_me(client)
    assert me.status_code == 200, me.text
    return str(me.json()["member"]["id"])


@pytest.mark.anyio
async def test_PPL_S22_a_file_is_previewed_before_it_is_stored_and_ends_with_a_report(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S22`, `PPL-R20` to `PPL-R23`: the counts first, then the rows, then the report.

    The preview names the columns it found and counts what the file would do without storing any of
    it; the import then stores the rows that happened, and the report says what became of every one.
    What the file comes to is one reading: four rows stored, one of them with PayPal's own fee row
    beside it, and the two rows PayPal has not completed skipped and counted.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_file_connection_whose_account_is_mapped(
                sam, token=sam_token
            )
            file_name, content = the_activity_file()
            previewed = await preview_an_activity_file(
                sam, connection_id, token=sam_token, content=content, file_name=file_name
            )
            before = await accounts_api.transaction_rows(database, account_id=account_id)
            stored = await import_an_activity_file(
                sam, connection_id, token=sam_token, content=content, file_name=file_name
            )
            sam_id = await the_member(sam)

        rows = await accounts_api.transaction_rows(database, account_id=account_id)
        run = await the_one_run(database)
        connection = await sync.connection_row(database, connection_id)

    assert previewed.status_code == 200, previewed.text
    preview = the_preview(previewed)
    assert preview["file_name"] == "Download.CSV"
    assert preview["account_id"] == account_id
    assert preview["columns_found"] == [
        "Date",
        "Name",
        "Type",
        "Status",
        "Currency",
        "Gross",
        "Fee",
        "Transaction ID",
        "Subject",
        "Transaction Event Code",
    ]
    assert preview["rows_in_the_file"] == 6
    assert (
        preview["to_add"],
        preview["fee_rows"],
        preview["duplicates"],
        preview["not_completed"],
        preview["rejected"],
    ) == (THE_FILE_STORES, THE_FILE_FEE_ROWS, 0, THE_FILE_NOT_COMPLETED, 0)
    assert preview["will_be_stored"] == THE_FILE_STORES + THE_FILE_FEE_ROWS
    assert before == [], "a preview stored a row"

    # The preview's own rows are what the file comes to, in the file's order: the payment with its
    # fee row beside it (the same line, `PPL-R14`), the purchase, the two funding credits — the card
    # one and the bank one — left out of the reports (`PPL-R15`), and the two rows PayPal has not
    # completed (`PPL-R22`).
    shown = preview["rows"]
    assert [row["line"] for row in shown] == [2, 2, 3, 4, 5, 6, 7]
    assert [row["what"] for row in shown] == [
        "ADD",
        "ADD",
        "ADD",
        "ADD_LEFT_OUT_OF_REPORTS",
        "SKIP_NOT_COMPLETED",
        "SKIP_NOT_COMPLETED",
        "ADD_LEFT_OUT_OF_REPORTS",
    ]
    assert shown[0]["posted_date"] == "2026-11-05"
    assert shown[0]["description"] == "Ada Lovelace"
    assert shown[0]["amount_minor"] == 10_000
    assert shown[1]["is_a_fee_row"] is True, "the fee row is drawn as a line of its own"
    assert shown[1]["amount_minor"] == -320
    assert shown[4]["will_say"] == "Skip. PayPal has not completed it."

    assert stored.status_code == 201, stored.text
    report = the_report(stored)
    assert the_counts(report) == (
        THE_FILE_STORES,
        THE_FILE_FEE_ROWS,
        0,
        THE_FILE_NOT_COMPLETED,
        0,
    )
    assert report["file_name"] == "Download.CSV"
    assert report["imported_by_member_id"] == sam_id

    by_source = the_rows_of(rows)
    assert len(rows) == THE_FILE_STORES + THE_FILE_FEE_ROWS
    assert set(by_source) == {THE_PAYMENT, THE_FEE, THE_PURCHASE, THE_FUNDING, THE_REVERSED}
    # `PPL-R23`, `ACC-R48`: every row carries the origin, the file's name and the member who
    # imported it, which is what makes an imported row tell a member where it came from.
    for row in rows:
        assert row["origin"] == "IMPORT"
        assert row["import_file_name"] == "Download.CSV"
        assert row["imported_by_member_id"] == sam_id
    # `PPL-R14`: the fee row is the same account and the same date, PayPal's own words, and the
    # source id with the suffix that makes it a row of its own.
    fee = by_source[THE_FEE]
    assert fee["amount_minor"] == -320
    assert fee["description"] == "PayPal fee"
    assert fee["posted_date"] == date(2026, 11, 5)
    assert fee["payee"] is None
    # `PPL-R15`: the card funding credit is stored out of every income and spending figure.
    assert by_source[THE_FUNDING]["excluded_from_reports"] is True
    assert by_source[THE_PURCHASE]["excluded_from_reports"] is False
    # `PPL-R12`, `PPL-R22`: the pending and denied rows are not rows of the account at all.
    assert THE_PENDING not in by_source
    assert THE_DENIED not in by_source

    # `PPL-R23`, `SYN-R47`, `SYN-R49`: the import is one run of its connection, and its sentence
    # names the member and the file — the approved history's own words, with the member first.
    assert run["outcome"] == "SUCCEEDED"
    assert run["transactions_added"] == THE_FILE_STORES + THE_FILE_FEE_ROWS
    assert run["transactions_duplicate"] == 0
    assert run["transactions_rejected"] == 0
    assert run["error_text"] == "Sam imported Download.CSV."
    # `PPL-R23`: a successful import is the connection's last successful sync, for a connection that
    # reads files — there is no other kind of success it could have.
    assert connection is not None
    assert connection["last_successful_sync_at"] is not None


@pytest.mark.anyio
async def test_PPL_S22_a_connection_with_no_mapped_account_refuses_the_file(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S22`, `PPL-R20`: the rows have nowhere to go, so the file is refused before it is read.

    The account is the Owner's decision on Edit (`SYN-R15`), and until it is made a file's rows have
    no account — the refusal says so in the approved page's own words, and nothing is read, stored
    or recorded: a file that was never imported is not a run.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_paypal_connection_by_file(sam, token=sam_token)
            file_name, content = the_activity_file()
            refused = await import_an_activity_file(
                sam, connection_id, token=sam_token, content=content, file_name=file_name
            )
            previewed = await preview_an_activity_file(
                sam, connection_id, token=sam_token, content=content, file_name=file_name
            )

        rows = await accounts_api.transaction_rows(database)
        runs = await sync.run_rows(database)

    assert refused.status_code == 409, refused.text
    assert refused.json()["error"]["code"] == "no_account_chosen_for_the_import"
    assert refused.json()["error"]["message"] == CHOOSE_THE_ACCOUNT
    assert previewed.status_code == 409, previewed.text
    assert rows == [], "a refused file stored a row"
    assert runs == [], "a refused file recorded a run"


@pytest.mark.anyio
async def test_PPL_S23_the_columns_are_read_by_their_names_and_a_missing_one_refuses_the_file(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S23`, `PPL-R21`: no mapping is asked for, and a file without a column is refused whole.

    The first file's columns are in another order and it carries two PayPal wrote that nothing here
    reads; it imports all the same, because every column is found by its own name. The second has
    neither *Gross* nor *Transaction ID*, and it is refused whole — both names are given, and
    nothing of it is stored.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_file_connection_whose_account_is_mapped(
                sam, token=sam_token
            )
            file_name, content = the_activity_file("another-order.CSV")
            stored = await import_an_activity_file(
                sam, connection_id, token=sam_token, content=content, file_name=file_name
            )
            refused_name, refused_content = the_activity_file("missing-columns.CSV")
            refused = await import_an_activity_file(
                sam,
                connection_id,
                token=sam_token,
                content=refused_content,
                file_name=refused_name,
            )

        rows = await accounts_api.transaction_rows(database, account_id=account_id)

    assert stored.status_code == 201, stored.text
    assert the_counts(the_report(stored))[:2] == (3, 1), "the fee row is a row of its own"
    assert len(rows) == 4
    by_source = the_rows_of(rows)
    assert by_source[THE_PAYMENT]["description"] == "Ada Lovelace"
    assert by_source[THE_PAYMENT]["posted_date"] == date(2026, 11, 5)
    assert by_source[THE_FEE]["amount_minor"] == -320
    assert by_source[THE_FUNDING]["excluded_from_reports"] is True

    assert refused.status_code == 422, refused.text
    assert refused.json()["error"]["code"] == "activity_file_has_no_columns"
    assert refused.json()["error"]["message"] == NO_COLUMNS
    assert refused.json()["error"]["missing_columns"] == ["Gross", "Transaction ID"]
    assert len(rows) == 4, "a refused file stored a row"


@pytest.mark.anyio
async def test_PPL_S23_a_file_refused_whole_leaves_a_failed_run(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S23`, `SYN-R47`, `ACC-R45`: a refusal stores nothing, and it is still recorded.

    A file without a column is refused whole, and the transaction that read it stores nothing at all
    — no row and no run. The run is then written in a transaction of its own, so the connection's
    history carries the attempt: a member who hands Spendle a file it cannot read reads *that*,
    rather than finding the attempt missing from the history. The counts are the schema's own
    noughts, because a refusal stores nothing (`SYN-R44`), and the sentence is the refusal's own.

    The connection's row is left as it is: its attempt and its state are about a call (`SYN-R07`),
    and a file refused whole makes none.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_file_connection_whose_account_is_mapped(
                sam, token=sam_token
            )
            file_name, content = the_activity_file("missing-columns.CSV")
            refused = await import_an_activity_file(
                sam, connection_id, token=sam_token, content=content, file_name=file_name
            )

        rows = await accounts_api.transaction_rows(database, account_id=account_id)
        runs = await sync.run_rows(database)
        connection = await sync.connection_row(database, connection_id)

    assert refused.status_code == 422, refused.text
    assert refused.json()["error"]["message"] == NO_COLUMNS
    assert rows == [], "a refused file stored a row"
    assert len(runs) == 1, "a refused file recorded no run"
    assert runs[0]["outcome"] == "FAILED"
    assert runs[0]["error_text"] == NO_COLUMNS
    assert runs[0]["transactions_added"] == 0
    assert runs[0]["snapshots_written"] == 0
    assert connection is not None
    assert connection["last_attempt_outcome"] is None, "a refused file makes no call"
    assert connection["last_successful_sync_at"] is None


@pytest.mark.anyio
async def test_PPL_S24_dates_amounts_and_statuses_are_read_as_the_file_writes_them(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S24`, `PPL-R22`: month-first dates, comma-grouped amounts, and three kinds of row.

    The file writes `11/05/2026`, which is 5 November, and `1,234.50`, which is 123450 minor units —
    and it holds three rows that cannot be read the same way: a date written in another form, a
    gross that is not a number, and a row in another currency. Each is refused with its own line and
    its own reason, the pending row is counted as not completed, and the three rows that are
    readable are stored — the reversal among them, and its fee row beside it.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_file_connection_whose_account_is_mapped(
                sam, token=sam_token
            )
            file_name, content = the_activity_file("dates-and-amounts.CSV")
            previewed = await preview_an_activity_file(
                sam, connection_id, token=sam_token, content=content, file_name=file_name
            )
            stored = await import_an_activity_file(
                sam, connection_id, token=sam_token, content=content, file_name=file_name
            )

        rows = await accounts_api.transaction_rows(database, account_id=account_id)

    assert previewed.status_code == 200, previewed.text
    assert the_preview(previewed)["rows_in_the_file"] == 7

    assert stored.status_code == 201, stored.text
    report = the_report(stored)
    assert the_counts(report) == (3, 1, 0, 1, 3)
    assert [row["line"] for row in report["rejected_rows"]] == [4, 5, 6]
    assert [row["reason"] for row in report["rejected_rows"]] == [
        "The date 2026-11-05 is not in the form MM/DD/YYYY.",
        "The Gross value 12.3.4 is not a number.",
        "The row is in EUR. Spendle keeps one currency, USD.",
    ]

    by_source = the_rows_of(rows)
    assert set(by_source) == {"IM-1", "IM-2", "IM-7", "IM-7:fee"}
    assert by_source["IM-1"]["amount_minor"] == 123_450
    assert by_source["IM-1"]["posted_date"] == date(2026, 11, 5)
    assert by_source["IM-2"]["amount_minor"] == -320
    assert by_source["IM-7"]["amount_minor"] == 10_000
    assert by_source["IM-7"]["posted_date"] == date(2026, 11, 4), "a reversal is stored too"
    assert by_source["IM-7:fee"]["amount_minor"] == -320, "the fee row is the reversal's own"


@pytest.mark.anyio
async def test_PPL_S25_a_file_and_a_sync_of_one_account_are_one_row(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S25`, `PPL-R23`, `PPL-R17`: one source id is one row, whichever way it arrived.

    The file's *Transaction ID* and the API's `transaction_id` are PayPal's own id of one event, so
    a row a file brought in and the same row a sync brings in are one row of one account. A sync
    first leaves every row of the file a duplicate, and nothing is stored a second time.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_synced_connection_whose_account_is_mapped(
                sam, token=sam_token
            )
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text
            assert synced.json()["run"]["added"] == THE_ROWS_A_SYNC_STORES
            after_the_sync = await accounts_api.transaction_rows(database, account_id=account_id)

            file_name, content = the_activity_file()
            stored = await import_an_activity_file(
                sam, connection_id, token=sam_token, content=content, file_name=file_name
            )

        after_the_file = await accounts_api.transaction_rows(database, account_id=account_id)

    assert stored.status_code == 201, stored.text
    # `PPL-R17`: every row the file holds is a row the account already has, and the two rows PayPal
    # has not completed are not counted as duplicates — they are not rows at all.
    assert the_counts(the_report(stored)) == (0, 0, THE_FILE_STORES, THE_FILE_NOT_COMPLETED, 0)
    assert after_the_file == after_the_sync, "the file changed a stored row"
    held = {str(row["source_id"]): str(row["id"]) for row in after_the_sync}
    assert [row["already_stored_id"] for row in the_report(stored)["duplicate_rows"]] == [
        held[THE_PAYMENT],
        held[THE_PURCHASE],
        held[THE_FUNDING],
        held[THE_REVERSED],
    ], "a duplicate does not name the row it already is"


@pytest.mark.anyio
async def test_PPL_S25_a_file_imported_first_leaves_the_next_sync_nothing_to_add(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S25`, `PPL-R17`: the other way round, and the same one row.

    A connection that reads by sync also takes a file (`PPL-R20`), which is how its account gets
    history older than the API can reach. Once the file has stored those rows, a sync of the same
    account finds every one of them already there and adds nothing.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_synced_connection_whose_account_is_mapped(
                sam, token=sam_token
            )
            file_name, content = the_activity_file()
            stored = await import_an_activity_file(
                sam, connection_id, token=sam_token, content=content, file_name=file_name
            )
            assert stored.status_code == 201, stored.text
            assert the_counts(the_report(stored))[0] == THE_FILE_STORES
            after_the_file = await accounts_api.transaction_rows(database, account_id=account_id)

            # `SYN-R22`: a sync is an hour after the last run, and an import is a run too.
            synced = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)

        after_the_sync = await accounts_api.transaction_rows(database, account_id=account_id)

    assert synced.status_code == 200, synced.text
    assert synced.json()["run"]["outcome"] == "SUCCEEDED"
    assert synced.json()["run"]["added"] == 0
    assert synced.json()["run"]["duplicates"] == THE_ROWS_A_SYNC_STORES
    assert after_the_sync == after_the_file, "the sync changed a row the file stored"
