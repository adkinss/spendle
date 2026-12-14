"""Importing a Venmo statement: `VNM-S05` to `VNM-S15` (slice 24.4).

A Venmo connection is made through the route, its wallet account is mapped, and a statement written
to the shape a real one has (`tests/support/venmo_statements/`) is uploaded — through the real
multipart body, the real reader, the real rules and the real schema. Every assertion is a fact about
a stored row, a report's own counts, the account's balance snapshot, or the run the import recorded.

**There is no fake for this service, and there is nothing to fake** (`specs/015-venmo.md` section
4): a Venmo connection makes no outbound request, so the file a member already holds is the whole
input, and a test hands the reader a fixture rather than standing a server in for anything.

**The date is the file's own day** (`VNM-R07`): `Datetime` is a local value with no zone, so a row
the statement dates 12 September is stored on 12 September whatever zone the household lives in —
which is what keeps a stored row's date agreeing with the statement the member is reconciling
against.

**A file refused whole leaves a failed run** (`SYN-R47`, `VNM-R13`): the refusal's own transaction
stores nothing (`ACC-R45`), and the attempt is recorded in one of its own, so the connection's
history carries it. A connection with no mapped account is not this case — nothing of the file is
read at all (`PPL-R20`) — and a *preview* of a refused file records nothing either, because a
preview stores nothing at all (`ACC-R41`).

**The words are the approved pages' own** (`docs/mocks/phase-24-venmo/`), written out here rather
than read from the module under test, so a sentence that drifts fails rather than agreeing with
itself.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest

from spendle.accounts.adapters import tables as account_tables
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.venmo import (
    THE_BEGINNING_BALANCE,
    THE_ENDING_BALANCE,
    a_row,
    a_statement_of,
    a_venmo_connection,
    a_venmo_connection_whose_account_is_mapped,
    import_a_statement,
    preview_a_statement,
    the_statement_file,
    venmo_app,
)

NOW = datetime(2026, 11, 2, 19, 12, tzinfo=UTC)
#: The fixture's own activity records (`tests/support/venmo_statements/Statement_October_2026.CSV`),
#: by Venmo's own id (`VNM-R07`), and the fee row one of them carries (`VNM-R08`).
THE_PAYMENT_IN = "3412345678901234561"
THE_PAYMENT_OUT = "3412345678901234562"
THE_TRANSFER = "3412345678901234563"
THE_FEE = "3412345678901234563:fee"
THE_PENDING = "3412345678901234564"
THE_BAD_DATE = "3412345678901234565"
THE_THOUSANDS = "3412345678901234566"
#: What the fixture comes to: six activity records, four of them stored, one of the four with a fee
#: row beside it, one row Venmo did not complete and one whose date is not the file's own form.
THE_FILE_STORES = 4
THE_FILE_FEE_ROWS = 1
THE_FILE_NOT_COMPLETED = 1
THE_FILE_REJECTED = 1
#: The line each row of the fixture was read from: its first row's note wraps onto a second line, so
#: the line a record is reported at is the last one it occupies (`ACC-R47`).
THE_LINE_OF = {
    THE_PAYMENT_IN: 6,
    THE_PAYMENT_OUT: 7,
    THE_TRANSFER: 8,
    THE_PENDING: 9,
    THE_BAD_DATE: 10,
    THE_THOUSANDS: 11,
}
#: `VNM-R05`: the columns the fixture's header holds that this reader reads, in the file's own
#: order.
THE_COLUMNS_FOUND = [
    "ID",
    "Datetime",
    "Type",
    "Status",
    "Note",
    "From",
    "To",
    "Amount (total)",
    "Amount (fee)",
    "Funding Source",
    "Beginning Balance",
    "Ending Balance",
]
#: `VNM-R10`: the month the fixture covers, and the day its closing balance is dated by.
THE_FIRST_DAY = "2026-10-01"
THE_LAST_DAY = "2026-10-31"
#: `VNM-R05`: the sentence a file without a column is refused with, and the columns it names.
NO_COLUMNS = (
    "This file has no Status column and no Amount (total) column."
    " Download the statement again from Venmo with Download CSV. Spendle stored nothing."
)
#: `VNM-R05`: a file that is not text at all, refused whole.
NOT_TEXT = "This file is not text. Download the statement again from Venmo with Download CSV."
#: `VNM-R06`: what the preview's own column shows for a row Venmo did not complete.
SKIP_NOT_COMPLETED = "Skip. Venmo did not complete it."
#: `VNM-R11`: and for a row the account already holds.
SKIP_DUPLICATE = "Skip. Spendle has this transaction."
#: `VNM-R07`: the reason the fixture's one unreadable row is refused with.
THE_DATE_REASON = "The Datetime value 10/14/2026 is not in the form 2026-10-14T18:30:00."
#: `SYN-R49`, `VNM-R13`: the sentence the import's run carries, in the approved history's words —
#: the member first, the file, and the row the import refused with the report's own reason for it.
#: `THE_DATE_REASON` is where that clause comes from, and the test says so, so the two cannot drift.
THE_IMPORT_SENTENCE = (
    "Sam imported Statement_October_2026.CSV. Spendle rejected 1 row, because"
    " the Datetime value 10/14/2026 is not in the form 2026-10-14T18:30:00."
)
#: `VNM-R12`, `PPL-R20`: the sentence a Venmo connection with no mapped account refuses a statement
#: with, in the words the approved page draws over the whole panel.
THE_NO_ACCOUNT_CHOSEN = (
    "Select the account of this connection first."
    " Open Edit. Add the Venmo balance as an account."
    " Then you can import a statement."
)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


def the_report(answer: httpx.Response) -> dict[str, Any]:
    """The report an import ends with (`ACC-R47`, `VNM-R12`)."""
    return dict(answer.json()["report"])


def the_preview(answer: httpx.Response) -> dict[str, Any]:
    """The rows and counts a statement is checked by before anything is stored (`ACC-R41`)."""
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


def the_rows_of(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The stored rows, keyed by the source id Venmo gave each one (`VNM-R07`)."""
    return {str(row["source_id"]): row for row in rows}


