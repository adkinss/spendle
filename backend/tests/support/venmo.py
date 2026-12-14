"""Venmo's one route, the application pointed at nothing, and the statements a test imports.

`specs/015-venmo.md` section 4 names **no fake**, and that is the point: a Venmo connection makes no
outbound request (`VNM-R01`), so there is no server for a double to stand in for. `venmo_app` builds
the real application with no address of Venmo's anywhere, and a test that makes a Venmo connection
proves "no request is made anywhere" by showing that the two clients the application *does* have —
the bank's and PayPal's — are untouched (`VNM-S01`, `VNM-S04`).

The helper below drives the route of `spendle.sync.api.connections`, so a test names an act rather
than a string.

**A statement is a file a member already holds, so the input is a fixture and never a call.** The
fixtures of `venmo_statements/` are written to the shape a real statement has — the two records
before the header, the unnamed first field, the beginning and ending balance records around the
activity (`docs/research/venmo.md` section 3) — and **every value in them is invented**: the
statement the user supplied gave the layout and the column names, and nothing else of it is here.
`a_statement_of` writes the same layout around rows a test varies one at a time, so a rule can be
held without a file per case.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Mapping, Sequence
from pathlib import Path

import httpx
from starlette.types import ASGIApp

from spendle.shared.domain.clock import Clock
from tests.support import api
from tests.support.database import TestDatabase

#: `SYN-R55`, `VNM-R01`: the Venmo page's own act, which is a name alone.
VENMO_PATH = "/api/connections/venmo"


def venmo_app(database: TestDatabase, *, clock: Clock | None = None) -> ASGIApp:
    """The whole application on this file's database, with nothing pointed at Venmo.

    The test-only setting `SYN-R03` names is on, so the same application can also claim a SimpleFIN
    connection through the fake bank of `003` section 4 — which is what `VNM-S02`'s second half
    needs to show that Venmo's room is not SimpleFIN's.
    """
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


async def add_venmo_connection(
    client: httpx.AsyncClient, *, token: str | None, name: str | None = None
) -> httpx.Response:
    """`POST /api/connections/venmo`: `VNM-R01`'s one way, which asks for a name alone.

    Every field is optional, as PayPal's by-file form is: the approved page says the name may be
    left empty, and Spendle then uses the word *Venmo*.
    """
    body: dict[str, object] = {}
    if name is not None:
        body["name"] = name
    return await client.post(VENMO_PATH, json=body, headers=api.headers(token))


async def a_venmo_connection(
    client: httpx.AsyncClient, *, token: str | None, name: str = "Alex's Venmo"
) -> str:
    """One Venmo connection, made through the route, answering its id (`VNM-S01`)."""
    made = await add_venmo_connection(client, token=token, name=name)
    assert made.status_code == 201, made.text
    return str(made.json()["connection"]["id"])


#: `VNM-R12`: **Import statement** on one connection, and the same statement read to be checked.
CONNECTIONS_PATH = "/api/connections"
#: `VNM-R02`, `VNM-R12`: the currency the Venmo balance is reported in, which is the household's.
USD = "USD"


def connection_import_path(connection_id: str) -> str:
    """`VNM-R12`: **Import statement** on one connection, which is where a statement is stored."""
    return f"{CONNECTIONS_PATH}/{connection_id}/import"


def connection_import_preview_path(connection_id: str) -> str:
    """`VNM-R12`, `ACC-R41`: the same statement, read once to be checked, storing nothing."""
    return f"{connection_import_path(connection_id)}/preview"


async def a_venmo_connection_whose_account_is_mapped(
    client: httpx.AsyncClient, *, token: str | None, name: str = "Alex's Venmo"
) -> tuple[str, str]:
    """`VNM-R02`, `VNM-R12`: a Venmo connection whose one reported account is mapped, and it.

    The account is the money the holder keeps at Venmo, and mapping it is the Owner's own decision
    on Edit (`SYN-R15`) — which is what a statement's rows go to and what its closing balance is
    stored against (`VNM-R10`, `PPL-R20`). It is mapped as a wallet, which is the type the approved
    Edit page draws and what phase 22's rules pair a transfer with a bank's row by (`ACC-R72`).
    """
    from tests.support import sync

    connection_id = await a_venmo_connection(client, token=token, name=name)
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


async def preview_a_statement(
    client: httpx.AsyncClient,
    connection_id: str,
    *,
    token: str | None,
    content: bytes,
    file_name: str = "Statement_October_2026.CSV",
) -> httpx.Response:
    """`POST /api/connections/{id}/import/preview`: the statement's first rows and its counts."""
    return await client.post(
        connection_import_preview_path(connection_id),
        files={"file": (file_name, content, "text/csv")},
        headers=api.headers(token),
    )