async def the_snapshots(database: TestDatabase, account_id: str) -> list[dict[str, Any]]:
    """The account's balance snapshots, oldest first (`VNM-R10`, `ACC-R14`)."""
    held = await accounts_api.rows(database, account_tables.balance_snapshots)
    return sorted(
        (row for row in held if str(row["account_id"]) == account_id),
        key=lambda row: (row["balance_date"], str(row["id"])),
    )


async def the_member(client: httpx.AsyncClient) -> str:
    """The signed-in member's id, which is whose the rows of their import carry (`VNM-R13`)."""
    me = await api.read_me(client)
    assert me.status_code == 200, me.text
    return str(me.json()["member"]["id"])


# --- the statement file (`VNM-R04` to `VNM-R11`) --------------------------------------------------


@pytest.mark.anyio
async def test_VNM_S05_the_header_is_found_and_its_columns_are_read_by_name(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S05`, `VNM-R04`, `VNM-R05`: the file's own shape, read as it is.

    The standard statement opens with two records naming the account and the section, so a reader
    that took its first record for the header would read `Account Statement - (@alex)` as a column
    name and refuse every statement Venmo writes. The second file's columns are in another order and
    it carries one nothing here reads; it imports all the same, because a column is found by its own
    name rather than by its position — which is what makes a download with the columns in a
    different order one Spendle still reads.
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id, account_id = await a_venmo_connection_whose_account_is_mapped(
            sam, token=sam_token
        )
        file_name, content = the_statement_file()
        previewed = await preview_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )
        stored = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )
        other_name, other_content = the_statement_file("another-order.CSV")
        previewed_other = await preview_a_statement(
            sam, connection_id, token=sam_token, content=other_content, file_name=other_name
        )
        stored_other = await import_a_statement(
            sam, connection_id, token=sam_token, content=other_content, file_name=other_name
        )

    rows = await accounts_api.transaction_rows(database, account_id=account_id)

    assert previewed.status_code == 200, previewed.text
    assert the_preview(previewed)["columns_found"] == THE_COLUMNS_FOUND
    assert previewed_other.status_code == 200, previewed_other.text
    assert the_preview(previewed_other)["columns_found"] == [
        "Amount (total)",
        "ID",
        "Datetime",
        "Status",
        "Type",
        "Note",
        "From",
        "To",
        "Amount (fee)",
        "Beginning Balance",
        "Ending Balance",
    ], "the file's own order, and no column this reader does not read"
    assert stored.status_code == 201, stored.text
    assert stored_other.status_code == 201, stored_other.text
    by_source = the_rows_of(rows)
    assert len(rows) == THE_FILE_STORES + THE_FILE_FEE_ROWS + 1
    assert by_source["3412345678901234567"]["amount_minor"] == -4800
    assert by_source["3412345678901234567"]["description"] == "Corner Bookshop"
    assert by_source["3412345678901234567"]["posted_date"] == date(2026, 10, 11)


@pytest.mark.anyio
async def test_VNM_S06_a_file_without_a_column_is_refused_whole_and_leaves_a_failed_run(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S06`, `VNM-R05`, `ACC-R45`, `SYN-R47`: both missing names, and nothing stored.

    A column the file has not got is a fact about the download rather than about one of its records,
    so the file is refused whole and every name it lacks is given: a member fixes this by
    downloading the statement again. The refusal stores nothing, and it *is* recorded — a failed run
    whose sentence is the refusal's own, which is what the approved View page's history draws
    (`docs/mocks/phase-24-venmo/view-venmo.html`, the row headed *Failed*).
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id, account_id = await a_venmo_connection_whose_account_is_mapped(
            sam, token=sam_token
        )
        file_name, content = the_statement_file("missing-columns.CSV")
        refused = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )
        previewed = await preview_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )

    rows = await accounts_api.transaction_rows(database, account_id=account_id)
    runs = await sync.run_rows(database)
    connection = await sync.connection_row(database, connection_id)

    assert refused.status_code == 422, refused.text
    assert refused.json()["error"]["code"] == "statement_file_has_no_columns"
    assert refused.json()["error"]["message"] == NO_COLUMNS
    assert refused.json()["error"]["missing_columns"] == ["Status", "Amount (total)"]
    assert refused.json()["error"]["field"] == "file"
    assert rows == [], "a refused statement stored a row"
    assert len(runs) == 1, "the refused import recorded no run"
    assert runs[0]["outcome"] == "FAILED"
    assert runs[0]["error_text"] == NO_COLUMNS
    assert runs[0]["transactions_added"] == 0
    assert runs[0]["snapshots_written"] == 0
    # `SYN-R07`: a connection's own attempt and state are about a call, and a refused file makes
    # none — so the connection keeps the state it had, and the *run* is where the failure lives.
    assert connection is not None
    assert connection["last_attempt_outcome"] is None
    assert connection["last_successful_sync_at"] is None
    assert connection["state"] == "ACTIVE"
    # `ACC-R41`: a preview stores nothing at all, a run among that — it is the check, not the act.
    assert previewed.status_code == 422, previewed.text
    assert len(await sync.run_rows(database)) == 1, "a preview recorded a run of its own"


@pytest.mark.anyio
async def test_VNM_S07_only_the_rows_venmo_completed_are_stored(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S07`, `VNM-R06`: `Complete` alone is stored, and the rest is neither stored nor refused.

    The fixture's fourth row is a payment Venmo has not completed, so nothing has happened yet: it
    is not a row Spendle refused — it is counted as **not complete** — and it is not a row of the
    account either. The fifth row is a row whose date is not in the file's own form, which *is* a
    refusal, with its line and its reason in the report.
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id, account_id = await a_venmo_connection_whose_account_is_mapped(
            sam, token=sam_token
        )
        file_name, content = the_statement_file()
        stored = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )

    rows = await accounts_api.transaction_rows(database, account_id=account_id)

    assert stored.status_code == 201, stored.text
    report = the_report(stored)
    assert the_counts(report) == (
        THE_FILE_STORES,
        THE_FILE_FEE_ROWS,
        0,
        THE_FILE_NOT_COMPLETED,
        THE_FILE_REJECTED,
    )
    assert report["rows_in_the_file"] == 6
    by_source = the_rows_of(rows)
    assert THE_PENDING not in by_source, "a row Venmo did not complete was stored"
    rejected = report["rejected_rows"]
    assert [row["line"] for row in rejected] == [THE_LINE_OF[THE_BAD_DATE]]
    assert rejected[0]["reason"] == THE_DATE_REASON
    as_read = str(rejected[0]["as_the_file_reads"])
    assert "10/14/2026" in as_read, "the report shows the record as the file reads it"


@pytest.mark.anyio
async def test_VNM_S08_a_rows_date_amount_payee_and_source_id_are_the_files_own(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S08`, `VNM-R07`: a local date kept as its own day, money in minor units, the payee.

    `2025-09-12T23:10:08` falls on 12 September in New York and 13 September in UTC, and the file
    names no zone — so the value's own calendar date is the row's date and nothing is converted: a
    stored row that disagreed with the statement a member is reconciling against would be worse than
    a day in a zone nobody named. The payee is the party the sign does not put the holder on, which
    for money out is the `To` name, and the amount is the file's own `- $48.00` read to minor units.
    """
    file_name = "Statement_September_2025.CSV"
    content = a_statement_of(
        a_row(
            id="3412345678901234571",
            stamp="2025-09-12T23:10:08",
            total="- $48.00",
            from_="Alex Kim",
            to="Corner Bookshop",
        )
    )
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id, account_id = await a_venmo_connection_whose_account_is_mapped(
            sam, token=sam_token
        )
        stored = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )

    rows = await accounts_api.transaction_rows(database, account_id=account_id)

    assert stored.status_code == 201, stored.text
    assert the_counts(the_report(stored)) == (1, 0, 0, 0, 0)
    by_source = the_rows_of(rows)
    row = by_source["3412345678901234571"]
    assert row["posted_date"] == date(2025, 9, 12), "the file's own day, in no other zone"
    assert row["amount_minor"] == -4800
    assert row["payee"] == "Corner Bookshop"
    assert row["description"] == "Corner Bookshop", "a row with no note is called by its party"


@pytest.mark.anyio
async def test_VNM_S09_a_note_is_read_to_its_first_line_and_a_blank_note_is_the_party(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S09`, `VNM-R07`: the two rows of the fixture that name themselves differently.

    A note may wrap onto several lines — the real statement's own did, and the file quotes it as one
    field — and the first line is the part a list of transactions shows. A row with no note is
    called by the other party's name, which is what a member sees beside the amount they recognise.
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id, account_id = await a_venmo_connection_whose_account_is_mapped(
            sam, token=sam_token
        )
        file_name, content = the_statement_file()
        stored = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )

    rows = await accounts_api.transaction_rows(database, account_id=account_id)

    assert stored.status_code == 201, stored.text
    by_source = the_rows_of(rows)
    assert by_source[THE_PAYMENT_IN]["description"] == "Pizza night", "the note's first line"
    assert by_source[THE_PAYMENT_IN]["payee"] == "Jordan Lee", "money in is paid by the From name"
    assert by_source[THE_PAYMENT_IN]["amount_minor"] == 1800
    assert by_source[THE_PAYMENT_OUT]["description"] == "Corner Bookshop", "no note, so the party"
    assert by_source[THE_THOUSANDS]["amount_minor"] == -123450, "a comma is a thousands separator"


@pytest.mark.anyio
async def test_VNM_S10_a_fee_is_a_row_of_its_own_beside_the_row_it_belongs_to(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S10`, `VNM-R08`, `PPL-R14`: two rows for one record, and together the net money.

    Venmo writes the fee in a column of the row rather than as a row of its own, and the shape
    Spendle stores is the one phase 23 gave a PayPal fee (`PPL-R14`): the source id with `:fee`
    added, the same account and the same date, the fee's own amount, and this service's words for
    what it is. The transfer's `- $100.00` and its `$1.75` fee come to `- $98.25`, which is the
    money that left the balance — so the pair is the net movement rather than one row of it.
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id, account_id = await a_venmo_connection_whose_account_is_mapped(
            sam, token=sam_token
        )
        file_name, content = the_statement_file()
        stored = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )

    rows = await accounts_api.transaction_rows(database, account_id=account_id)

    assert stored.status_code == 201, stored.text
    assert the_counts(the_report(stored))[:2] == (THE_FILE_STORES, THE_FILE_FEE_ROWS)
    by_source = the_rows_of(rows)
    assert by_source[THE_TRANSFER]["amount_minor"] == -10000
    fee = by_source[THE_FEE]
    assert fee["amount_minor"] == 175
    assert fee["description"] == "Venmo fee"
    assert fee["posted_date"] == date(2026, 10, 21)
    assert fee["payee"] is None
    assert fee["account_id"] == by_source[THE_TRANSFER]["account_id"]
    assert fee["amount_minor"] + by_source[THE_TRANSFER]["amount_minor"] == -9825


@pytest.mark.anyio
async def test_VNM_S11_a_statement_is_us_dollars_and_is_read_as_one(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S11`, `VNM-R09`, `SPD-R07`: the household's money is US dollars, so every amount is.

    A statement carries no currency column at all — Venmo writes one in US dollars and nothing else
    — so every amount of it is read as dollars, and the rows are stored.

    **The rule's other half cannot be arranged here, and the reason is the schema's.** `VNM-R09`
    refuses a household whose money is not US dollars, with its own currency named; the household's
    row is pinned to US dollars by `ck_households_currency_is_usd`, and setup offers no choice of
    currency (`IDN-R03`), so no route and no test can make the household the refusal is about. The
    rule's own test is `tests/unit/sync/test_venmo_statement.py`'s
    `test_VNM_R09_a_statement_is_in_us_dollars`, which holds `check_the_households_currency` to the
    sentence it refuses with; what this test holds is the half a household can be in, and that the
    household's own row is where the currency is read from (`Households.currency_of`).
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id, account_id = await a_venmo_connection_whose_account_is_mapped(
            sam, token=sam_token
        )
        file_name, content = the_statement_file()
        stored = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )

    rows = await accounts_api.transaction_rows(database, account_id=account_id)
    household = await identity.the_household(database)

    assert stored.status_code == 201, stored.text
    assert the_counts(the_report(stored)) == (
        THE_FILE_STORES,
        THE_FILE_FEE_ROWS,
        0,
        THE_FILE_NOT_COMPLETED,
        THE_FILE_REJECTED,
    )
    assert household["currency"] == "USD", "`IDN-R03`: the one currency this version offers"
    by_source = the_rows_of(rows)
    assert by_source[THE_THOUSANDS]["amount_minor"] == -123450, "read as the file writes it"
    assert by_source[THE_PAYMENT_IN]["amount_minor"] == 1800


@pytest.mark.anyio
async def test_VNM_S12_the_balance_records_are_not_rows_and_the_closing_one_is_the_snapshot(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S12`, `VNM-R10`, `SYN-R24`, `SYN-R39`: the closing balance, on the month's own last day.

    The two balance records name no id, no date and no type, so neither is a transaction: what
    Spendle keeps of them is the **closing** balance, as the mapped account's snapshot — `$86.15`,
    dated by the month's last day, which is what the approved View page draws as *Balance on 31 Oct
    2026*. The time it was taken is the import's own, because a statement states a date and no
    instant, and the snapshot's own day is what `ACC-R14` orders an account's balances by.
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id, account_id = await a_venmo_connection_whose_account_is_mapped(
            sam, token=sam_token
        )
        file_name, content = the_statement_file()
        stored = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )

    rows = await accounts_api.transaction_rows(database, account_id=account_id)
    snapshots = await the_snapshots(database, account_id)
    runs = await sync.run_rows(database)

    assert stored.status_code == 201, stored.text
    assert len(rows) == THE_FILE_STORES + THE_FILE_FEE_ROWS
    assert {row["amount_minor"] for row in rows} & {21240, 8615} == set(), "a balance was stored"
    assert len(snapshots) == 1
    snapshot = snapshots[0]
    assert snapshot["balance_minor"] == 8615
    assert snapshot["balance_date"] == date(2026, 10, 31)
    assert snapshot["taken_at"] == NOW
    assert snapshot["synced_at"] == NOW
    report = the_report(stored)
    assert report["snapshot_balance_minor"] == 8615
    assert report["snapshot_balance_date"] == THE_LAST_DAY
    assert runs[0]["snapshots_written"] == 1


@pytest.mark.anyio
async def test_VNM_S12_a_file_with_no_closing_balance_stores_its_rows_and_no_snapshot(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S12`, `VNM-R10`: the other half of the rule — the rows import and no balance is kept.

    A statement whose closing balance cannot be read is not a refusal: a balance is not a row, so
    nothing of the month's activity depends on it. The report carries nothing where the balance
    would be, which is what the approved page's sentence *Spendle kept no balance* is drawn from,
    and the run counts no snapshot — so a member reading the history is not told a balance was
    written.
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id, account_id = await a_venmo_connection_whose_account_is_mapped(
            sam, token=sam_token
        )
        file_name, content = the_statement_file("no-balance.CSV")
        stored = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )

    rows = await accounts_api.transaction_rows(database, account_id=account_id)
    runs = await sync.run_rows(database)

    assert stored.status_code == 201, stored.text
    assert the_counts(the_report(stored)) == (1, 0, 0, 0, 0)
    by_source = the_rows_of(rows)
    assert by_source[THE_PAYMENT_OUT]["amount_minor"] == -3250
    assert await the_snapshots(database, account_id) == []
    report = the_report(stored)
    assert report["snapshot_balance_minor"] is None
    assert report["snapshot_balance_date"] is None
    assert runs[0]["snapshots_written"] == 0
    assert runs[0]["outcome"] == "SUCCEEDED", "a file with no balance is an import, not a failure"


@pytest.mark.anyio
async def test_VNM_S13_the_same_statement_imported_twice_adds_nothing(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S13`, `VNM-R11`, `ACC-R46`: one row for one source id, whichever import brought it.

    A statement is imported, and then the same file is imported again — a member who is not sure, or
    a statement downloaded twice. Nothing is added: every row the file holds is a row the account
    already has, each is counted as a duplicate, and each names the row it already is. The preview
    drawn before the second import is where the member sees it coming, in the sentence the approved
    page's own column carries. A second import of one month also writes the same balance day again
    rather than a snapshot beside it (`ACC-R14`), so an account's balance history stays one point a
    month.
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id, account_id = await a_venmo_connection_whose_account_is_mapped(
            sam, token=sam_token
        )
        file_name, content = the_statement_file()
        first = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )
        assert first.status_code == 201, first.text
        after_the_first = await accounts_api.transaction_rows(database, account_id=account_id)
        previewed_again = await preview_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )
        second = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )

    rows = await accounts_api.transaction_rows(database, account_id=account_id)
    snapshots = await the_snapshots(database, account_id)

    assert second.status_code == 201, second.text
    report = the_report(second)
    assert the_counts(report) == (0, 0, THE_FILE_STORES, THE_FILE_NOT_COMPLETED, THE_FILE_REJECTED)
    assert rows == after_the_first, "the second import changed a stored row"
    held = {str(row["source_id"]): str(row["id"]) for row in rows}
    assert [row["line"] for row in report["duplicate_rows"]] == [
        THE_LINE_OF[THE_PAYMENT_IN],
        THE_LINE_OF[THE_PAYMENT_OUT],
        THE_LINE_OF[THE_TRANSFER],
        THE_LINE_OF[THE_THOUSANDS],
    ], "a duplicate is named by its own line, and its fee row's line is its own"
    assert [row["already_stored_id"] for row in report["duplicate_rows"]] == [
        held[THE_PAYMENT_IN],
        held[THE_PAYMENT_OUT],
        held[THE_TRANSFER],
        held[THE_THOUSANDS],
    ]
    assert previewed_again.status_code == 200, previewed_again.text
    shown = the_preview(previewed_again)["rows"]
    assert [row["what"] for row in shown] == [
        "SKIP_DUPLICATE",
        "SKIP_DUPLICATE",
        "SKIP_DUPLICATE",
        "SKIP_NOT_COMPLETED",
        "REJECT",
        "SKIP_DUPLICATE",
    ]
    assert shown[0]["will_say"] == SKIP_DUPLICATE
    assert shown[3]["will_say"] == SKIP_NOT_COMPLETED
    assert the_preview(previewed_again)["will_be_stored"] == 0
    assert len(snapshots) == 1, "the same month's balance was written twice"


# --- importing a statement (`VNM-R12`, `VNM-R13`) -------------------------------------------------


@pytest.mark.anyio
async def test_VNM_S14_a_statement_is_previewed_before_it_is_stored_and_ends_with_a_report(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S14`, `VNM-R12`, `ACC-R41`, `ACC-R47`: the check first, then the report.

    The preview names the columns it found, counts what the file would do, and draws the first lines
    the file comes to — the fee row beside its parent on the parent's own line, the row Venmo did
    not complete, and the row that cannot be read — and it stores nothing at all. What it promises
    is what the import writes: `will_be_stored` is the five rows the report then counts. The month
    and the two balances are the statement's own, which is what the approved page's band above the
    preview draws.
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id, account_id = await a_venmo_connection_whose_account_is_mapped(
            sam, token=sam_token
        )
        file_name, content = the_statement_file()
        previewed = await preview_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )
        before = await accounts_api.transaction_rows(database, account_id=account_id)
        stored = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )

    assert previewed.status_code == 200, previewed.text
    preview = the_preview(previewed)
    assert preview["file_name"] == "Statement_October_2026.CSV"
    assert preview["account_id"] == account_id
    assert preview["columns_found"] == THE_COLUMNS_FOUND
    assert preview["rows_in_the_file"] == 6
    assert preview["shown"] == 7
    assert (
        preview["to_add"],
        preview["fee_rows"],
        preview["duplicates"],
        preview["not_completed"],
        preview["rejected"],
    ) == (
        THE_FILE_STORES,
        THE_FILE_FEE_ROWS,
        0,
        THE_FILE_NOT_COMPLETED,
        THE_FILE_REJECTED,
    )
    assert preview["will_be_stored"] == THE_FILE_STORES + THE_FILE_FEE_ROWS
    assert before == [], "a preview stored a row"
    shown = preview["rows"]
    assert [row["line"] for row in shown] == [6, 7, 8, 8, 9, 10, 11]
    assert [row["what"] for row in shown] == [
        "ADD",
        "ADD",
        "ADD",
        "ADD",
        "SKIP_NOT_COMPLETED",
        "REJECT",
        "ADD",
    ]
    assert shown[3]["is_a_fee_row"] is True, "the fee row is drawn as a line of its own"
    assert shown[3]["amount_minor"] == 175
    assert shown[0]["description"] == "Pizza night"
    assert shown[0]["payee"] == "Jordan Lee"
    assert shown[0]["amount_minor"] == 1800
    assert shown[4]["will_say"] == SKIP_NOT_COMPLETED
    assert shown[5]["will_say"] == THE_DATE_REASON
    # `VNM-R10`: the month, the balance it opens with, and the balance the import will keep.
    assert preview["statement_first_day"] == THE_FIRST_DAY
    assert preview["statement_last_day"] == THE_LAST_DAY
    assert preview["beginning_balance_minor"] == 21240
    assert preview["snapshot_balance_minor"] == 8615
    assert preview["snapshot_balance_date"] == THE_LAST_DAY
    assert THE_BEGINNING_BALANCE == "$212.40"
    assert THE_ENDING_BALANCE == "$86.15"

    assert stored.status_code == 201, stored.text
    report = the_report(stored)
    assert the_counts(report) == (
        preview["to_add"],
        preview["fee_rows"],
        preview["duplicates"],
        preview["not_completed"],
        preview["rejected"],
    )
    assert report["file_name"] == "Statement_October_2026.CSV"


@pytest.mark.anyio
async def test_VNM_S14_a_connection_with_no_mapped_account_refuses_the_statement(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S14`, `VNM-R12`, `PPL-R20`: the rows have nowhere to go, so the file is refused unread.

    The account is the Owner's decision on Edit (`SYN-R15`), and the refusal names the Venmo balance
    and the act a member will be able to make, in the words the approved page draws over the whole
    panel. Nothing is read, stored or recorded: the refusal is the connection's rather than the
    file's, so the history holds no failed import for a file Spendle never looked at.
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id = await a_venmo_connection(sam, token=sam_token)
        file_name, content = the_statement_file()
        refused = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )
        previewed = await preview_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )

    rows = await accounts_api.transaction_rows(database)
    runs = await sync.run_rows(database)

    assert refused.status_code == 409, refused.text
    assert refused.json()["error"]["code"] == "no_account_chosen_for_the_import"
    assert refused.json()["error"]["message"] == THE_NO_ACCOUNT_CHOSEN
    assert previewed.status_code == 409, previewed.text
    assert rows == [], "a refused statement stored a row"
    assert runs == [], "a connection with no account recorded a run"


@pytest.mark.anyio
async def test_VNM_S15_the_import_is_the_connections_last_successful_sync(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S15`, `VNM-R13`, `SYN-R47`, `ACC-R48`: the run, its words, and the time it left.

    A Venmo connection never syncs (`VNM-R03`), so a successful import *is* its last successful sync
    — which is what its row's *Last synced* cell shows — and the run names the file and the member
    who imported it. Every row carries origin `IMPORT` with the file's name and the member, which is
    what tells a member where a row came from, and the run counts the five figures the history
    draws.
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        connection_id, account_id = await a_venmo_connection_whose_account_is_mapped(
            sam, token=sam_token
        )
        file_name, content = the_statement_file()
        stored = await import_a_statement(
            sam, connection_id, token=sam_token, content=content, file_name=file_name
        )
        sam_id = await the_member(sam)

    rows = await accounts_api.transaction_rows(database, account_id=account_id)
    runs = await sync.run_rows(database)
    connection = await sync.connection_row(database, connection_id)

    assert stored.status_code == 201, stored.text
    assert len(runs) == 1
    run = runs[0]
    assert run["outcome"] == "SUCCEEDED"
    assert run["started_at"] == NOW
    assert run["ended_at"] == NOW
    assert run["transactions_added"] == THE_FILE_STORES + THE_FILE_FEE_ROWS
    assert run["transactions_duplicate"] == 0
    assert run["transactions_rejected"] == THE_FILE_REJECTED
    assert run["snapshots_written"] == 1
    # `SYN-R49`, `VNM-R13`: the run's own sentence — the member first, the file, and the row it
    # refused with the report's own reason for refusing it.
    assert run["error_text"] == THE_IMPORT_SENTENCE
    # The clause is the report's own reason, read into the sentence: the two cannot drift apart.
    assert THE_DATE_REASON.lower() in THE_IMPORT_SENTENCE.lower()
    assert the_report(stored)["imported_by_member_id"] == sam_id
    for row in rows:
        assert row["origin"] == "IMPORT"
        assert row["import_file_name"] == "Statement_October_2026.CSV"
        assert row["imported_by_member_id"] == sam_id
    assert connection is not None
    assert connection["last_successful_sync_at"] == NOW
    assert connection["last_attempt_outcome"] == "SUCCEEDED"
    assert connection["state"] == "ACTIVE", "a file connection is never in another state"