async def import_a_statement(
    client: httpx.AsyncClient,
    connection_id: str,
    *,
    token: str | None,
    content: bytes,
    file_name: str = "Statement_October_2026.CSV",
) -> httpx.Response:
    """`POST /api/connections/{id}/import`: the statement is stored, and the report answers."""
    return await client.post(
        connection_import_path(connection_id),
        files={"file": (file_name, content, "text/csv")},
        headers=api.headers(token),
    )


#: `VNM-R04`, `VNM-R05`: the statements the tests import, written to the shape a real one has
#: (`docs/research/venmo.md` section 3) with every value invented.
STATEMENTS = Path(__file__).parent / "venmo_statements"

#: `VNM-R05`: the 21 column names a real statement's header carries, in the file's own order. The
#: header's own first field is empty, so a record of this file is these names behind one more field.
THE_COLUMNS: tuple[str, ...] = (
    "ID",
    "Datetime",
    "Type",
    "Status",
    "Note",
    "From",
    "To",
    "Amount (total)",
    "Amount (tip)",
    "Amount (tax)",
    "Amount (fee)",
    "Tax Rate",
    "Tax Exempt",
    "Funding Source",
    "Destination",
    "Beginning Balance",
    "Ending Balance",
    "Statement Period Venmo Fees",
    "Terminal Location",
    "Year to Date Venmo Fees",
    "Disclaimer",
)
#: `VNM-R07`, `VNM-R10`: the balances a fixture states, which are its own invented values.
THE_BEGINNING_BALANCE = "$212.40"
THE_ENDING_BALANCE = "$86.15"


def the_statement_file(name: str = "Statement_October_2026.CSV") -> tuple[str, bytes]:
    """One fixture statement, by the name a browser sends and its own bytes (`VNM-R12`)."""
    path = STATEMENTS / name
    assert path.is_file(), f"there is no fixture statement {name}"
    return name, path.read_bytes()


def a_row(
    *,
    id: str = "3412345678901234561",
    stamp: str = "2026-10-28T18:04:11",
    type: str = "Payment",
    status: str = "Complete",
    note: str = "",
    from_: str = "Alex Kim",
    to: str = "Jordan Lee",
    total: str = "- $32.50",
    fee: str = "",
    **columns: str,
) -> dict[str, str]:
    """`VNM-R07`: one activity row as the file writes it, with the fields a test changes.

    A field a test does not name is left out of the row entirely, which is the file's own way of
    saying nothing about it: the real statement's `Amount (tip)`, `Tax Exempt` and `Destination` are
    empty on every row read (`docs/research/venmo.md` section 3).
    """
    row = {
        "ID": id,
        "Datetime": stamp,
        "Type": type,
        "Status": status,
        "Note": note,
        "From": from_,
        "To": to,
        "Amount (total)": total,
    }
    if fee:
        row["Amount (fee)"] = fee
    row.update(columns)
    return row


def a_statement_of(
    *rows: Mapping[str, str],
    columns: Sequence[str] = THE_COLUMNS,
    beginning: str | None = THE_BEGINNING_BALANCE,
    ending: str | None = THE_ENDING_BALANCE,
    before: bool = True,
) -> bytes:
    """`VNM-R04`, `VNM-R05`: one statement's own bytes, written to the shape a real one has.

    The records are the file's own order: the two that name the account and the section, the header
    whose first field is empty, the month's beginning balance, the activity, and the month's ending
    balance. A test that leaves the header out, or the ending balance, or the two records before the
    header, writes the file its own rule is about.
    """
    width = len(columns) + 1
    records: list[Sequence[str]] = []
    if before:
        records.append(["Account Statement - (@alex) ", *[""] * (width - 1)])
        records.append(["Account Activity", *[""] * (width - 1)])
    records.append(["", *columns])
    if beginning is not None:
        records.append(_a_balance("Beginning Balance", beginning, columns=columns))
    records.extend(_a_record(row, columns=columns) for row in rows)
    if ending is not None:
        records.append(_a_balance("Ending Balance", ending, columns=columns))
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerows(records)
    return buffer.getvalue().encode("utf-8")


def _a_record(values: Mapping[str, str], *, columns: Sequence[str]) -> list[str]:
    """One record of the file: its unnamed first field, then every column in the header's order."""
    return ["", *[values.get(column, "") for column in columns]]


def _a_balance(column: str, value: str, *, columns: Sequence[str]) -> list[str]:
    """`VNM-R10`: one of the two balance records, which names no id and no date."""
    return _a_record({column: value}, columns=columns)
